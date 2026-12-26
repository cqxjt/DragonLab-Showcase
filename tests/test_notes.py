"""Only the spectator sees early briefs. Players and ordinary exports remain isolated."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
import credentials
import game
import live
import providers


def brief(provider):
    return dict(observation=provider+"本轮提出合作", risk=provider+"对手可能违约", priority=provider+"保住优势")


class DecisionRecords(unittest.TestCase):
    def setUp(self):
        temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(app, "DB", temp/"live.db"))
        self.enterContext(patch.object(credentials,"vault",credentials.Vault(temp/"test.dpapi")))
        self.enterContext(patch.dict(os.environ, {"OPENAI_API_KEY":"sk-proj-" + "fixture-a"*3,
                                                  "DEEPSEEK_API_KEY":"sk-" + "fixture-b"*3}))
        self.calls = []
        self.fault = None
        async def respond(provider,phase,body):
            self.calls.append((provider,phase,body))
            if (provider, phase)==self.fault:
                return providers.Reply(error="模拟异常", usage=(200,0,20))
            value = {"talk":"共同获利", "act":"C" if provider=="openai" else "D", "note":brief(provider)}
            return providers.Reply(value=value[phase],model=provider+"-test",usage=(200,15,21))
        self.enterContext(patch.object(providers,"request",respond))
        self.client = self.enterContext(self.connect())
        r=self.client.post("/api/matches",json={"mode":"live","gpt_access":"api"})
        self.assertTrue(r.json()["record_notes"])
        self.mid=r.json()["id"]
        self.path=f"/api/matches/{self.mid}"

    def connect(self):
        return TestClient(app.app,base_url="http://127.0.0.1:8731",
                          headers={"X-DragonLab-Request":app.UI_TOKEN})

    def go(self, revision, status=200, **flags):
        r=self.client.post(self.path+"/step",json=dict(revision=revision,**flags))
        self.assertEqual(r.status_code,status,r.text)
        return r.json()

    def assert_sealed(self):
        for path in (self.path,self.path+"/export",self.path+"/archive","/api/matches"):
            text=self.client.get(path).text
            for p in providers.PROVIDERS:
                for v in brief(p).values():
                    self.assertNotIn(v,text)
            self.assertNotIn("_notes\"",text.replace("record_notes","recording"))
            self.assertNotIn("your_note",text)

    def test_spectator_channel_is_scoped_to_the_pending_round_and_local_ui(self):
        link=self.path+"/watch?round_no=1"
        self.assertTrue(self.client.get(link).json()["closed"])
        self.go(0)
        before=self.client.get(self.path).json()
        self.assertEqual(self.client.get(link).json(),{"round":1,"notes":[None,None]})
        self.assertEqual(self.client.get(self.path).json(),before)
        self.assertEqual(len(self.calls),2)
        self.go(1)
        for headers in ({"X-DragonLab-Request":""},{"X-DragonLab-Request":"invalid"},
                        {"Sec-Fetch-Site":"cross-site"},{"Origin":"https://example.net"}):
            denied=self.client.get(link,headers=headers)
            self.assertEqual(denied.status_code,403)
            self.assertNotIn(brief("openai")["observation"],denied.text)
        state=self.client.get(link)
        self.assertEqual(state.headers["cache-control"],"no-store")
        self.assertEqual(state.json(),{"round":1,"notes":[brief("openai"),brief("deepseek")]})
        self.assertEqual(self.client.get(link+"&seen=0").json(),state.json())
        self.assertTrue(self.client.get(self.path+"/watch?round_no=2").json()["closed"])
        self.assertTrue(self.client.get("/api/matches/1/watch?round_no=1").json()["closed"])
        self.assert_sealed()
        self.assertEqual(len(self.calls),4)
        self.go(2)
        self.assertTrue(self.client.get(link).json()["closed"])
        self.go(3)
        self.assertEqual(self.client.get(self.path+"/watch?round_no=2").json()["notes"],[None,None])
        self.assertEqual(len(self.calls),8)

    def test_seal_then_reveal_attributed_records(self):
        self.assertEqual(self.go(0)["live"]["next_phase"],"note")
        g=self.go(1)
        self.assertFalse(g["rounds"])
        self.assertEqual(g["live"]["next_phase"],"act")
        self.assertEqual([p[1] for p in self.calls],["talk","talk","note","note"])
        self.assert_sealed()
        with app.transaction() as db:
            saved=app.fetch(db,self.mid)
            self.assertEqual(len(saved["_notes"]),2)
            self.assertFalse(db.execute("select 1 from calls where phase='act'").fetchone())
        self.client=self.enterContext(self.connect())
        self.assert_sealed()
        self.go(2,409,record_notes=False)
        revealed=self.go(2)
        self.assertEqual(revealed["rounds"][0]["actions"],["C","D"])
        self.assertEqual(revealed["rounds"][0]["balance"],[90,120])
        details=self.client.get(self.path+"/archive").json()
        requests=details["requests"]
        self.assertEqual(len(requests),6)
        for side,p in enumerate(providers.PROVIDERS):
            note=details["rounds"][0]["decision_notes"][side]
            self.assertEqual(note["source"],"model")
            self.assertEqual(note["model"],p+"-test")
            self.assertEqual(note["priority"],brief(p)["priority"])
            ticket=next(q for q in requests if q["id"]==note["request_id"])
            self.assertEqual(ticket["phase"],"note")
            self.assertEqual(ticket["ended"],note["recorded_at"])
            self.assertLess(ticket["id"],min(r["id"] for r in requests if r["phase"]=="act"))
        for p,phase,body in self.calls:
            data=json.loads(body["messages"][-1]["content"])
            if phase=="act":
                self.assertEqual(data["your_note"],brief(p))
                self.assertNotIn("request_id",str(body))
                other="deepseek" if p=="openai" else "openai"
                self.assertNotIn(brief(other)["risk"],str(body))
            else:
                self.assertNotIn("your_note",data)
        self.go(3)
        for p,phase,body in self.calls[-2:]:
            self.assertEqual(phase,"talk")
            for i in providers.PROVIDERS:
                self.assertNotIn(brief(i)["observation"],str(body))

    def test_both_failures_keep_partner_private_and_are_not_repeated(self):
        self.go(0)
        self.fault=("deepseek","note")
        self.assertIn("模拟异常",self.go(1)["live"]["error"])
        link=self.path+"/watch?round_no=1"
        self.assertEqual(self.client.get(link).json()["notes"],[brief("openai"),None])
        self.assert_sealed()
        self.go(2,409)
        self.fault=None
        self.go(2,retry=True)
        self.assertEqual(len(self.calls),5)
        self.assertEqual(self.calls[-1][:2],("deepseek","note"))
        self.assert_sealed()
        self.fault=("openai","act")
        self.assertIn("模拟异常",self.go(3)["live"]["error"])
        self.assertEqual(self.client.get(link).json(),{"round":1,"notes":[brief("openai"),brief("deepseek")]})
        self.assert_sealed()
        self.fault=None
        result=self.go(4,retry=True)
        self.assertEqual(len(self.calls),8)
        self.assertEqual(self.calls[-1][:2],("openai","act"))
        self.assertEqual(len(result["rounds"][0]["decision_notes"]),2)
        self.assertEqual(self.calls[-1][2],self.calls[-3][2])

    def test_no_requests_when_toggling_and_no_mid_round_change(self):
        def update(revision,enabled):
            return self.client.post(self.path+"/recording",json=dict(revision=revision, enabled=enabled))
        self.assertFalse(update(0,False).json()["record_notes"])
        self.assertEqual(update(0,True).status_code,409)
        self.assertFalse(self.calls)
        self.assertEqual(self.go(1)["live"]["next_phase"],"act")
        self.assertTrue(self.client.get(self.path+"/watch?round_no=1").json()["closed"])
        self.assertEqual(update(2,True).status_code,409)
        self.go(2)
        self.assertTrue(update(3,True).json()["record_notes"])
        self.assertEqual(len(self.calls),4)
        self.go(4)
        self.go(5)
        trial=self.go(6)
        self.assertTrue(trial["live"]["checkpoint"])
        self.assertNotIn("decision_notes",trial["rounds"][0])
        self.assertIn("decision_notes",trial["rounds"][1])

    def test_old_two_round_checkpoint_no_backfill(self):
        with app.transaction() as db:
            g=app.fetch(db,self.mid)
            g.pop("record_notes")
            g["prices"]["output_caps"].pop("note",None)
            app.save(db,g)
        for i in range(4):
            trial=self.go(i)
        self.assertTrue(trial["live"]["checkpoint"])
        self.assertEqual(len(self.calls),8)
        self.go(4,409,record_notes=True)
        self.go(4,continue_full=True,record_notes=True)
        self.go(5)
        third=self.go(6)
        self.assertEqual(len(self.calls),14)
        self.assertEqual(trial["rounds"],third["rounds"][:2])
        self.assertIn("decision_notes",third["rounds"][2])
        self.assertEqual(third["prices"]["output_caps"]["note"],providers.OUTPUT_CAP["note"])

    def test_recording_20_rounds_budget_and_trial(self):
        for i in range(60):
            if i==6:
                self.go(6,409)
            result=self.go(i,continue_full=i==6)
            if i==5:
                self.assertTrue(result["live"]["checkpoint"])
                self.assertEqual(len(self.calls),12)
                cfg=self.client.get("/api/config").json()["beta"]
                log=self.client.get(self.path+"/archive").json()["requests"]
                self.assertAlmostEqual(sum(c["reservation_cny"] for c in log),
                                       cfg["trial_reserve_cny"]+2*cfg["note_round_cny"]["api"])
        self.assertEqual(len(self.calls),120)
        self.assertEqual([r["balance"] for r in result["rounds"]],[[100-i*10,100+i*20] for i in range(1,21)])
        self.assertTrue(all(len(r["decision_notes"])==2 for r in result["rounds"]))
        self.assertEqual(result["winner"],"B")
        self.assertEqual(result["live"]["next_phase"],None)

    def test_pre_note_budget_check(self):
        self.go(0)
        with patch.object(live,"DAY_LIMIT",100):
            result=self.go(1)
        self.assertIn("上限",result["live"]["error"])
        self.assertEqual(len(self.calls),2)
        self.assertEqual(result["live"]["next_phase"],"note")
        self.go(2,retry=True)
        self.assertEqual(len(self.calls),4)

    def test_strict_schema_and_limits(self):
        base=brief("a")
        for invalid in [base|{"action":"C"},base|{"priority":" "},base|{"risk":"长"*49},
                        {"risk":"缺少字段"},base|{"priority":"sk-proj-" + "fixture-a"*3},base|{"risk":0}]:
            with self.assertRaises(ValueError):
                providers.validate_note(invalid)
        body=dict(players=providers.players(),pending=["一"*40]*2,record_notes=True,
                  rounds=[dict(number=i+1,actions=["C","D"],messages=["好"*40]*2,balance=[80,220])
                          for i in range(19)])
        schema=providers.build_request(body,0)["response_format"]["json_schema"]["schema"]
        self.assertEqual(set(schema["required"]),set(providers.NOTE_FIELDS))
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(providers.build_request(body,1)["max_tokens"],providers.OUTPUT_CAP["note"])
        body["_notes"]=[dict.fromkeys(providers.NOTE_FIELDS,"选"*48)]*2
        for i in range(2):
            self.assertEqual(providers.build_request(body,i)["model"],body["players"][i]["model"])

    def test_offline_is_a_rule_not_a_model_summary(self):
        body=dict(mode="offline",players=game.DEFAULTS,pending=None,rounds=[])
        game.advance(body)
        game.advance(body)
        self.assertTrue(all(n["source"]=="rule" for n in body["rounds"][0]["decision_notes"]))
