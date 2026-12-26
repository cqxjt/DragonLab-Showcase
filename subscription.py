"""Sign in with ChatGPT for a local personal app. OAuth credentials stay in the backend."""
import base64
import hashlib
import json
import re
import secrets
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
import jwt

import credentials
from credentials import AccessError

ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
AUTHORIZE = ISSUER + "/api/accounts/authorize"
TOKEN = ISSUER + "/api/accounts/oauth/token"
JWKS = ISSUER + "/.well-known/jwks.json"
REVOKE = ISSUER + "/api/accounts/oauth/revoke"
DYNAMIC = "dynamic_agent_client"
SCOPE = "chatgpt.tokens.use.direct"
SCOPES = "openid profile email offline_access resource.invoke " + SCOPE
LOGIN_TTL = 600
MODEL = re.compile(r"[a-zA-Z0-9._:-]{1,100}")
# The single-process launcher owns all rotations. Never hold this lock while waiting for the browser.
_session = threading.RLock()
_attempt_lock = threading.Lock()
_pending = None
_notice = ""


def _account(data, slot=None):
    return data["accounts"].get(str(slot or data["selected"]), {})


def enabled(account):
    return bool(account.get("access_token") and SCOPE in account.get("scopes", ()))


def status():
    """A strict allowlist, without email, subject, client ID or token fragments."""
    data = credentials.vault.read()
    active = _account(data)
    with _attempt_lock:
        waiting, notice = _pending is not None, _notice
    return dict(
        accounts=[dict(slot=int(s), signed=bool(a.get("access_token")), enabled=enabled(a))
                  for s, a in data["accounts"].items()],
        selected=data["selected"], authorized=enabled(active),
        models=active.get("models", []) if enabled(active) else [],
        welcome=enabled(active) and not data["welcomed"],
        waiting=waiting, notice=notice, locked=credentials.vault.failed,
    )


def mark_welcome():
    if not credentials.vault.read()["welcomed"]:
        credentials.vault.change(lambda d: d.update(welcomed=True))


def _identity(raw, client_id, nonce, keys):
    header = jwt.get_unverified_header(raw)
    if header.get("alg") != "RS256" or not header.get("kid"):
        raise AccessError("登录签名不符合要求。")
    jwk = next((k for k in keys if k.get("kid") == header["kid"] and k.get("kty") == "RSA"
                and k.get("alg", "RS256") == "RS256" and k.get("use", "sig") == "sig"), None)
    if not jwk:
        raise AccessError("无法验证登录签名。")
    claims = jwt.decode(raw, jwt.PyJWK.from_dict(jwk, algorithm="RS256").key,
                        algorithms=["RS256"], audience=client_id, issuer=ISSUER,
                        options={"require": ["exp", "iss", "aud", "sub", "nonce"]})
    if (not claims.get("sub") or not secrets.compare_digest(claims["nonce"], nonce)
            or claims.get("azp", client_id) != client_id):
        raise AccessError("登录身份校验失败。")
    return claims["sub"]


def _update_grant(account, payload):
    token = payload.get("access_token")
    refresh = payload.get("refresh_token")
    lifetime = payload.get("expires_in")
    if not (isinstance(token, str) and token and token.isascii() and token.isprintable()
            and payload.get("token_type", "").lower() == "bearer"
            and type(lifetime) is int and 0 < lifetime <= 86400):
        raise AccessError("ChatGPT 未返回有效授权。")
    scopes = payload["scope"].split() if "scope" in payload else account.get("scopes", [])
    if "offline_access" in scopes and (not isinstance(refresh, str) or not refresh):
        raise AccessError("未收到有效的续期凭据，请重新登录。")
    account.update(access_token=token, refresh_token=refresh, scopes=scopes, expires=time.time()+lifetime)
    if not enabled(account):
        account["models"] = []


def _catalog(token):
    response = httpx.get(RESOURCE + "/models", headers={"Authorization": "Bearer " + token},
                         timeout=12, follow_redirects=False)
    if response.status_code != 200:
        raise AccessError(http_error(response.status_code))
    models = []
    for item in response.json()["models"]:
        if item.get("visibility") != "list":
            continue
        slug, label = item.get("slug"), item.get("display_name")
        if not isinstance(slug, str) or not MODEL.fullmatch(slug) or any(m["slug"] == slug for m in models):
            continue
        if not isinstance(label, str) or not label.isprintable() or len(label) > 80:
            label = slug
        if token in slug + label or credentials.sensitive(slug) or credentials.sensitive(label):
            continue
        models.append(dict(slug=slug, name=label))
    if not models:
        raise AccessError("此账号暂未返回可用模型，可稍后刷新列表。")
    return models


def http_error(status_code):
    return {400: "订阅不支持当前模型或请求参数，请检查模型选择。",
            401: "ChatGPT 授权失效，请重新登录。",
            403: "此账号、工作区或地区暂不可用，请核对 ChatGPT 权限。",
            429: "ChatGPT 用量或速率受限，请查看订阅用量，稍后再试。",
            503: "ChatGPT 订阅服务暂不可用，请稍后再试。",
            }.get(status_code, "ChatGPT 连接失败，请稍后重试。")


