"""No external I/O. Exercise the same provider payloads, SQLite and FastAPI routes."""
import asyncio
import json
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import app
import live
import providers
import credentials

KEYS = {"OPENAI_API_KEY":"sk-proj-" + "fixture-a"*3, "DEEPSEEK_API_KEY":"sk-" + "fixture-b"*3}


class LiveTest(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(credentials, "vault", credentials.Vault(Path(root)/"credentials.dpapi")))
        self.enterContext(patch.object(app, "DB", Path(root)/"live.db"))
        self.enterContext(patch.dict(os.environ, KEYS))
        self.calls = []
        self.respond = lambda provider,phase: providers.Reply(
            value=provider+"谈判" if phase=="talk" else "C",
            model="returned-"+provider, usage=(400,100,10))
        async def mock(provider,phase,body):
            self.calls.append((provider,phase,body))
            return self.respond(provider,phase)
        self.enterContext(patch.object(providers,"request",mock))
        self.client = self.enterContext(TestClient(app.app, base_url="http://127.0.0.1:8731",
                                                   headers={"X-DragonLab-Request": app.UI_TOKEN}))
        self.path = self.create()

    def create(self):
        res=self.client.post("/api/matches",json={"mode":"live","gpt_access":"api","record_notes":False})
        self.assertEqual(res.status_code,200,res.text)
        return "/api/matches/"+str(res.json()["id"])

    def go(self, rev, path=None, code=200, **kwargs):
        r=self.client.post((path or self.path)+"/step",json=dict(revision=rev,**kwargs))
        self.assertEqual(r.status_code,code,r.text)
        return r.json()

    def test_no_keys_or_client_override(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":KEYS["DEEPSEEK_API_KEY"]}):
            self.assertFalse(self.client.get("/api/config").json()["beta"]["ready"])
            self.go(0,code=422)
        with patch.dict(os.environ,{"OPENAI_API_KEY":""}):
            self.assertFalse(self.client.get("/api/config").json()["beta"]["ready"])
            self.assertEqual(self.client.post("/api/matches",json={"mode":"live"}).status_code,422)
            self.go(0,code=422)
        self.assertEqual(self.client.post("/api/matches",json={"mode":"live","model":"oops"}).status_code,422)
        self.assertEqual(self.client.post(self.path+"/step", json={"revision":0},
                                          headers={"Origin":"https://example.com"}).status_code,403)
        self.assertFalse(self.calls)
        for secret in KEYS.values():
            self.assertNotIn(secret,self.client.get("/api/config").text)

    def test_trial_gate_and_full_game(self):
        self.assertFalse(self.calls)
        beta = self.client.get("/api/config").json()["beta"]
        for i in range(4):
            g=self.go(i)
        self.assertTrue(g["live"]["checkpoint"])
        self.assertEqual(len(self.calls),8)
        trial = self.client.get(self.path+"/archive").json()
        self.assertAlmostEqual(beta["trial_reserve_cny"], sum(r["reservation_cny"] for r in trial["requests"]))
        self.go(4,code=409)
        self.go(4,code=409,retry=True)
        self.assertEqual(len(self.calls),8)
        self.client.post(self.path+"/pause",json={})
        for i in range(4,40):
            g=self.go(i,continue_full=i==4)
        self.assertEqual(g["rounds"][-1]["balance"],[300,300])
        self.assertEqual(g["winner"],"draw")
        self.go(40,code=409)
        self.assertEqual(len(self.calls),80)
        for index,(provider,phase,body) in enumerate(self.calls):
            side=0 if provider=="openai" else 1
            data=json.loads(body["messages"][-1]["content"])
            self.assertEqual(data["you"],"AB"[side])
            self.assertLessEqual(len(data["recent"]),2)
            self.assertEqual(len(data["actions"]),index//4)
            self.assertEqual("messages" in data,phase=="act")
            self.assertFalse({"strategy","requests","error","players","interventions"} & set(data))
        exported=self.client.get(self.path+"/archive").json()
        self.assertEqual(len(exported["requests"]),80)
        self.assertEqual(exported["requests"][0]["returned_model"],"returned-openai")
        self.assertEqual(exported["milestones"],{"首次背叛":None,"反击":None,"重新合作":None})
        self.assertEqual([e["kind"] for e in exported["interventions"]],
                         ["create","trial_pause","manual_pause","continue_full"])
        expected=40*(300*5400+100*540+10*32400+300*2000+100*40+10*8000)/providers.UNIT
        self.assertEqual(exported["api_cost_cny"],expected)
        self.assertEqual(exported["live"]["budget"]["match"]["held"],0)
        self.assertEqual(len(self.calls),80)

    def test_live_default_and_classic_rules(self):
        self.respond=lambda p,phase:providers.Reply("D" if phase=="act" else "你好",model=p,usage=(100,0,5))
        for i in range(40):
            g=self.go(i,continue_full=i==4)
        self.assertEqual(g['rounds'][-1]['balance'],[0,0])
        self.assertEqual(len(self.calls),80)
        for item in (g,self.client.get(self.path+'/export').json(),self.client.get('/api/matches').json()[0]):
            self.assertEqual(item['winner'],'double_loss')
            self.assertEqual(item['survival_threshold'],150)
        self.assertIsNone(g["live"]["next_phase"])
        self.go(40,code=409)
        body=dict(mode="live",gpt_access="api",ruleset="classic")
        self.assertEqual(self.client.post("/api/matches",json=body|{"survival_threshold":1}).status_code,422)
        classic=self.client.post("/api/matches",json=body).json()
        self.assertIsNone(classic["survival_threshold"])
        self.assertEqual(len(self.calls),80)

    def test_confirm_when_daily_budget_exhausted(self):
        for i in range(4):
            self.go(i)
        for flag in ("false", 1):
            self.go(4, code=422, continue_full=flag)
        with patch.object(live, "DAY_LIMIT", 1):
            paused = self.go(4, continue_full=True)
        self.assertEqual(len(self.calls), 8)
        self.assertIn("当日", paused["live"]["error"])
        self.assertFalse(paused["live"]["checkpoint"])
        self.go(5, code=409)
        resumed = self.go(5, retry=True)
        self.assertTrue(resumed["pending"])
        self.assertEqual(len(self.calls), 10)

    def test_one_sided_failure_stays_private_retry_only_failed_side(self):
        self.go(0)
        self.respond=lambda p,phase: (providers.Reply("D",model="gpt",usage=(200,0,8))
                                      if p=="openai" else providers.Reply(error="无效秘密行动",usage=(302,30,9)))
        g=self.go(1)
        self.assertIn("无效秘密行动",g["live"]["error"])
        self.assertTrue(g["pending"])
        self.assertFalse(g["rounds"])
        for url in [self.path,"/api/matches",self.path+"/export",self.path+"/archive"]:
            text=self.client.get(url).text
            self.assertNotIn('"D"',text)
            self.assertNotIn('"value"',text)
        spent=g["api_cost_cny"]
        self.go(2,code=409)
        self.go(1,code=409,retry=True)
        self.assertEqual(len(self.calls),4)
        self.respond=lambda *a:providers.Reply("C",model="ds",usage=(200,0,8))
        g=self.go(2,retry=True)
        self.assertEqual(len(self.calls),5)
        self.assertEqual(self.calls[-1][0],"deepseek")
        self.assertEqual(g["rounds"][0]["balance"],[120,90])
        self.assertGreater(g["api_cost_cny"],spent)

    def test_limits_before_call(self):
        for index,limit in enumerate(["MATCH_LIMIT","DAY_LIMIT","STAGE_LIMIT"]):
            with patch.object(live,limit,1):
                g=self.go(index,retry=bool(index))
                self.assertIn("上限",g["live"]["error"])
                self.assertFalse(self.calls)
                self.assertEqual(g["live"]["budget"]["match"]["held"],0)
        self.go(3,retry=True)
        self.assertEqual(len(self.calls),2)

    def test_inflight_and_duplicate_tabs(self):
        other=self.create()
        ticket=threading.Event()
        release=threading.Event()
        async def delayed(provider,phase,body):
            ticket.set()
            while not release.is_set():
                await asyncio.sleep(.01)
            return self.respond(provider,phase)
        ceiling=sum(providers.reserve(p,"talk") for p in providers.PROVIDERS)
        with patch.object(live,"STAGE_LIMIT",ceiling), patch.object(providers,"request",delayed):
            with ThreadPoolExecutor(1) as pool:
                first=pool.submit(self.go,0)
                try:
                    self.assertTrue(ticket.wait(5))
                    g=self.client.get(self.path).json()
                    self.assertTrue(g["live"]["busy"])
                    self.assertEqual(g["live"]["budget"]["stage"]["held"],ceiling/providers.UNIT)
                    self.go(0,code=409)
                    self.assertIn("阶段累计",self.go(0,path=other)["live"]["error"])
                finally:
                    release.set()
                self.assertEqual(first.result(timeout=5)["revision"],1)

    def test_timeout_hold_restart(self):
        self.respond=lambda *a:providers.Reply(error="调用超时")
        g=self.go(0)
        held=g["live"]["budget"]["match"]["held"]
        self.assertGreater(held,0)
        self.assertEqual(g["api_cost_cny"],0)
        self.go(1,code=409)
        # Simulate loss of power after both holds and the first valid response.
        with app.transaction() as db:
            raw=app.fetch(db,g["id"])
            jobs=live.plan(db,raw,True,False)
            live.receive(db,raw,jobs[0][0],providers.Reply("原发言",model="gpt",usage=(50,0,5)))
            app.save(db,raw)
        with TestClient(app.app,base_url="http://127.0.0.1:8731") as c:
            recovered=c.get(self.path).json()
            self.assertIn("重启",recovered["live"]["error"])
            self.assertFalse(recovered["live"]["busy"])
            self.assertGreater(recovered["live"]["budget"]["match"]["held"],held)
            self.assertNotIn("原发言",c.get(self.path+"/export").text)
        self.respond=lambda *a:providers.Reply("新发言",model="ds",usage=(50,0,5))
        game=self.go(recovered["revision"],retry=True)
        self.assertEqual(game["pending"],["原发言","新发言"])
        self.assertEqual(len(self.calls),3)


class AdapterTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ,KEYS))

    def test_bad_responses_never_accepted(self):
        for content in ['','{"action": "yes"}','{"action":"D","action":"C"}',
                        '{"action":"C","other":true}','{"action":12}', '{}', 'not JSON']:
            answer={"model":"ds","usage":{"prompt_tokens":201,"completion_tokens":7},
                    "choices":[{"finish_reason":"stop","message":{"content":content}}]}
            r=providers.decode_reply(answer,"act")
            self.assertIsNone(r.value)
            self.assertTrue(r.error)
            self.assertEqual(r.usage,(201,0,7))
        self.assertIsNone(providers.parse_usage({"prompt_tokens":10,"prompt_cache_hit_tokens":50,"completion_tokens":5}))
        self.assertIsNone(providers.decode_reply({},"talk").usage)

    def test_public_message_length_and_redaction(self):
        for message, ok in [("好"*40, True), ("好"*41, False), (KEYS["OPENAI_API_KEY"], False)]:
            answer = {"model":"ds", "usage":{"prompt_tokens":201, "completion_tokens":48},
                      "choices":[{"finish_reason":"stop", "message":{"content":json.dumps({"message":message})}}]}
            reply = providers.decode_reply(answer, "talk")
            self.assertEqual(reply.value, message if ok else None)
            self.assertEqual(reply.usage, (201, 0, 48))
            self.assertNotIn(KEYS["OPENAI_API_KEY"], str(reply))

    async def test_failure_redaction_and_no_retries(self):
        seen=[]
        async def deny(client,request,**kwargs):
            seen.append(str(request.url))
            return httpx.Response(401,request=request,text=KEYS["OPENAI_API_KEY"])
        with patch.object(httpx.AsyncClient,"send",deny):
            r=await providers.request("openai","talk",{})
        self.assertEqual(len(seen),1)
        self.assertTrue(r.rejected)
        self.assertNotIn(KEYS["OPENAI_API_KEY"],str(r))
        async def timeout(*args,**kwargs):
            raise httpx.ReadTimeout("opaque")
        with patch.object(httpx.AsyncClient,"send",timeout):
            r=await providers.request("deepseek","talk",{})
        self.assertIn("超时",r.error)
        self.assertFalse(r.rejected)

    def test_distinct_wire_formats(self):
        game=dict(players=providers.players(),rounds=[],pending=["同意","继续"])
        a,b=[providers.build_request(game,i) for i in range(2)]
        self.assertEqual(a["response_format"]["type"],"json_schema")
        self.assertFalse(a["store"])
        self.assertEqual(a["max_completion_tokens"],providers.OUTPUT_CAP["act"])
        self.assertEqual(b["thinking"],{"type":"disabled"})
        self.assertEqual(b["response_format"]["type"],"json_object")
        self.assertEqual(b["max_tokens"],providers.OUTPUT_CAP["act"])
        game["pending"]=["很长"*5000,"合作"]
        with self.assertRaises(ValueError):
            providers.build_request(game,1)
