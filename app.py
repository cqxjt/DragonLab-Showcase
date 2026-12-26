"""DragonLab local controller. Only explicit live steps contact model providers."""
import asyncio
import json
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware

from game import DEFAULTS, STRATEGIES, ROUNDS, INITIAL, PAYOFF, SURVIVAL_THRESHOLD, advance
import live
import providers
import credentials
import subscription
import launch
import personas
import portrait_pack
from personas import Pair as PersonaPair
from spectator import VERSION, observed

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("DRAGONLAB_DB", ROOT / "data" / "dragonlab.sqlite3"))
TITLE = "100枚金币与一次背叛"
UI_TOKEN = secrets.token_urlsafe(32)
# A per-request signal, confined to the single local asyncio server. The actual
# briefs always come from a committed SQLite snapshot, including after a restart.
note_waiters: dict[int, set[asyncio.Event]] = {}


class Role(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=12, pattern=r"^[\w .-]+$")
    avatar: Literal["dragon", "whale"]
    strategy: str


class MatchRules(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ruleset: Literal["survival", "classic"] = "survival"
    personas: PersonaPair | None = None
    persona_scope: Literal["round", "match"] = "match"


class Match(MatchRules):
    mode: Literal["offline"] = "offline"
    a: Role
    b: Role


class LiveMatch(MatchRules):
    mode: Literal["live"]
    gpt_access: Literal["subscription", "api"] = "subscription"
    slot: int | None = Field(default=None, ge=1)
    model: str | None = Field(default=None, max_length=100)
    record_notes: bool = True


class AccountChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    slot: int | None = Field(default=None, ge=1)


class KeyChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    provider: Literal["openai", "deepseek"]


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    revision: int = Field(ge=0)
    retry: bool = False
    continue_full: bool = False
    record_notes: bool | None = None


class Recording(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)
    enabled: bool


@contextmanager
def transaction():
    db = sqlite3.connect(DB, timeout=5)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def dump(data):
    return json.dumps(data, ensure_ascii=False)


def validate(role):
    if credentials.sensitive(role.name):
        raise HTTPException(422, "请勿在名称中填写联系方式或凭据。")
    if role.strategy not in STRATEGIES:
        raise HTTPException(422, "未知策略")
    return role.model_dump()


def create(db, players, sample=False, *, ruleset="survival", cards=None, scope="match"):
    game = dict(title=TITLE, mode="offline", engine=VERSION, api_cost_cny=0,
                created=datetime.now().astimezone().isoformat(timespec="seconds"),
                sample=sample, players=players, rounds=[], pending=None,
                survival_threshold=SURVIVAL_THRESHOLD if ruleset == "survival" else None,
                initial=list(INITIAL), limit=ROUNDS, revision=0, winner=None)
    game["id"] = db.execute("INSERT INTO matches(body) VALUES ('{}')").lastrowid
    personas.apply(game,cards,"talk",scope)
    if sample:
        for _ in range(8):
            advance(game)
            game["revision"] += 1
    save(db, game)
    return game


def save(db, game):
    db.execute("UPDATE matches SET body=? WHERE id=?", (dump(game), game["id"]))


def fetch(db, mid):
    row = db.execute("SELECT body FROM matches WHERE id=?", (mid,)).fetchone()
    if row is None:
        raise HTTPException(404, "未找到这场比赛")
    return json.loads(row[0])


@asynccontextmanager
async def lifespan(_app):
    DB.parent.mkdir(exist_ok=True, parents=True)
    with transaction() as db:
        db.execute("CREATE TABLE IF NOT EXISTS matches(id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS roles(id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS persona_library(id INTEGER PRIMARY KEY, revision INTEGER, body TEXT)")
        live.init(db)
        live.recover(db, fetch, save)
        if not db.execute("SELECT 1 FROM matches LIMIT 1").fetchone():
            create(db, DEFAULTS, sample=True)
    try:
        yield
    finally:
        subscription.cancel()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.url.path.startswith("/api/") or request.method != "GET":
        origin = str(request.base_url).rstrip("/")
        needs_token = request.method != "GET" or request.url.path.rstrip("/").endswith(("/watch","/personas","/archive"))
        if (request.headers.get("sec-fetch-site", "none") not in ("same-origin", "none")
                or request.headers.get("origin", origin) != origin
                or (needs_token and not secrets.compare_digest(
                    request.headers.get("x-dragonlab-request", "").encode(), UI_TOKEN.encode()))):
            return JSONResponse({"detail": "仅限龙巢本机页面操作，请刷新后重试。"}, 403,
                                headers={"Cache-Control":"no-store"})
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    embedded = response.headers.get("X-Frame-Options") == "SAMEORIGIN"
    response.headers["X-Frame-Options"] = "SAMEORIGIN" if embedded else "DENY"
    ancestors = "'self'" if embedded else "'none'"
    response.headers["Content-Security-Policy"] = f"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-ancestors {ancestors}; base-uri 'none'; object-src 'none'; form-action 'none'"
    return response


@app.exception_handler(RequestValidationError)
async def no_input_echo(request, exc):
    if request.url.path.endswith("/personas"):
        return JSONResponse({"detail":"请检查两张卡的称号、字数和数值。请勿填写凭据、联系方式或隐藏字符。"}, 422)
    return JSONResponse({"detail":"输入格式不符合要求。请勿向网页提交密钥。"}, 422)


@app.exception_handler(credentials.AccessError)
async def access_error(request, exc):
    return JSONResponse({"detail":str(exc)}, 422)


@app.get("/api/config")
def config():
    with transaction() as db:
        roles = DEFAULTS + [dict(json.loads(body), id=i+2) for i, body in db.execute("SELECT id,body FROM roles ORDER BY id")]
        beta = live.config(db)
    return dict(roles=roles, strategies=STRATEGIES, title=TITLE, limit=ROUNDS, ui_token=UI_TOKEN, version=VERSION,
                persona_presets=personas.PRESETS, arena_pack=portrait_pack.available(),
                survival_threshold=SURVIVAL_THRESHOLD,
                initial=INITIAL[0], payoff={"".join(k):v for k,v in PAYOFF.items()}, beta=beta)


@app.get("/api/portraits/arena/{name}")
def get_artwork(name: str):
    data = portrait_pack.read(name) if portrait_pack.available() else None
    if data is None:
        raise HTTPException(404,"未安装完整的可选立绘包")
    return Response(data,media_type="image/png" if name.endswith(".png") else "text/plain")


@app.post("/api/access/login")
def login(request: Request, choice: AccountChoice):
    return {"target": subscription.begin(request.scope["server"][1], choice.slot)}


@app.post("/api/access/private")
def private_page(request: Request, choice: AccountChoice):
    if not launch.open_private(request.scope["server"][1]):
        raise HTTPException(422, "请在浏览器隐私窗口中打开龙巢的「添加 API」，重新发起登录。")
    return {"opened": True}


@app.post("/api/access/{operation}")
def account(operation: Literal["cancel","logout","select","refresh","welcome"], choice: AccountChoice):
    if operation == "cancel":
        subscription.cancel()
    elif operation == "welcome":
        subscription.mark_welcome()
    elif operation == "refresh":
        subscription.refresh_models()
    elif not choice.slot:
        raise HTTPException(422, "请选择账号。")
    elif operation == "logout":
        return {"revoked": subscription.logout(choice.slot)}
    else:
        subscription.select(choice.slot)
    return {"ok": True}


@app.post("/api/access/key/{operation}")
def api_key(operation: Literal["prompt", "remove"], choice: KeyChoice):
    if operation == "prompt":
        return {"saved": credentials.prompt_key(choice.provider)}
    if credentials.PROMPT.locked():
        raise HTTPException(409, "请先关闭输入窗口。")
    credentials.vault.put_key(choice.provider, "")
    return {"removed": True}


@app.post("/api/roles")
def add_role(role: Role):
    with transaction() as db:
        rid = db.execute("INSERT INTO roles(body) VALUES (?)", (dump(validate(role)),)).lastrowid
    return {"id": rid+2}


@app.delete("/api/roles/{rid}")
def remove_role(rid: int):
    with transaction() as db:
        if not db.execute("DELETE FROM roles WHERE id=?", (rid-2,)).rowcount:
            raise HTTPException(404, "角色不存在或为内置角色")
    return {"deleted": True}


@app.get("/api/matches")
def matches():
    with transaction() as db:
        listing = []
        for (body,) in db.execute("SELECT body FROM matches ORDER BY id DESC"):
            g = live.public(db,json.loads(body))
            rounds = g.pop("rounds")
            if g.pop("persona_log",None):
                g["used_personas"] = True
            listing.append(dict(g, count=len(rounds), balance=rounds[-1]["balance"] if rounds else INITIAL))
        return listing


@app.post("/api/matches")
def start(match: LiveMatch | Match):
    if match.mode == "live":
        binding = require_access(match.gpt_access, match.model, match.slot)
        with transaction() as db:
            game = create(db, providers.players(match.model if binding else None), ruleset=match.ruleset,
                          cards=match.personas, scope=match.persona_scope)
            live.setup(game, binding, match.record_notes)
            save(db, game)
            return observed(live.public(db, game))
    if match.a.name.casefold() == match.b.name.casefold():
        raise HTTPException(422, "请为双方设置不同的名字")
    with transaction() as db:
        return observed(create(db, [validate(match.a), validate(match.b)], ruleset=match.ruleset,
                               cards=match.personas, scope=match.persona_scope))


@app.get("/api/personas")
def card_library():
    with transaction() as db:
        row = db.execute("SELECT revision,body FROM persona_library WHERE id=1").fetchone()
    if not row:
        return dict(revision=0, cards=personas.PRESETS[:2])
    return dict(revision=row[0], cards=json.loads(row[1]))


@app.post("/api/personas")
def save_library(change: personas.Library):
    with transaction() as db:
        row = db.execute("SELECT revision FROM persona_library WHERE id=1").fetchone()
        if (row[0] if row else 0) != change.revision:
            raise HTTPException(409,"常用卡已在其他窗口更新，请重新打开。")
        cards = [card.model_dump() for card in change.cards]
        db.execute("INSERT OR REPLACE INTO persona_library VALUES(1,?,?)",
                   (change.revision+1,dump(cards)))
    return dict(revision=change.revision+1, cards=cards)


@app.post("/api/matches/{mid}/personas")
def edit_personas(mid: int, change: personas.Change):
    """Change only unsent phases. Both seats always see a consistent phase snapshot."""
    with transaction() as db:
        g = fetch(db,mid)
        if g["revision"]!=change.revision or live.busy(db,mid):
            raise HTTPException(409,"当前阶段正在结算或进度已变化。请刷新比赛后再调整人设。")
        if g["winner"] or g.get("_error"):
            raise HTTPException(409,"已结束或等待重试的对局不可更改人设，可保存常用卡供新实验使用。")
        phase = providers.next_phase(g)
        if personas.apply(g,change.cards,phase,change.scope):
            g["revision"]+=1
            if g["mode"]=="live":
                live.record(g,"personas",f"第 {len(g['rounds'])+1} 轮 · {phase} · {change.scope}")
            save(db,g)
        return observed(live.public(db,g))


@app.get("/api/matches/{mid}")
def match(mid: int):
    with transaction() as db:
        return observed(live.public(db, fetch(db, mid)))


@app.get("/api/matches/{mid}/watch")
async def watch(mid: int, round_no: int, seen: int = -1):
    """Wait for a new brief without holding a transaction or issuing model calls."""
    def snapshot():
        with transaction() as db:
            game = fetch(db, mid)
            if (game["mode"] != "live" or not game.get("record_notes") or game["winner"]
                    or game["pending"] is None or len(game["rounds"])+1 != round_no):
                return {"round":round_no, "notes":[None,None], "closed":True}
            return live.spectator_notes(db, game)

    state = snapshot()
    if state.get("closed") or seen not in (0, 1) or sum(map(bool, state["notes"])) != seen:
        return state
    # No await between snapshot and registration: a fast reply cannot be missed.
    signal = asyncio.Event()
    waiting = note_waiters.setdefault(mid, set())
    waiting.add(signal)
    try:
        await asyncio.wait_for(signal.wait(), timeout=4)
    except TimeoutError:
        pass
    finally:
        waiting.discard(signal)
        if not waiting:
            note_waiters.pop(mid, None)
    return snapshot()


def require_access(access, model=None, slot=None):
    cfg = providers.settings()
    if access == "subscription":
        binding = subscription.binding(slot, model)
        if not cfg["plan_ready"]:
            raise HTTPException(422, "请在「添加 API」中配置 DeepSeek 密钥。")
        return binding
    if model or slot or not cfg["api_ready"]:
        raise HTTPException(422, "请在「添加 API」中配置两家 API 密钥。")


@app.post("/api/matches/{mid}/pause")
def pause(mid: int):
    with transaction() as db:
        game = fetch(db,mid)
        if game["mode"] == "live":
            live.record(game, "manual_pause")
            save(db,game)
    return {"paused":True}


@app.post("/api/matches/{mid}/recording")
def recording(mid: int, change: Recording):
    """A settings change never submits a model request or mutates prior rounds."""
    with transaction() as db:
        g = fetch(db, mid)
        if g["mode"] != "live" or g["winner"]:
            raise HTTPException(409, "只能调整未结束的真实对局。")
        if (change.revision != g["revision"] or live.busy(db, mid)
                or g["pending"] is not None or g["_error"]):
            raise HTTPException(409, "请刷新进度，在两轮之间调整记录设置。")
        if g.get("record_notes") is not change.enabled:
            live.set_notes(g, change.enabled)
            g["revision"] += 1
            save(db, g)
        return observed(live.public(db, g))


async def submit(mid, ticket, provider, phase, body, slot=None):
    try:
        if provider == "chatgpt":
            result = await providers.plan_request(slot, phase, body)
        else:
            result = await providers.request(provider,phase,body)
    except asyncio.CancelledError:
        result = providers.Reply(error="请求中断，用量待核")
    except Exception:
        # SDK/transport exceptions may contain secret headers or response data.
        result = providers.Reply(error="模型服务异常，用量待核")
    with transaction() as db:
        game = fetch(db,mid)
        live.receive(db,game,ticket,result)
        save(db,game)
    if phase == "note":
        for signal in note_waiters.get(mid, ()):
            signal.set()


@app.post("/api/matches/{mid}/step")
async def step(mid: int, data: Step):
    with transaction() as db:
        g = fetch(db, mid)
        if data.revision != g["revision"]:
            raise HTTPException(409, "比赛已在其他窗口推进，已暂停并重新同步")
        if g["winner"]:
            raise HTTPException(409, "比赛已结束")
        if g["mode"] == "offline":
            advance(g)
            g["revision"] += 1
            save(db,g)
            return observed(g)
        slot = None
        if g.get("gpt_access") == "subscription":
            slot = subscription.status()["selected"]
            if require_access("subscription", g["players"][0]["model"], slot) != g["_profile"]:
                raise HTTPException(422, "当前账号与本局不一致，请切回原 ChatGPT 账号。")
        else:
            require_access("api")
        if live.busy(db,mid):
            raise HTTPException(409,"当前阶段正在请求模型，请稍后刷新进度")
        if g["_error"] and not data.retry:
            raise HTTPException(409,"比赛已暂停，需要手动重试")
        if live.checkpoint(g) and not data.continue_full:
            raise HTTPException(409,"试跑已结束，请核对实际用量后再继续")
        if data.record_notes is not None:
            if g["pending"] is not None or g["_error"] or data.retry:
                raise HTTPException(409,"本轮已开始，只能在下一轮开始前调整记录设置。")
            live.set_notes(g, data.record_notes)
        jobs=live.plan(db,g,data.retry,data.continue_full)
        save(db, g)
    # No SQLite write lock is held while either model is thinking.
    await asyncio.gather(*(submit(mid,*job,slot=slot) for job in jobs))
    return match(mid)


def milestones(rounds):
    return {name: next((r["number"] for r in rounds if name in r["events"]), None)
            for name in ("首次背叛", "反击", "重新合作")}


@app.get("/api/matches/{mid}/export")
def export(mid: int):
    """Only referee-generated facts about settled rounds may leave via Share."""
    with transaction() as db:
        game = fetch(db, mid)
    share = {k: game[k] for k in ("mode", "limit", "initial", "survival_threshold", "winner")
             if k in game}
    share["rounds"] = [{k: r[k] for k in ("number", "actions", "delta", "balance", "events")}
                       for r in game["rounds"]]
    share["milestones"] = milestones(share["rounds"])
    return JSONResponse(share, headers={"Content-Disposition": 'attachment; filename="DragonLab-share.json"'})


@app.get("/api/matches/{mid}/archive")
def archive(mid: int):
    """Local-only detailed record, requested separately with the UI token."""
    with transaction() as db:
        g = live.public(db, fetch(db, mid), export=True)
    g["milestones"] = milestones(g["rounds"])
    if g["mode"] == "offline":
        g["strategies"] = {p["strategy"]: STRATEGIES[p["strategy"]] for p in g["players"]}
    else:
        g["live"]["budget"] = {"match": g["live"]["budget"]["match"]}
    record = observed(g)
    if credentials.private_payload(record):
        raise HTTPException(422, "记录可能含凭据或联系方式，已阻止下载。可改用分享版。")
    return JSONResponse(record, headers={"Content-Disposition": f'attachment; filename="DragonLab-private-{mid:04}.json"'})


# The optional workbench is excluded from the player distribution.
if (ROOT / "editor" / "__init__.py").is_file():
    from editor import install
    install(app, ROOT, lambda: DB, UI_TOKEN)

app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="static")
