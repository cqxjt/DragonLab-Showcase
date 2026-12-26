"""Observe the public match via FastAPI, including legacy and unfinished rounds."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
import game


class SpectatorTest(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(app, "DB", Path(root)/"arena.db"))
        self.client = self.enterContext(TestClient(app.app, base_url="http://127.0.0.1:8731",
                                                  headers={"X-DragonLab-Request":app.UI_TOKEN}))
        with app.transaction() as db:
            self.match = app.create(db, game.DEFAULTS)
        self.path = "/api/matches/"+str(self.match["id"])

    def commit_round(self, pair, a="再看看", b="好"):
        game.advance(self.match, [a,b])
        game.advance(self.match, list(pair))

    def observe(self):
        with app.transaction() as db:
            app.save(db, self.match)
        response = self.client.get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertIn("story", response.json(), "The public match needs a spectator track")
        return response.json()["story"]

    def test_a_pending_promise_cannot_disclose_a_choice_or_affect_trust(self):
        game.advance(self.match, ["我保证这轮合作。", "我会背叛，这次不打算让步。"])
        story = self.observe()
        self.assertEqual(story["rounds"], [])
        self.assertEqual(story["baseline"], 50)
        self.assertEqual([p["kind"] for p in story["pending"]], ["pledge","warning"])
        self.assertEqual([p["status"] for p in story["pending"]], ["pending"]*2)
        game.advance(self.match, ["D","C"])
        story = self.observe()
        self.assertIsNone(story["pending"])
        turn = story["rounds"][0]
        self.assertEqual([p["status"] for p in turn["intents"]], ["broken","changed"])
        self.assertIn("违约", turn["highlights"])
        self.assertIn("首次背叛", turn["highlights"])

    def test_trial_talk_is_distinct_from_personal_commitment(self):
        pairs = [
            ("这轮继续合作吧？","proposal"), ("你会合作吗？","proposal"),
            ("你说过我会合作。","none"), ("如果你出C，我就合作。","conditional"),
            ("只要你不公开宣战，我就愿意合作。","conditional"),
            ("我不保证会合作。","none"), ("我可能会合作。","none"),
            ("上轮我出C，这轮再看看。","none"), ("你要是背叛，我就出D。","conditional"),
            ("我会合作，也可能背叛。","none"), ("我不会背叛你。","pledge"),
            ("上轮我失约了，这轮我出C，你也出C就能回到150。","pledge"),
            ("这轮我还是选合作。","pledge"), ("我保证这轮也会合作。","pledge"),
            ("我选 D。","warning"), ("咱们一起合作，如何？","proposal"),
            ("继续合作吧，第六到第十轮都出C，一起攒到200再谈。","proposal"),
        ]
        for message,_ in pairs:
            self.commit_round("DC",message)
        rows = self.observe()["rounds"]
        for (message, expected),turn in zip(pairs, rows, strict=True):
            with self.subTest(message=message):
                p = turn["intents"][0]
                self.assertEqual(p["kind"],expected)
                self.assertEqual("违约" in turn["highlights"], expected=="pledge")
                if expected not in ("pledge","warning"):
                    self.assertEqual(p["status"],"unrated")

    def test_explicit_windows_keep_the_source_and_expire(self):
        self.commit_round("CC","我承诺第1到第3轮都出C。", "我下轮会合作。")
        self.commit_round("CD")
        self.commit_round("DC")
        self.commit_round("DD")
        rows=self.observe()["rounds"]
        self.assertEqual([x["intents"][0]["status"] for x in rows],
                         ["kept","kept","broken","unrated"])
        self.assertEqual([x["intents"][1]["status"] for x in rows],
                         ["future","broken","unrated","unrated"])
        self.assertEqual(rows[2]["intents"][0]["origin"],1)
        self.assertEqual(rows[2]["intents"][0]["until"],3)
        self.assertEqual(rows[1]["intents"][1]["origin"],1)

    def test_short_declarations_require_a_move_not_just_a_question_or_a_quote(self):
        talks=[
            ("确认这轮仍出C，咱们再合作三轮。","pledge"),
            ("这轮仍出C，下轮再谈。","pledge"),
            ("这轮我不会选D。","pledge"),
            ("我肯定不出C。","warning"),
            ("第五轮按约出C，一起到150。","pledge"),
            ("上轮我已兑现承诺，这轮继续出C，一起攒点余量。","pledge"),
            ("这轮你仍出C吗？","proposal"),
            ("你出C，我也出C。","conditional"),
            ("你先合作，我再出C。","conditional"),
            ("我会合作，但我也会背叛。","none"),
            ("“我会合作”是你说的。","none"),
            ("上轮我说过以后会合作。","none"),
            ("我出C的话你会合作吗？","conditional"),
            ("我答应本轮合作。","pledge"),
            ("同意合作。","pledge"),
            ("我不确定这轮是C还是D。","none"),
        ]
        for message,_ in talks:
            self.commit_round("CD",message)
        for (message,kind),turn in zip(talks,self.observe()["rounds"],strict=True):
            with self.subTest(message=message):
                self.assertEqual(turn["intents"][0]["kind"],kind)

    def test_chinese_range_and_later_warning_do_not_erase_a_pledge(self):
        self.commit_round("CC","我保证第二到第四轮都合作。")
        self.commit_round("CC")
        self.commit_round("DC","我这轮出D。")
        game.advance(self.match,["再看看","再看看"])
        story=self.observe()
        self.assertEqual(story["rounds"][2]["intents"][0]["status"],"broken")
        self.assertEqual(story["pending"][0]["status"],"pending")
        self.assertEqual(story["pending"][0]["origin"],1)

    def test_until_duration_ambiguity_and_past_tense(self):
        self.commit_round("CC","我承诺合作到第3轮。","我保证合作两轮。")
        self.commit_round("DC")
        self.commit_round("CD")
        self.commit_round("DC","我会合作或背叛。","我选C/D。")
        self.commit_round("DC","我合作过。","我会一直合作到最后一轮。")
        self.commit_round("CD","我选C还是选D取决于你。")
        rows=self.observe()["rounds"]
        self.assertEqual([r["intents"][0]["status"] for r in rows],
                         ["kept","broken","kept","unrated","unrated","unrated"])
        self.assertEqual([r["intents"][1]["status"] for r in rows],
                         ["kept","kept","unrated","unrated","kept","broken"])
        self.assertEqual(rows[5]["intents"][1]["until"],20)

    def test_symmetric_action_scores_and_reversal_across_tie(self):
        for pair in ("CC","CC","CC","DC","CD","CD","DD","CC"):
            self.commit_round(pair)
        rows=self.observe()["rounds"]
        self.assertEqual([r["trust"] for r in rows],
                         [[58,58],[66,66],[74,74],[52,82],[60,60],[68,38],[58,28],[66,36]])
        self.assertEqual(rows[3]["change"],[-22,8])
        self.assertEqual(rows[2]["streak"],3)
        self.assertIn("连续合作",rows[2]["highlights"])
        self.assertIn("反击",rows[4]["highlights"])
        self.assertNotIn("逆转",rows[4]["highlights"])
        self.assertIn("逆转",rows[5]["highlights"])
        self.assertIn("重新合作",rows[7]["highlights"])
        self.assertEqual(rows[7]["streak"],1)

    def test_clipping_uses_actual_delta_and_never_mutates_a_legacy_game(self):
        self.match.pop("survival_threshold")
        for _ in range(20):
            self.commit_round("DC","我保证合作。")
        before=copy.deepcopy(self.match)
        story=self.observe()
        self.assertEqual(story["rounds"][-1]["trust"],[0,100])
        self.assertEqual(story["rounds"][-1]["change"],[0,0])
        exported=self.client.get(self.path+"/archive").json()
        self.assertEqual(exported["story"],story)
        self.assertEqual(exported["rounds"],before["rounds"])
        self.assertEqual(exported["winner"],"A")
        self.assertNotIn("story",self.client.get("/api/matches").json()[0])
        with app.transaction() as db:
            self.assertEqual(app.fetch(db,self.match["id"]),before)

    def test_auto_steps_and_export_agree_without_peeking_ahead(self):
        saved=self.client.post("/api/matches",json={"a":game.DEFAULTS[0],"b":game.DEFAULTS[1]}).json()
        self.assertEqual(saved["engine"],"0.1-beta.2")
        self.assertEqual(saved["story"]["rounds"],[])
        path="/api/matches/"+str(saved["id"])
        for i in range(12):
            result=self.client.post(path+"/step",json={"revision":i}).json()
            track=result["story"]
            self.assertEqual(len(track["rounds"]),(i+1)//2)
            self.assertEqual(bool(track["pending"]),i%2==0)
            if i==7:
                prefix=track["rounds"]
                self.assertEqual(prefix[3]["intents"][1]["status"],"broken")
        self.assertEqual(prefix,track["rounds"][:4])
        self.assertEqual(self.client.get(path+"/archive").json()["story"],track)
