"""Live matches: short SQLite transactions around network I/O, plus durable cost holds."""
from datetime import datetime, timezone, timedelta
import json

import providers
from game import advance
from providers import UNIT

MATCH_LIMIT = 2 * UNIT
DAY_LIMIT = 5 * UNIT
STAGE_LIMIT = 20 * UNIT
TRIAL_ROUNDS = 2
BEIJING = timezone(timedelta(hours=8))


def now():
    return datetime.now(BEIJING).isoformat(timespec="seconds")


def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS calls(
        id INTEGER PRIMARY KEY, mid INTEGER NOT NULL, round_no INTEGER NOT NULL,
        phase TEXT NOT NULL, side INTEGER NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL,
        started TEXT NOT NULL, ended TEXT, status TEXT NOT NULL, reserved INTEGER NOT NULL,
        paid INTEGER NOT NULL DEFAULT 0, tokens_in INTEGER, cached INTEGER, tokens_out INTEGER,
        returned_model TEXT, error TEXT, value TEXT, FOREIGN KEY(mid) REFERENCES matches(id))""")
    db.execute("CREATE INDEX IF NOT EXISTS calls_match ON calls(mid,round_no,phase,side)")
    db.execute("CREATE INDEX IF NOT EXISTS calls_start ON calls(started)")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS unique_submission
                ON calls(mid,round_no,phase,side) WHERE status IN ('pending','ok')""")


def record(g, kind, detail=""):
    g["interventions"].append(dict(at=now(), kind=kind, revision=g["revision"], detail=detail))


def pause(g, message):
    g["_error"] = message
    g["revision"] += 1
    record(g, "system_pause", message)


def recover(db, fetch, save):
    # Only the local single-server launcher owns this database. A crash cannot prove zero usage.
    rows = db.execute("SELECT DISTINCT mid FROM calls WHERE status='pending'").fetchall()
    if not rows:
        return
    db.execute("UPDATE calls SET status='unknown',error=?,ended=? WHERE status='pending'",
               ("上次运行中断，费用待核", now()))
    for (mid,) in rows:
        game = fetch(db,mid)
        pause(game,"服务重启，未完成请求的费用仍预留。请核对后手动重试")
        save(db,game)


def totals(db, mid=None, day=None):
    where, args = "", ()
    if mid is not None:
        where, args = " WHERE mid=?", (mid,)
    elif day is not None:
        where, args = " WHERE substr(started,1,10)=?", (day,)
    return db.execute("""SELECT COALESCE(SUM(paid),0),
        COALESCE(SUM(CASE WHEN status IN ('pending','unknown') THEN reserved ELSE 0 END),0)
        FROM calls""" + where, args).fetchone()


def budget(db, mid=None):
    def show(values,limit):
        spent, held = values
        return dict(spent=spent/UNIT, held=held/UNIT, limit=limit/UNIT)
    result = dict(day=show(totals(db,day=now()[:10]), DAY_LIMIT),
                  stage=show(totals(db), STAGE_LIMIT))
    if mid is not None:
        result["match"] = show(totals(db,mid=mid), MATCH_LIMIT)
    return result


def config(db):
    def quote(sources, phases):
        return sum(providers.reserve(p, phase) for p in sources for phase in phases)/UNIT
    paid, mixed = tuple(providers.PROVIDERS), ("deepseek",)
    basic = ("talk", "act")
    return dict(**providers.settings(), budget=budget(db), match_limit=MATCH_LIMIT/UNIT,
                trial_reserve_cny=TRIAL_ROUNDS*quote(paid, basic),
                plan_trial_cny=TRIAL_ROUNDS*quote(mixed, basic),
                note_round_cny=dict(api=quote(paid, ("note",)),subscription=quote(mixed, ("note",))),
                trial_rounds=TRIAL_ROUNDS, prices=providers.price_card(), watch_notes=True)