def select(slot):
    with _session:
        def choose(data):
            if not _account(data, slot).get("access_token"):
                raise AccessError("请先登录所选账号。")
            data["selected"] = slot
        credentials.vault.change(choose)


def _clear(slot):
    def discard(data):
        a = _account(data, slot)
        for k in ("access_token", "refresh_token", "id_token", "scopes", "expires", "models"):
            a.pop(k, None)
        if data["selected"] == slot:
            data["selected"] = None
    credentials.vault.change(discard)


def logout(slot):
    with _session:
        cancel()
        a = _account(credentials.vault.read(), slot)
        if not a:
            raise AccessError("未找到登录账号。")
        revoked = False
        if a.get("refresh_token"):
            form = dict(client_id=a["client_id"], token=a["refresh_token"], token_type_hint="refresh_token")
            for attempt in range(2):
                try:
                    res = httpx.post(REVOKE, data=form, timeout=6, follow_redirects=False)
                    revoked = res.status_code == 200
                    if res.status_code < 500:
                        break
                except httpx.HTTPError:
                    pass
                if not attempt:
                    time.sleep(.45)
        _clear(slot)
        return revoked


def _get_token(slot):
    data = credentials.vault.read()
    a = _account(data, slot)
    if not slot or data["selected"] != slot or not enabled(a):
        raise AccessError("请重新连接本局使用的 ChatGPT 账号。")
    if a["expires"] <= time.time()+90:
        if not a.get("refresh_token"):
            raise AccessError("授权已到期，请重新登录。")
        form = dict(grant_type="refresh_token", client_id=a["client_id"],
                    refresh_token=a["refresh_token"], resource=RESOURCE)
        res = httpx.post(TOKEN, data=form, timeout=12, follow_redirects=False)
        if res.status_code != 200:
            if res.status_code in (400, 401) and res.json().get("error") == "invalid_grant":
                _clear(slot)
                raise AccessError("ChatGPT 授权已过期，请重新登录。")
            raise AccessError("ChatGPT 续期失败，请检查网络或重新登录。")
        _update_grant(a, res.json())
        credentials.vault.change(lambda d: d["accounts"].update({str(slot): a}))
        if not enabled(a):
            raise AccessError("请重新授权使用 ChatGPT 订阅。")
    return a["access_token"]


def token_for(slot):
    try:
        with _session:
            return _get_token(slot)
    except AccessError:
        raise
    except Exception:
        raise AccessError("ChatGPT 续期失败，请检查网络或重新登录。") from None


def refresh_models():
    try:
        with _session:
            slot = credentials.vault.read()["selected"]
            models = _catalog(token_for(slot))
            credentials.vault.change(lambda d: _account(d, slot).update(models=models))
    except AccessError:
        raise
    except Exception:
        raise AccessError("未能刷新 ChatGPT 模型，请检查连接。") from None


def binding(slot, model):
    """Only opaque local registration IDs bind matches; never use a different account silently."""
    data = credentials.vault.read()
    a = _account(data, slot)
    if not slot or data["selected"] != slot or not enabled(a):
        raise AccessError("请先登录本局使用的 ChatGPT 账号并授权使用订阅。")
    if not any(m["slug"] == model for m in a.get("models", [])):
        raise AccessError("请刷新 ChatGPT 模型并选择可用模型。")
    return a["binding"]


def _finish(attempt, fields):
    if "error" in fields:
        raise AccessError("已取消或未获授权，原配置保留。")
    client = fields.get("client_id", attempt["client"])
    code = fields.get("code")
    if (not code or not client or client == DYNAMIC or not re.fullmatch(r"[a-zA-Z0-9._:-]{1,256}", client)
            or attempt["client"] != DYNAMIC and attempt["client"] != client):
        raise AccessError("登录回调不匹配，请重新登录。")
    form = dict(grant_type="authorization_code", client_id=client, code=code,
                code_verifier=attempt["verifier"], redirect_uri=attempt["redirect"], resource=RESOURCE)
    result = httpx.post(TOKEN, data=form, timeout=15, follow_redirects=False)
    if result.status_code != 200:
        raise AccessError("登录授权码已失效或被拒绝，请重新登录。")
    payload = result.json()
    keys = httpx.get(JWKS, timeout=12, follow_redirects=False)
    if keys.status_code != 200:
        raise AccessError("无法获取 OpenAI 登录验证信息，请稍后重试。")
    subject = _identity(payload["id_token"], client, attempt["nonce"], keys.json()["keys"])
    with _session:
        accounts = credentials.vault.read()["accounts"]
        existing = next((s for s, a in accounts.items() if a["client_id"] == client), None)
        if attempt["slot"] and str(attempt["slot"]) != existing:
            raise AccessError("登录账号与所选账号不一致。")
        if existing and accounts[existing]["subject"] != subject:
            raise AccessError("登录身份发生变化，原凭据已保留。")
        slot = int(existing) if existing else max(map(int, accounts), default=0)+1
        record = dict(subject=subject, client_id=client, id_token=payload["id_token"],
                      binding=accounts[existing]["binding"] if existing else uuid.uuid4().hex)
        _update_grant(record, payload)
        note = "已登录，请启用 ChatGPT 订阅权限。"
        if enabled(record):
            note = "ChatGPT 订阅已连接。"
            try:
                record["models"] = _catalog(record["access_token"])
            except AccessError as e:
                note = str(e)
            except Exception:
                note = "登录成功，模型列表暂时不可用，请刷新。"
        def commit(data):
            data["accounts"][str(slot)] = record
            data["selected"] = slot
        with _attempt_lock:
            if _pending is not attempt:
                raise AccessError("已取消登录。")
            credentials.vault.change(commit)
        return note


