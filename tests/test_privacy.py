"""Synthetic-only checks for credential routing, private text and share exports."""
import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import app
import credentials
import launch
import providers
import subscription


class Privacy(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(app, "DB", root / "temporary.sqlite3"))
        self.vault = credentials.Vault(root / "fixture.dpapi")
        self.enterContext(patch.object(credentials, "vault", self.vault))
        self.enterContext(patch.dict(os.environ, {
            "OPENAI_API_KEY": "sk-proj-" + "fixture-a" * 3,
            "DEEPSEEK_API_KEY": "sk-" + "fixture-b" * 3,
        }))
        self.client = self.enterContext(TestClient(app.app, base_url="http://127.0.0.1:8731",
            headers={"X-DragonLab-Request": app.UI_TOKEN}))

    def test_provider_mismatch_never_leaves_process(self):
        for prefix in ("sk-proj-", "sk-svcacct-", "sk-admin-"):
            value = prefix + "fixture-only" * 3
            with patch.dict(os.environ, {"DEEPSEEK_API_KEY": value}), self.subTest(prefix=prefix):
                with self.assertRaises(launch.LaunchError):
                    launch.read_keys()
                self.assertFalse(providers.settings()["api_ready"])
                with patch.object(httpx.AsyncClient, "post") as post:
                    rejected = asyncio.run(providers.request("deepseek", "talk", {}))
                    self.assertTrue(rejected.rejected)
                    post.assert_not_called()
                self.assertNotIn(value, self.client.get("/api/config").text)

    def test_wrong_saved_or_duplicate_key_never_used(self):
        self.vault.data["keys"]["openai"] = "sk-admin-" + "fixture-only" * 3
        self.assertFalse(providers.key("openai"))
        self.vault.data["keys"]["openai"] = os.environ["DEEPSEEK_API_KEY"]
        self.assertFalse(providers.key("openai"))
        self.assertFalse(providers.key("deepseek"))

    def test_replay_only_shares_results(self):
        calls = []
        async def pretend(provider, phase, body):
            calls.append(provider)
            return providers.Reply(value="C" if phase=="act" else "模拟发言",
                                   model="fixture-model", usage=(100,0,10))
        self.enterContext(patch.object(providers, "request", pretend))
        card = dict(title="示例",bio="这是一段私密人设",cooperation=81,risk=45,forgiveness=7)
        def play():
            r = self.client.post("/api/matches",json={"mode":"live","gpt_access":"api",
                                  "record_notes":False,"personas":[card,None]})
            path = "/api/matches/" + str(r.json()["id"])
            for revision in [0,1]:
                self.assertEqual(self.client.post(path+"/step",json={"revision":revision}).status_code,200)
            return path
        first = play()
        before = self.client.get(first+"/export").json()
        play()
        shared = self.client.get(first+"/export").json()
        self.assertEqual(before,shared)
        self.assertEqual(shared["rounds"][0]["actions"],["C","C"])
        self.assertEqual(set(shared["rounds"][0]),{"number","actions","balance","delta","events"})
        self.assertFalse({"requests","persona_log","live","prices","players","id","created","api_cost_cny","pending"} & set(shared))
        for text in [card["bio"], "模拟发言", "fixture-model", *[os.environ[k] for k in credentials.KEYS.values()]]:
            self.assertNotIn(text,str(shared))
        self.assertEqual(self.client.get(first+"/archive",headers={"X-DragonLab-Request":""}).status_code,403)
        archive = self.client.get(first+"/archive").json()
        self.assertEqual(set(archive["live"]["budget"]),{"match"})
        self.assertEqual(len(archive["requests"]),4)
        self.assertEqual(len(calls),8)

    def test_private_text_in_personas_and_model_output(self):
        for text in ("contact@example.invalid", "DSH_API_KEY=" + "fixture"*3, "Bearer " + "fixture"*3):
            card=dict(title="示例",bio=text,cooperation=81,risk=45,forgiveness=7)
            resp=self.client.post("/api/personas",json={"revision":0,"cards":[card,card]})
            self.assertEqual(resp.status_code,422)
            self.assertNotIn(text,resp.text)
            with self.assertRaises(providers.InvalidSubmission):
                providers._text(text,80)

    def test_child_process_environment(self):
        with patch.dict(os.environ, {"DSH_API_KEY":"fixture", "GPT_API_KEY":"fixture", "OPENAI_API_KEY":"fixture"}), patch("subprocess.run") as run:
            launch.open_browser(False)
        self.assertFalse({"DSH_API_KEY","GPT_API_KEY","OPENAI_API_KEY","DEEPSEEK_API_KEY"} & run.call_args.kwargs["env"].keys())

    def test_old_card_is_blocked_before_new_model_request(self):
        r = self.client.post("/api/matches",json={"mode":"live","gpt_access":"api"})
        mid = r.json()["id"]
        with app.transaction() as db:
            g = app.fetch(db,mid)
            card = dict(title="测试",bio="sample@example.invalid",cooperation=81,risk=45,forgiveness=7)
            g["persona_log"] = [dict(round=1,phase="talk",scope="match",cards=[card,None])]
            app.save(db,g)
        with patch.object(providers,"request") as send:
            result = self.client.post(f"/api/matches/{mid}/step",json={"revision":0})
            send.assert_not_called()
        self.assertIn("已暂停",result.json()["live"]["error"])
        self.assertEqual(self.client.get(f"/api/matches/{mid}/archive").status_code,422)
        self.assertNotIn(card["bio"],self.client.get(f"/api/matches/{mid}/export").text)

    def test_json_credentials_and_hidden_characters(self):
        for value in ('{"DSH_API_KEY": "fixture"}', '{"token":"fixture"}',
                      "password='fixture'", 'GPT_API_KEY = fixture', 'sample@\u200bexample.invalid'):
            self.assertTrue(credentials.sensitive(value))
        self.assertFalse(credentials.sensitive("task-" + "a"*32))

    def test_provider_catalog_checks_fields_separately(self):
        listing = [{"slug":"normal","display_name":"默认","visibility":"list"},
                   {"slug":"other","display_name":"sk-" + "s"*25,"visibility":"list"}]
        result = httpx.Response(200,json={"models":listing})
        with patch.object(subscription.httpx,"get",return_value=result):
            self.assertEqual(subscription._catalog("fixture"),[{"slug":"normal","name":"默认"}])