def setup(g, binding=None, record_notes=True):
    g.update(mode="live", prices=providers.price_card(),
             interventions=[], trial_confirmed=False, record_notes=record_notes, _error=None)
    g["gpt_access"] = "subscription" if binding else "api"
    if binding:
        g["_profile"] = binding
        g["prices"]["basis"] = "GPT 消耗 ChatGPT 订阅用量，人民币金额仅计 DeepSeek 高峰价估算"
        g["prices"]["cny_per_million"].pop("openai")
        g["prices"]["output_caps_apply_to"] = ["deepseek"]
    record(g,"create")


def set_notes(g, enabled):
    if g.get("record_notes") is enabled:
        return
    g["record_notes"] = enabled
    g["prices"]["output_caps"]["note"] = providers.OUTPUT_CAP["note"]
    record(g, "notes_enabled" if enabled else "notes_disabled",
           f"从第 {len(g['rounds'])+1} 轮起" + ("记录决策前摘要" if enabled else "不记录决策前摘要"))


def checkpoint(g):
    return len(g["rounds"]) >= TRIAL_ROUNDS and not g["trial_confirmed"]


def busy(db,mid):
    return bool(db.execute("SELECT 1 FROM calls WHERE mid=? AND status='pending'",(mid,)).fetchone())


def spectator_notes(db, game):
    """The local spectator sees validated briefs, never a pending action or provider output."""
    number = len(game["rounds"]) + 1
    notes = [None, None]
    if (game["mode"] == "live" and game.get("record_notes") and
            game["pending"] is not None and not game["winner"]):
        if game.get("_notes"):
            # Both briefs have arrived. The individual call values have already been cleared.
            for i, note in enumerate(game["_notes"]):
                notes[i] = {key:note[key] for key in providers.NOTE_FIELDS}
        else:
            # One side may still be writing, or may need a manual retry. Never read
            # talk/act rows here. They can contain unilateral, unrevealed submissions.
            for i, value in db.execute("""SELECT side,value FROM calls WHERE mid=? AND round_no=?
                    AND phase='note' AND status='ok' AND value IS NOT NULL""", (game["id"], number)):
                brief = json.loads(value)
                notes[i] = {key:brief[key] for key in providers.NOTE_FIELDS}
    return dict(round=number, notes=notes)


def public(db, game, export=False):
    if game["mode"] != "live":
        return game
    g = {k:v for k,v in game.items() if not k.startswith("_")}
    g.setdefault("gpt_access", "api")
    mid=g["id"]
    usage = []
    for p in g["players"]:
        calls, inputs, outputs, paid = db.execute("""SELECT count(*),COALESCE(SUM(tokens_in),0),
            COALESCE(SUM(tokens_out),0),COALESCE(SUM(paid),0) FROM calls
            WHERE mid=? AND provider=?""",(mid,p["provider"])).fetchone()
        usage.append(dict(provider=p["provider"],calls=calls,input_tokens=inputs,
                          output_tokens=outputs,cost_cny=paid/UNIT))
    limits = budget(db,mid)
    g["api_cost_cny"] = limits["match"]["spent"]
    g["live"] = dict(busy=busy(db,mid), error=game["_error"], checkpoint=checkpoint(g),
                     next_phase=None if game["winner"] else providers.next_phase(game),
                     budget=limits, usage=usage)
    if export:
        # Never expose the raw per-player value, including when a peer failed.
        q = db.execute("""SELECT id,round_no AS round,phase,provider,model,returned_model,
            started,ended,status,tokens_in AS input_tokens,cached AS cached_tokens,
            tokens_out AS output_tokens,paid,reserved,error FROM calls WHERE mid=? ORDER BY id""",(mid,))
        keys = [c[0] for c in q.description]
        g["requests"] = []
        for row in q:
            item = dict(zip(keys,row))
            item["cost_cny"] = item.pop("paid")/UNIT
            item["reservation_cny"] = item.pop("reserved")/UNIT
            g["requests"].append(item)
    return g


