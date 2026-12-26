"""Persona cards are opt-in, seat-scoped, and never alter the referee."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
import credentials
import game
import providers

A=dict(title="守信的龙",bio="只在季风开始的时候扬帆。",cooperation=98,risk=8,forgiveness=91)
B=dict(title="冒险的鲸",bio="优先登上观星台。",cooperation=9,risk=93,forgiveness=10)


class Personas(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(app,"DB",root/"arena.sqlite3"))
        self.enterContext(patch.object(credentials,"vault",credentials.Vault(root/"test.dpapi")))
        self.enterContext(patch.dict(os.environ,{"OPENAI_API_KEY":"sk-proj-" + "fixture-mint"*2,
                                                 "DEEPSEEK_API_KEY":"sk-" + "fixture-blue"*2}))
        self.client=self.enterContext(TestClient(app.app,base_url="http://127.0.0.1:8731",
                                                 headers={"X-DragonLab-Request":app.UI_TOKEN}))
        self.calls=[]
        async def fake(provider,phase,body):
            self.calls.append((provider,phase,body))
            facts=json.loads(body["messages"][1]["content"])
            card=facts.get("your_persona",{})
            result={"talk":"先听听你的意见。","note":dict.fromkeys(providers.NOTE_FIELDS,"仅供测试"),
                    "act":"D" if card.get("合作意愿",50)<40 else "C"}[phase]
            return providers.Reply(value=result,model="unit",usage=(100,0,10))
        self.enterContext(patch.object(providers,"request",fake))

    def create(self,real=False,**options):
        args=dict(mode="live",gpt_access="api") if real else dict(a=game.DEFAULTS[0],b=game.DEFAULTS[1])
        r=self.client.post("/api/matches",json={**args,**options})
        self.assertEqual(r.status_code,200,r.text[:90])
        self.path="/api/matches/"+str(r.json()["id"])
        return r.json()

    def post(self,route,revision,status=200,**options):
        r=self.client.post(self.path+route,json=dict(revision=revision,**options))
        self.assertEqual(r.status_code,status,r.text[:120])
        return r.json()

    def test_library_is_private_and_never_activates_itself(self):
        resp=self.client.get("/api/personas")
        self.assertEqual(resp.status_code,200)
        self.assertEqual(resp.json()["revision"],0)
        self.assertEqual(self.client.get("/api/personas",headers={"X-DragonLab-Request":"x"}).status_code,403)
        data={"revision":0,"cards":[A,B]}
        self.assertEqual(self.client.post("/api/personas",json=data).status_code,200)
        self.assertEqual(self.client.post("/api/personas",json=data).status_code,409)
        self.assertEqual(self.client.get("/api/personas").json()["cards"],[A,B])
        for p in ("/api/config","/api/matches"):
            self.assertNotIn(A["bio"],self.client.get(p).text)
        g=self.create(True)
        self.assertNotIn("persona_log",g)
        for i in range(3):
            expected=[providers.build_request(g,j) for j in range(2)]
            self.post("/step",i)
            with app.transaction() as db:
                g=app.fetch(db,g["id"])
            for j in range(2):
                sent=next(body for provider,_,body in self.calls[-2:] if provider==g["players"][j]["provider"])
                self.assertEqual(sent,expected[j])
                self.assertNotIn("persona",str(sent))
                self.assertNotIn(A["bio"],str(sent))

    def test_each_provider_receives_only_their_own_card_in_all_three_phases(self):
        g=self.create(True,personas=[A,B])
        self.assertEqual(g["persona_log"][0]["cards"],[A,B])
        self.assertFalse(self.calls)
        for i in range(3):
            g=self.post("/step",i)
        self.assertEqual(g["rounds"][0]["actions"],["C","D"])
        self.assertEqual(g["rounds"][0]["balance"],[90,120])
        self.assertEqual(len(self.calls),6)
        for provider,phase,body in self.calls:
            mine,other=(A,B) if provider=="openai" else (B,A)
            rules,context=body["messages"]
            self.assertIn("your_persona",rules["content"])
            self.assertNotIn(mine["bio"],rules["content"])
            self.assertNotIn(other["bio"],str(body))
            self.assertEqual(json.loads(context["content"])["your_persona"]["设定"],mine["bio"])
        self.assertNotIn(A["bio"],self.client.get("/api/matches").text)
        self.assertEqual(self.client.get(self.path+"/archive").json()["persona_log"],g["persona_log"])

    def test_change_after_talk_once_then_restore_and_fully_disable(self):
        self.create(True,personas=[B,None])
        talked=self.post("/step",0)
        saved=self.post("/personas",1,cards=[None,B],scope="round")
        self.assertEqual(saved["pending"],talked["pending"])
        self.assertEqual(saved["persona_log"][-1]["phase"],"note")
        self.assertEqual(len(self.calls),2)
        self.post("/personas",1,409,cards=[A,A],scope="match")
        self.post("/step",2)
        g=self.post("/step",3)
        self.assertEqual(g["rounds"][0]["actions"],["C","D"])
        for j in (4,5,6):
            g=self.post("/step",j)
        self.assertEqual(g["rounds"][1]["actions"],["D","C"])
        g=self.post("/personas",7,cards=[None,None],scope="match")
        self.assertEqual(len(self.calls),12)
        pure=copy.deepcopy(g)
        pure.pop("persona_log")
        for i in (0,1):
            self.assertEqual(providers.build_request(g,i),providers.build_request(pure,i))

    def test_after_notes_cannot_rewrite_old_briefs_or_repeat_calls(self):
        self.create(True)
        self.post("/step",0)
        self.post("/step",1)
        s=self.post("/personas",2,cards=[B,None],scope="round")
        self.assertEqual(s["persona_log"][-1]["phase"],"act")
        self.assertNotIn("_notes",s)
        self.assertEqual(len(self.calls),4)
        done=self.post("/step",3)
        self.assertEqual(len(self.calls),6)
        self.assertEqual(done["rounds"][0]["actions"],["D","C"])
        self.assertEqual(done["rounds"][0]["decision_notes"][0]["priority"],"仅供测试")

    def test_no_change_during_request_retry_or_after_winner(self):
        g=self.create(True)
        with app.transaction() as db:
            db.execute("INSERT INTO calls(mid,round_no,phase,side,provider,model,started,status,reserved) "
                       "VALUES (?,1,'talk',0,'openai','test','test','pending',0)",(g["id"],))
        self.post("/personas",0,409,cards=[A,B],scope="match")
        with app.transaction() as db:
            db.execute("UPDATE calls SET status='error' WHERE mid=?",(g["id"],))
            g=app.fetch(db,g["id"])
            g["_error"]="测试暂停"
            app.save(db,g)
        self.post("/personas",0,409,cards=[A,B],scope="match")
        g=self.create()
        for i in range(40):self.post("/step",i)
        self.post("/personas",40,409,cards=[A,B],scope="match")

    def test_validated_data_never_echoes_secrets(self):
        self.create()
        for edit in (dict(bio="sk-"+"z"*25),dict(bio="sk-proj-" + "fixture-mint"*2),dict(title=" "),
                     dict(bio="a"*121),dict(risk=True),dict(cooperation=-1),dict(forgiveness=101),
                     dict(bio="test\u202e123"),dict(backend="arbitrary")):
            for path,data in (("/api/personas",{}),(self.path+"/personas",dict(scope="match"))):
                r=self.client.post(path,json=dict(revision=0,cards=[{**A,**edit},B],**data))
                self.assertEqual(r.status_code,422)
                self.assertNotIn("sk-proj-" + "fixture-mint"*2,r.text)
                self.assertNotIn("z"*25,r.text)
        self.post("/personas",0,422,cards=[A],scope="match")
        self.assertEqual(self.client.get(self.path).json()["revision"],0)
        self.assertFalse(self.calls)

    def test_offline_card_changes_action_without_touching_other_seat(self):
        g=self.create(personas=[B,None])
        self.assertEqual(g["revision"],0)
        self.post("/step",0)
        first=self.post("/step",1)["rounds"][0]
        self.assertEqual(first["actions"],["D","C"])
        self.assertIn(B["title"],first["decision_notes"][0]["priority"])
        self.post("/personas",2,cards=[None,None],scope="match")
        self.post("/step",3)
        restored=self.post("/step",4)
        self.assertEqual(restored["rounds"][-1]["actions"],["C","C"])
        self.assertEqual(restored["rounds"][0],first)
        self.assertFalse(self.calls)

    def test_full_context_with_cards_preserves_budgets_actions_notes_and_current_talk(self):
        for plan in (False,True):
            for word in ('🐟','"'):
                card={**A,"title":word*12,"bio":word*120}
                g=self.create(True,personas=[card,None])
                if plan:g["players"]=providers.players("x"*100)
                for _ in range(19):
                    game.advance(g,[word*40]*2)
                    game.advance(g,["D","C"])
                for phase in ("talk","note","act"):
                    if phase=="note":g["pending"]=[word*40]*2
                    if phase=="act":g["_notes"]=[dict.fromkeys(providers.NOTE_FIELDS,word*48)]*2
                    body=providers.build_request(g,0)
                    facts=json.loads((body.get("input") or body["messages"])[-1]["content"])
                    self.assertEqual(facts["your_persona"]["设定"],card["bio"])
                    self.assertEqual(len(facts["actions"]),19)
                    self.assertLessEqual(len(json.dumps(body,ensure_ascii=False).encode())+384,providers.INPUT_CAP)
                    if phase!="talk":self.assertEqual(facts["messages"]["我方"],word*40)
                    if phase=="act":self.assertEqual(facts["your_note"],g["_notes"][0])
                    self.assertNotIn("your_persona",str(providers.build_request(g,1)))