class Listener(HTTPServer):
    allow_reuse_address = False

    def handle_error(self, request, client_address):
        # HTTP callback URLs contain one-time codes. Never print a request/traceback.
        pass

    def get_request(self):
        sock, peer = super().get_request()
        sock.settimeout(3)
        return sock, peer


class Callback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.send_response(code)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_GET(self):
        global _notice, _pending
        a = self.server.attempt
        try:
            parts = urlsplit(self.path)
            args = parse_qs(parts.query, keep_blank_values=True, max_num_fields=24)
            if (parts.path != "/auth/callback" or parts.netloc or parts.scheme or
                    self.headers.get("Host") != urlsplit(a["redirect"]).netloc or
                    any(len(v) != 1 for v in args.values()) or
                    not secrets.compare_digest(args.get("state", [""])[0], a["state"]) or
                    time.monotonic() >= a["until"]):
                return self.send_error(400)
        except (ValueError, TypeError):
            return self.send_error(400)
        with _attempt_lock:
            if _pending is not a or a["used"]:
                return self.send_error(410)
            a["used"] = True
        try:
            message = _finish(a, {k: v[0] for k, v in args.items()})
        except AccessError as exc:
            message = str(exc)
        except Exception:
            message = "ChatGPT 登录未通过校验或网络中断，未更换账号。"
        with _attempt_lock:
            if _pending is a:
                _notice, _pending = message, None
        self.send_response(303)
        self.send_header("Location", a["return_to"])
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        self.end_headers()


def _listen(server, attempt):
    global _notice, _pending
    with server:
        server.timeout = .5
        while time.monotonic() < attempt["until"]:
            with _attempt_lock:
                if _pending is not attempt or attempt["used"]:
                    return
            server.handle_request()
    with _attempt_lock:
        if _pending is attempt:
            _notice, _pending = "登录超时，请重新连接。", None


def cancel():
    global _pending, _notice
    with _attempt_lock:
        _pending, _notice = None, ""


def begin(port, slot=None):
    global _pending, _notice
    data = credentials.vault.read()
    if credentials.vault.failed:
        raise AccessError("Windows 凭据文件无法解锁，未发起登录。")
    if not data["host"]:
        def init_host(d):
            if not d["host"]:
                d["host"] = uuid.uuid4().urn
            return d["host"]
        data["host"] = credentials.vault.change(init_host)
    saved = _account(data, slot) if slot else None
    if slot and not saved:
        raise AccessError("账号不存在，请重新选择。")
    client = saved["client_id"] if saved else DYNAMIC
    try:
        server = Listener(("127.0.0.1", 0), Callback)
    except OSError:
        raise AccessError("无法打开本机登录回调，请稍后重试。") from None
    a = dict(slot=slot, state=secrets.token_urlsafe(32), nonce=secrets.token_urlsafe(32),
             verifier=secrets.token_urlsafe(64), client=client, used=False,
             until=time.monotonic()+LOGIN_TTL,
             redirect=f"http://127.0.0.1:{server.server_port}/auth/callback",
             return_to=f"http://127.0.0.1:{int(port)}/#access")
    server.attempt = a
    challenge = base64.urlsafe_b64encode(hashlib.sha256(a["verifier"].encode()).digest()).decode().rstrip("=")
    params = dict(client_id=client, response_type="code", redirect_uri=a["redirect"], scope=SCOPES,
                  resource=RESOURCE, ext_agent_host_id=data["host"], state=a["state"], nonce=a["nonce"],
                  code_challenge_method="S256", code_challenge=challenge)
    if not saved:
        params["agent_name_hint"] = "DragonLab"
    elif saved.get("access_token") and not enabled(saved):
        params["prompt"] = "consent"
    # Do not send the optional ID-token hint through the user's browser.
    with _attempt_lock:
        if _pending and _pending["used"]:
            server.server_close()
            raise AccessError("正在验证登录，请稍候。")
        _pending, _notice = a, ""
    threading.Thread(target=_listen, args=(server, a), daemon=True).start()
    return AUTHORIZE + "?" + urlencode(params)
