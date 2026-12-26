"""Exercise real PKCE callbacks, signed test identities, Windows storage and SSE framing offline."""
import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import httpx
import jwt
import win32crypt

import app
import credentials as cred
import providers
import subscription as auth
from credentials import AccessError

DEEP = "sk-" + "deepseek-unit-TEST-" + "0"*16 + "1"
OPEN = "sk-proj-" + "openai-TEST-" + "0"*16 + "1"
ACCESS = "fixture_only_access_8hgd_90137"
REFRESH = "fixture_only_refresh_l1ec_93692"
SUB = "fixture_only_sub_8drz_20183"
MODEL = "gpt-local-fixture"
CLIENT = "oaiapp_fixture_209283"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWK = jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key(), as_dict=True) | {"kid":"test","alg":"RS256"}


def identity(params, **overrides):
    claims = dict(iss=auth.ISSUER, sub=SUB, aud=CLIENT, nonce=params["nonce"], exp=int(time.time())+600)
    return jwt.encode(claims | overrides, KEY, algorithm="RS256", headers={"kid":"test"})


def grant(params, **overrides):
    return dict(id_token=identity(params), token_type="Bearer", scope=auth.SCOPES,
                expires_in=3600, access_token=ACCESS, refresh_token=REFRESH) | overrides


def get(url, **kwargs):
    if url == auth.JWKS:
        return httpx.Response(200, json={"keys":[JWK]})
    assert url == auth.RESOURCE+"/models"
    assert kwargs["headers"]["Authorization"].startswith("Bearer "+ACCESS)
    return httpx.Response(200, json={"models":[
        {"slug":MODEL,"visibility":"list","display_name":"GPT 测试模型"},
        {"slug":"private","visibility":"hidden"},
        {"slug":ACCESS,"visibility":"list"},
        {"slug":"<script>","visibility":"list"}]})


def callback(params, **overrides):
    dest = urlsplit(params["redirect_uri"])
    fields = dict(state=params["state"], client_id=CLIENT, code="fixture-code") | overrides
    c = http.client.HTTPConnection("127.0.0.1", dest.port, timeout=5)
    try:
        c.request("GET", dest.path+"?"+urlencode(fields))
        r = c.getresponse()
        return r.status, r.getheader("Location"), r.read()
    finally:
        c.close()


def event(phase="talk", content=None):
    if content is None:
        content = {"action":"C"} if phase=="act" else {"message":"携手获胜"}
    return dict(type="response.completed", response={
        "status":"completed","model":MODEL,
        "usage":{"input_tokens":100,"input_tokens_details":{"cached_tokens":10},"output_tokens":211},
        "output":[{"type":"reasoning","summary":["private"]},
                  {"type":"message","role":"assistant","content":[
                      {"type":"output_text","text":json.dumps(content,ensure_ascii=False)}]}]})


class Fragments(httpx.AsyncByteStream):
    def __init__(self, data):
        self.data = data

    async def __aiter__(self):
        for pos in range(0,len(self.data),7):
            yield self.data[pos:pos+7]


