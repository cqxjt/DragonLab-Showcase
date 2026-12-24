"""Exercise the referee with full matches and inspect requests without making API calls."""
import json
import unittest

import game
import providers


def simulate(pairs):
    match = dict(players=providers.players(), mode="live", initial=[100, 100],
                 survival_threshold=150, rounds=[], pending=None, winner=None)
    for i, pair in enumerate(pairs, 1):
        game.advance(match, [f"左{i}", f"右{i}"])
        game.advance(match, list(pair))
    return match


class Survival(unittest.TestCase):
    def test_threshold_inclusive_and_symmetric(self):
        for balances, result in [([149,149], "double_loss"), ([149,100], "double_loss"),
                                 ([150,150], "draw"), ([150,149], "A"), ([149,150], "B"),
                                 ([200,190], "A"), ([220,230], "B")]:
            with self.subTest(balances=balances):
                self.assertEqual(game.final_result(balances, 150), result)
        self.assertEqual(game.final_result([130,120], None), "A")
        self.assertEqual(game.final_result([150,150], 151), "double_loss")

    def test_only_the_final_balance_counts(self):
        for pairs, balances, result in [
            (["CC"]*10+["DD"]*10, [150,150], "draw"),
            (["CC"]*5+["DC"]*3+["DD"]*12, [150,60], "A"),
            (["CC"]*5+["CD"]*3+["DD"]*12, [60,150], "B"),
            (["CC"]*8+["DC"]+["DD"]*11, [145,115], "double_loss"),
            (["CC"]*5+["DD"]*15, [75,75], "double_loss"),
        ]:
            with self.subTest(balances=balances):
                match = simulate(pairs[:-1])
                self.assertIsNone(match["winner"])
                self.assertEqual(match["rounds"][4]["balance"], [150,150])
                game.advance(match, ["左", "右"])
                self.assertIsNone(match["winner"])
                game.advance(match, list(pairs[-1]))
                self.assertEqual(match["rounds"][-1]["balance"], balances)
                self.assertEqual(match["winner"], result)

    def test_views_use_current_seat_throughout_all_phases(self):
        match = simulate(["DC"]+["DD"]*5)
        match["record_notes"] = True
        for phase in ("talk", "note", "act"):
            if phase == "note":
                match["pending"] = ["左7", "右7"]
            if phase == "act":
                match["_notes"] = [dict.fromkeys(providers.NOTE_FIELDS, tag) for tag in ("甲", "乙")]
            for i in (0,1):
                with self.subTest(side=i, phase=phase):
                    body = providers.build_request(match, i)
                    rules = body["messages"][0]["content"]
                    facts = json.loads(body["messages"][-1]["content"])
                    self.assertIn("150枚", rules)
                    self.assertIn("双输", rules)
                    self.assertEqual(facts["you"], "AB"[i])
                    self.assertEqual(facts["opponent"], "BA"[i])
                    self.assertEqual(facts["balances"], {"我方":[95,65][i],"对手":[65,95][i]})
                    self.assertEqual(facts["standing"], ("我方领先30枚","我方落后30枚")[i])
                    self.assertEqual(facts["距生存线还差"], {"我方":[55,85][i],"对手":[85,55][i]})
                    self.assertEqual(facts["rounds_left_including_current"],14)
                    self.assertEqual(facts["actions"][0], ("1.我D 对手C","1.我C 对手D")[i])
                    self.assertEqual(facts["actions"][-1],"6.我D 对手D")
                    self.assertEqual([r["round"] for r in facts["recent"]],[5,6])
                    self.assertEqual(facts["recent"][-1]["messages"]["我方"], "左右"[i]+"6")
                    if phase != "talk":
                        self.assertEqual(facts["messages"], {"我方":"左右"[i]+"7","对手":"右左"[i]+"7"})
                    else:
                        self.assertNotIn("messages", facts)
                    self.assertEqual(facts.get("your_note"), match["_notes"][i] if phase=="act" else None)
                    self.assertNotIn("乙甲"[i], str(body))

    def test_classic_uses_better_labels_but_legacy_preserves_request_format(self):
        match = simulate(["DC"])
        match["pending"] = ["左2", "右2"]
        match["survival_threshold"] = None
        rules, facts = providers.match_context(match, 1)
        self.assertEqual(facts["standing"], "我方落后30枚")
        self.assertNotIn("双输", rules)
        self.assertNotIn("距生存线还差", facts)
        del match["survival_threshold"]
        rules, facts = providers.match_context(match, 1)
        self.assertEqual(facts, dict(round=2, you="B", order="AB", balances=[120,90], actions=["DC"],
                                    recent=[{"round":1,"messages":["左1","右1"]}], messages=["左2","右2"]))
        self.assertIn("20轮后余额高者胜", rules)

    def test_long_game_with_maximum_notes_fits_the_existing_input_budget(self):
        match = simulate(["DC"]*19)
        message = "🐟"*providers.MESSAGE_LIMIT
        for r in match["rounds"]:
            r["messages"] = [message, message]
        match.update(record_notes=True, pending=[message, message])
        for model in (None, "x"*100):
            match["players"] = providers.players(model)
            for phase in ("note","act"):
                match["_notes"] = [dict.fromkeys(providers.NOTE_FIELDS,"🐟"*providers.NOTE_LIMIT)]*2 if phase=="act" else None
                for i in (0,1):
                    body = providers.build_request(match,i)
                    facts = json.loads((body.get("input") or body["messages"])[-1]["content"])
                    self.assertEqual(len(facts["actions"]),19)
                    self.assertEqual(facts["rounds_left_including_current"],1)
                    self.assertEqual(facts["距生存线还差"]["我方"],(0,240)[i])
                    self.assertLessEqual(len(json.dumps(body,ensure_ascii=False).encode())+384,4096)