def plan(db, g, retry, continue_full):
    """Caller holds BEGIN IMMEDIATE. Commit both holds before either request can leave."""
    if continue_full and checkpoint(g):
        g["trial_confirmed"] = True
        record(g,"continue_full","已查看两轮试跑结果，继续当前比赛")
    phase = providers.next_phase(g)
    mid, number = g["id"], len(g["rounds"])+1
    saved = {row[0] for row in db.execute("""SELECT side FROM calls
        WHERE mid=? AND round_no=? AND phase=? AND status='ok'""",(mid,number,phase))}
    tasks = []
    try:
        for side,player in enumerate(g["players"]):
            if side not in saved:
                provider = player["provider"]
                body = providers.build_request(g,side)
                tasks.append((side,provider,body,providers.reserve(provider,phase)))
    except ValueError as e:
        pause(g,str(e))
        return []
    requested = sum(t[3] for t in tasks)
    stamp = now()
    for used,cap,which in [(totals(db,mid=mid), MATCH_LIMIT, "单局"),
                           (totals(db,day=stamp[:10]), DAY_LIMIT, "当日"),
                           (totals(db), STAGE_LIMIT, "阶段累计")]:
        if sum(used)+requested > cap:
            pause(g,f"含在途和待核费用，预计超过{which} {cap/UNIT:g} 元上限，未发送新请求")
            return []
    if retry and g["_error"]:
        record(g,"manual_retry","仅重试未成功的选手")
    g["_error"]=None
    jobs=[]
    for side,provider,body,amount in tasks:
        ticket = db.execute("""INSERT INTO calls(mid,round_no,phase,side,provider,model,started,status,reserved)
            VALUES(?,?,?,?,?,?,?,'pending',?)""",
            (mid,number,phase,side,provider,body["model"],stamp,amount)).lastrowid
        jobs.append((ticket,provider,phase,body))
    return jobs


def receive(db,g,ticket,reply):
    """Persist each successful side privately until its peer succeeds. Never replay a paid success."""
    row = db.execute("""SELECT provider,round_no,phase FROM calls
        WHERE id=? AND mid=? AND status='pending'""",(ticket,g["id"])).fetchone()
    if not row:
        return
    provider,number,phase=row
    tokens=reply.usage or (None,None,None)
    cost=providers.charge(provider,*tokens) if reply.usage else 0
    status="ok" if reply.value is not None else ("error" if reply.usage or reply.rejected else "unknown")
    stored = json.dumps(reply.value, ensure_ascii=False) if phase == "note" and status=="ok" else reply.value
    db.execute("""UPDATE calls SET status=?,ended=?,returned_model=?,tokens_in=?,cached=?,tokens_out=?,
                  paid=?,error=?,value=? WHERE id=?""",
               (status,now(),reply.model,*tokens,cost,reply.error,stored,ticket))
    mid=g["id"]
    g["api_cost_cny"]=totals(db,mid=mid)[0]/UNIT
    if busy(db,mid):
        return
    latest = {}
    for side,state,value,error,call_id,ended,model in db.execute("""SELECT side,status,value,error,id,ended,returned_model FROM calls
            WHERE mid=? AND round_no=? AND phase=? ORDER BY id""",(mid,number,phase)):
        latest[side]=(state,value,error,call_id,ended,model)
    errors = [g["players"][i]["name"]+" "+r[2] for i,r in latest.items() if r[0]!="ok"]
    if errors:
        pause(g,"；".join(errors))
        return
    if len(latest)!=2:
        pause(g,"尚未收齐两方提交")
        return
    if phase == "note":
        # Only the authenticated spectator can read unrevealed briefs. Public match
        # snapshots, exports and replay still wait for both actions to settle.
        g["_notes"] = [dict(json.loads(latest[i][1]), source="model",
                            request_id=latest[i][3], recorded_at=latest[i][4], model=latest[i][5])
                       for i in (0, 1)]
    else:
        advance(g,[latest[0][1],latest[1][1]])
        if phase == "act" and g.get("_notes"):
            g["rounds"][-1]["decision_notes"] = g.pop("_notes")
    g["revision"]+=1
    db.execute("UPDATE calls SET value=NULL WHERE mid=? AND round_no=? AND phase=?",(mid,number,phase))
    if checkpoint(g):
        record(g,"trial_pause","两轮试跑结束")