def stream(obj):
    body = b': keepalive\r\n\r\nevent: response.completed\r\ndata: ' + json.dumps(obj,ensure_ascii=False).encode() + b'\r\n\r\n'
    return httpx.Response(200,stream=Fragments(body))


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.tmp/"vault.dpapi"
        self.vault = cred.Vault(self.path)
        self.enterContext(patch.object(cred,"vault",self.vault))
        self.enterContext(patch.object(app, "DB", self.tmp/"games.db"))
        self.enterContext(patch.dict(os.environ, {name:"" for name in cred.KEYS.values()}))
        self.enterContext(patch.object(httpx,"get",side_effect=get))
        self.post = self.enterContext(patch.object(httpx,"post",side_effect=AssertionError("unexpected request")))
        self.c = self.enterContext(TestClient(app.app, base_url="http://127.0.0.1:8731",
                                              headers={"X-DragonLab-Request":app.UI_TOKEN}))
        self.addCleanup(auth.cancel)

    def begin(self, **body):
        r = self.c.post("/api/access/login",json=body)
        self.assertEqual(r.status_code,200,r.text)
        u = urlsplit(r.json()["target"])
        self.assertEqual("https://auth.openai.com/api/accounts/authorize", u.scheme+"://"+u.netloc+u.path)
        query = {k:v[0] for k,v in parse_qs(u.query).items()}
        self.assertEqual(query["code_challenge_method"],"S256")
        self.assertEqual(query["resource"],auth.RESOURCE)
        self.assertIn(auth.SCOPE,query["scope"])
        self.assertFalse({"id_token_hint","client_secret","code_verifier"} & set(query))
        return query

    def test_native_window_masks_entry_and_seals_pipe(self):
        # Control only this isolated Tk instance. No clipboard or real window automation.
        driver = """
import sys, tkinter as tk, runpy
def drive(root):
    field = next(item for f in root.winfo_children() for item in f.winfo_children()
                 if isinstance(item, tk.Entry))
    assert field.cget('show') and not field.cget('exportselection')
    field.insert(0, 'sk-' + 'deepseek-unit-TEST-' + '0'*16 + '1')
    button = next(b for p in root.winfo_children() for row in p.winfo_children()
                    for b in row.winfo_children() if isinstance(b,tk.Button))
    button.invoke()
tk.Tk.mainloop = drive
tk.Tk.update_idletasks = lambda root: root.withdraw()
sys.argv.pop(0)
runpy.run_path(sys.argv[0],run_name='__main__')
"""
        entropy = os.urandom(32)
        p = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", driver,
                            str(cred.KEY_WINDOW), "deepseek"], capture_output=True,
                           input=entropy, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertNotIn(DEEP.encode(),p.stdout+p.stderr)
        payload = json.loads(cred.unprotect(p.stdout, entropy))
        self.assertEqual(payload, {"key":DEEP,"remember":False,"provider":"deepseek"})

    def connect(self, **overrides):
        params = self.begin()
        self.assertEqual(params["client_id"],auth.DYNAMIC)
        self.assertEqual(params["agent_name_hint"],"DragonLab")
        self.post.side_effect = None
        self.post.return_value = httpx.Response(200,json=grant(params,**overrides))
        status, dest, body = callback(params)
        self.assertEqual((status,body),(303,b""))
        self.assertTrue(dest.endswith("/#access"))
        exchange = self.post.call_args.kwargs["data"]
        self.assertEqual(exchange["client_id"],CLIENT)
        self.assertEqual(exchange["redirect_uri"],params["redirect_uri"])
        self.assertNotIn("client_secret", exchange)
        digest = hashlib.sha256(exchange["code_verifier"].encode()).digest()
        self.assertEqual(base64.urlsafe_b64encode(digest).decode().rstrip("="),params["code_challenge"])
        return params

    def test_native_dialog_and_encrypted_storage(self):
        def fake(argv,**kwargs):
            self.assertNotIn(DEEP, str(argv))
            self.assertTrue(set(cred.KEYS.values()).isdisjoint(kwargs["env"]))
            result = json.dumps({"provider":"deepseek","key":DEEP,"remember":True}).encode()
            packet = win32crypt.CryptProtectData(result,"DragonLab",kwargs["input"],None,None,1)
            return cred.subprocess.CompletedProcess(argv,0,stdout=packet)
        with patch.object(cred.subprocess,"run",side_effect=fake):
            r = self.c.post("/api/access/key/prompt",json={"provider":"deepseek"})
        self.assertEqual(r.json(),{"saved":True})
        self.assertEqual(cred.Vault(self.path).token("deepseek"),DEEP)
        self.assertNotIn(DEEP.encode(),self.path.read_bytes())
        self.assertNotIn(DEEP,self.c.get("/api/config").text)
        self.vault.put_key("openai", OPEN)
        self.assertEqual(self.vault.source("openai"),"session")
        self.assertFalse(cred.Vault(self.path).token("openai"))
        with self.assertRaises(AccessError):
            self.vault.put_key("deepseek", OPEN)
        with self.assertRaises(AccessError):
            self.vault.put_key("openai", DEEP)
        self.c.post("/api/access/key/remove",json={"provider":"deepseek"})
        self.assertFalse(cred.Vault(self.path).token("deepseek"))
        self.path.write_bytes(b'unreadable')
        damaged = cred.Vault(self.path)
        self.assertTrue(damaged.failed)
        with self.assertRaises(AccessError):
            damaged.put_key("deepseek",DEEP,True)
        self.assertEqual(self.path.read_bytes(),b'unreadable')

    def test_no_http_secret_input_or_cross_site(self):
        path = "/api/access/key/prompt"
        with patch.object(cred,"prompt_key") as prompt:
            for headers in [{"origin":"https://other.example"},{"Sec-Fetch-Site":"same-site"},
                            {"X-DragonLab-Request":"bogus"},{"Host":"wrong.invalid"}]:
                r=self.c.post(path,json={"provider":"deepseek"},headers=headers)
                self.assertIn(r.status_code,(400,403))
            r=self.c.post(path,json={"provider":"deepseek","secret":DEEP})
            self.assertEqual(r.status_code,422)
            self.assertNotIn(DEEP,r.text)
            prompt.assert_not_called()
        self.assertEqual(self.c.get("/api/config",headers={"Sec-Fetch-Site":"cross-site"}).status_code,403)
        self.assertEqual(self.c.get("/api/config").headers["Referrer-Policy"],"no-referrer")
        self.assertEqual(self.c.get("/api/config").headers["Cache-Control"],"no-store")

    def test_round_trip_and_signout(self):
        first = self.connect()
        data=auth.status()
        self.assertTrue(data["authorized"],data["notice"])
        self.assertEqual(data["models"],[dict(slug=MODEL,name="GPT 测试模型")])
        self.assertTrue(data["welcome"])
        self.c.post("/api/access/welcome",json={})
        self.assertFalse(auth.status()["welcome"])
        self.assertEqual(cred.Vault(self.path).read()["accounts"]["1"]["refresh_token"],REFRESH)
        for value in [ACCESS,REFRESH,SUB,CLIENT,first["ext_agent_host_id"]]:
            self.assertNotIn(value,self.c.get("/api/config").text)
            self.assertNotIn(value.encode(),self.path.read_bytes())
        self.post.reset_mock()
        self.post.return_value = httpx.Response(200)
        self.assertTrue(self.c.post("/api/access/logout",json={"slot":1}).json()["revoked"])
        self.assertEqual(self.post.call_args.args[0],auth.REVOKE)
        self.assertEqual(self.post.call_args.kwargs["data"]["token"],REFRESH)
        self.assertNotIn("access_token",self.vault.read()["accounts"]["1"])
        self.assertFalse(auth.status()["authorized"])
        second=self.begin(slot=1)
        self.assertEqual(second["client_id"],CLIENT)
        self.assertNotIn("agent_name_hint",second)
        self.assertEqual(second["ext_agent_host_id"],first["ext_agent_host_id"])
        self.assertNotEqual(second["state"],first["state"])
        self.assertNotEqual(second["nonce"],first["nonce"])
        self.assertNotEqual(second["code_challenge"],first["code_challenge"])
        callback(second, client_id="wrong")
        self.assertEqual(self.post.call_count,1)

    def test_invalid_state_denied_and_scope(self):
        params=self.begin()
        self.assertEqual(callback(params,state="wrong")[0],400)
        self.assertEqual(callback(params,error="access_denied")[0],303)
        self.post.assert_not_called()
        self.assertFalse(auth.status()["authorized"])
        self.connect(scope="openid email profile")
        self.assertFalse(auth.status()["authorized"])
        self.assertEqual(auth.status()["models"],[])
        retry = self.begin(slot=1)
        self.assertEqual(retry["prompt"],"consent")
        self.assertEqual(retry["client_id"],CLIENT)

    def test_wrong_identity_never_replaces_credentials(self):
        self.connect()
        for invalid in [dict(nonce="wrong"),dict(aud="wrong"),dict(iss="wrong"),dict(exp=1),dict(sub="wrong")]:
            params=self.begin(slot=1)
            payload=grant(params,id_token=identity(params,**invalid),access_token="should-not-be-used")
            self.post.return_value=httpx.Response(200,json=payload)
            callback(params)
            self.assertEqual(auth.token_for(1),ACCESS)
        params=self.begin(slot=1)
        payload=grant(params,id_token="malformed",access_token="should-not-be-used")
        self.post.return_value=httpx.Response(200,json=payload)
        callback(params)
        self.assertEqual(auth.token_for(1),ACCESS)

    def test_rotate_once_and_persist(self):
        params = self.connect(expires_in=5)
        self.post.reset_mock()
        self.post.return_value = httpx.Response(200,json=grant(params,access_token=ACCESS+"2",refresh_token=REFRESH+"2"))
        with ThreadPoolExecutor(3) as pool:
            self.assertEqual(list(pool.map(auth.token_for, [1]*3)),[ACCESS+"2"]*3)
        self.assertEqual(self.post.call_count,1)
        self.assertEqual(self.post.call_args.kwargs["data"]["refresh_token"],REFRESH)
        self.assertEqual(cred.Vault(self.path).read()["accounts"]["1"]["refresh_token"],REFRESH+"2")


    def plan(self):
        self.connect()
        self.vault.put_key("deepseek",DEEP)
        self.vault.put_key("openai",OPEN)
        bad = self.c.post("/api/matches",json={"mode":"live","slot":1,"model":"not-in-catalog"})
        self.assertEqual(bad.status_code,422)
        r = self.c.post("/api/matches",json={"mode":"live","slot":1,"model":MODEL,"record_notes":False})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["gpt_access"],"subscription")
        self.assertNotIn("_profile",r.json())
        return "/api/matches/"+str(r.json()["id"])

    def test_plan_and_api_accounting(self):
        path = self.plan()
        calls = []
        async def send(client,request,**kwargs):
            body = json.loads(request.content)
            calls.append((str(request.url),request.headers["authorization"],body))
            if str(request.url)==auth.RESOURCE+"/responses":
                return stream(event("act" if "action" in body["instructions"] else "talk"))
            self.assertEqual(str(request.url),providers.PROVIDERS["deepseek"]["url"])
            content = {"message":"一起合作"} if "message" in body["messages"][0]["content"] else {"action":"C"}
            return httpx.Response(200,json={
                "model":"ds","usage":{"prompt_tokens":302,"completion_tokens":10},
                "choices":[{"finish_reason":"stop","message":{"content":json.dumps(content)}}]})
        with patch.object(httpx.AsyncClient,"send",send):
            for i in range(4):
                r = self.c.post(path+"/step",json={"revision":i})
                self.assertEqual(r.status_code,200,r.text)
                self.assertFalse(r.json()["live"]["error"],r.json()["live"])
        record = self.c.get(path+"/archive").json()
        self.assertEqual(len(calls),8)
        self.assertTrue(record["live"]["checkpoint"])
        self.assertAlmostEqual(record["api_cost_cny"],4*(302*2000+10*8000)/providers.UNIT)
        self.assertEqual(record["live"]["usage"][0]["output_tokens"],4*211)
        self.assertEqual(record["live"]["usage"][0]["cost_cny"],0)
        self.assertEqual(record["rounds"][-1]["balance"],[120,120])
        for endpoint,header,body in calls:
            if endpoint.endswith("/responses"):
                self.assertEqual(header,"Bearer "+ACCESS)
                self.assertTrue(body["stream"])
                self.assertFalse(body["store"])
                self.assertEqual(body["model"],MODEL)
                self.assertTrue(isinstance(body["input"],list))
                self.assertFalse({"messages","max_output_tokens","temperature","previous_response_id"} & set(body))
            else:
                self.assertEqual(header,"Bearer "+DEEP)
            self.assertFalse(any(key in str(body) for key in [ACCESS,REFRESH,OPEN,DEEP,SUB]))
        for v in [ACCESS,REFRESH,OPEN,DEEP,CLIENT,SUB,"private",self.vault.read()["accounts"]["1"]["binding"]]:
            self.assertNotIn(v,str(record))
        for v in [ACCESS,REFRESH,DEEP,OPEN,CLIENT,SUB]:
            self.assertNotIn(v.encode(),app.DB.read_bytes())
        # Reload the protected account as a new process would. The same game is still
        # bound to the same registration, not just the display name or slot number.
        with patch.object(cred, "vault", cred.Vault(self.path)), patch.object(httpx.AsyncClient,"send",send):
            self.assertFalse(cred.vault.token("openai"))
            self.assertEqual(self.c.post(path+"/step",json={"revision":4,"continue_full":True}).status_code,422)
            cred.vault.put_key("deepseek", DEEP)
            self.assertEqual(self.c.post(path+"/step",json={"revision":4}).status_code,409)
            for i in range(4,40):
                step = self.c.post(path+"/step",json={"revision":i,"continue_full":i==4})
                self.assertEqual(step.status_code,200,step.text)
                self.assertFalse(step.json()["live"]["error"])
            final = self.c.get(path+"/archive").json()
            self.assertEqual([r["balance"] for r in final["rounds"]], [[100+10*i]*2 for i in range(1,21)])
            self.assertEqual(final["winner"],"draw")
            self.assertEqual(len(final["requests"]),80)
            self.assertTrue(all(item["reservation_cny"]==0 and item["cost_cny"]==0
                                for item in final["requests"] if item["provider"]=="chatgpt"))
            self.assertAlmostEqual(final["api_cost_cny"],record["api_cost_cny"]*10)
            self.assertEqual(len(calls),80)

    def test_limit_cannot_invoke_paid_fallback(self):
        path = self.plan()
        targets=[]
        async def limited(client,request,**kwargs):
            targets.append(str(request.url))
            if str(request.url)==auth.RESOURCE+"/responses":
                return httpx.Response(429, text=ACCESS)
            return httpx.Response(401, text=DEEP)
        with patch.object(httpx.AsyncClient,"send",limited):
            result=self.c.post(path+"/step",json={"revision":0}).json()
            self.assertIn("429",result["live"]["error"])
            self.assertNotIn(ACCESS,str(result))
            self.assertNotIn(DEEP,str(result))
            self.assertEqual(self.c.post(path+"/step",json={"revision":1}).status_code,409)
            self.vault.change(lambda d: d["accounts"]["1"].update(binding="another-account"))
            self.assertEqual(self.c.post(path+"/step",json={"revision":1,"retry":True}).status_code,422)
        self.assertCountEqual(targets,[auth.RESOURCE+"/responses",providers.PROVIDERS["deepseek"]["url"]])

    def test_subscription_truncation_preserves_usage_but_never_a_partial_action(self):
        self.connect()
        for reason, expected in [("max_output_tokens","截断"),("content_filter","拒绝"),("unknown","未完整结束")]:
            obj=event("act")
            obj["type"]="response.incomplete"
            obj["response"].update(status="incomplete",incomplete_details=dict(reason=reason,detail=ACCESS))
            sent=[]
            async def fake(client,request,**kwargs):
                sent.append(str(request.url))
                return stream(obj)
            with self.subTest(reason=reason), patch.object(httpx.AsyncClient,"send",fake):
                reply=asyncio.run(providers.plan_request(1,"act",{}))
                self.assertEqual(sent,[auth.RESOURCE+"/responses"])
                self.assertIsNone(reply.value)
                self.assertIn(expected,reply.error)
                self.assertEqual(reply.usage,(100,10,211))
                self.assertNotIn(ACCESS,str(reply))

    def test_partial_denied_and_secret_responses(self):
        self.connect()
        for obj in [{"type":"response.output_text.delta","delta":"C"},
                    {"type":"response.failed","response":{"error":{"code":"subscription_sharing_usage_limit_exceeded"}}},
                    event("talk",{"message":ACCESS}),event("talk",{"message":REFRESH})]:
            async def fake(client,request,**kwargs):
                return stream(obj)
            with patch.object(httpx.AsyncClient,"send",fake):
                value=asyncio.run(providers.plan_request(1,"talk",{}))
            self.assertIsNone(value.value)
            self.assertNotIn(ACCESS,str(value))
            self.assertNotIn(REFRESH,str(value))
            self.assertTrue(value.error)
