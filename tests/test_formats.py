"""No real credentials or network. Diagnose failures without exposing submissions."""
import json
import unittest

import providers


def decode(text, phase="act", finish="stop", refuse=False):
    return providers.decode_reply({
        "model":"unit", "usage":{"prompt_tokens":78,"completion_tokens":12},
        "choices":[{"finish_reason":finish,"message":{"content":text,"refusal":refuse}}]
    },phase)


class Formats(unittest.TestCase):
    def test_only_unambiguous_wrapping_and_ascii_action_casing_are_recoverable(self):
        for text,expected in [('{"action":" d "}',"D"),('~~~json\n{"action":"D"}\n~~~',"D"),
                              ('```JSON\r\n{"action":"c"}\r\n```',"C")]:
            with self.subTest(text=text):
                reply=decode(text)
                self.assertEqual(reply.value,expected)
                self.assertEqual(reply.usage,(78,0,12))
        self.assertEqual(decode('```json\n{"message":"这轮我选合作。"}\n```',"talk").value,"这轮我选合作。")
        for text in ['我选 C','D', '{"action":"CD"}','{"action":"合作"}','{"action":"C","action":"D"}',
                     '解释\n```json\n{"action":"C"}\n```','{"action":"D"} {"action":"C"}',
                     '```json\n{"action":"D"}\n~~~','{"action":"Ｃ"}','{"action":"c","extra":"d"}']:
            self.assertIsNone(decode(text).value,text)

    def test_reasons_distinguish_clipping_schema_length_and_refusal_without_raw_content(self):
        for phase,text,finish,refuse,label in [
            ("act",'{"action":"DREAD"}',"stop",False,"C 或 D"),
            ("act",'{"action":"D","action":"C"}',"stop",False,"重复"),
            ("act",'{"action":"D","private":"DREAD"}',"stop",False,"字段"),
            ("act",'{"action":"DREAD',"length",False,"截断"),
            ("act",'DREAD',"stop",True,"拒绝"),
            ("talk",'DREAD',"stop",False,"JSON"),
            ("talk",json.dumps({"message":"DREAD"*10}),"stop",False,"40"),
            ("talk",json.dumps({"message":"sk-"+"DREAD"*4}),"stop",False,"敏感"),
            ("note",json.dumps(dict(observation="DREAD"*10,risk="ok",priority="ok")),"stop",False,"48"),
            ("talk",'{"message":"    "}',"stop",False,"为空"),
        ]:
            with self.subTest(phase=phase,label=label):
                reply=decode(text,phase,finish,refuse)
                self.assertIsNone(reply.value)
                self.assertIn(label,reply.error or "")
                self.assertNotIn("DREAD",str(reply))
                self.assertEqual(reply.usage,(78,0,12))

    def test_refused_or_ambiguous_model_messages_never_pass_as_choices(self):
        entry=dict(finish_reason="stop",message=dict(content='{"action":"C"}'))
        result=providers.decode_reply(dict(model="unit",usage=dict(prompt_tokens=12,completion_tokens=4),
                                           choices=[entry,entry]),"act")
        self.assertIsNone(result.value)
        self.assertIn("唯一",result.error or "")
        answer=providers._completed(dict(status="completed",model="test",usage=dict(input_tokens=123,output_tokens=4),
            output=[dict(type="message",role="assistant",content=[dict(type="refusal",refusal="DREAD")])]),
            "act","unit-token")
        self.assertIn("拒绝",answer.error or "")
        self.assertNotIn("DREAD",str(answer))
