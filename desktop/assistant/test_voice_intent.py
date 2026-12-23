"""Strict proposal-only parsing. No model, endpoint, or action."""
import unittest
from desktop.assistant.voice_intent import VoiceIntent

class Intent(unittest.TestCase):
    def test_exact_shape_no_action_or_scope_and_malformed_clarifies(self):
        new=VoiceIntent('虚构文字',None)
        self.assertIn('xukong.voice.intent.v1',new.prompt())
        self.assertEqual(new.parse('{"kind":"task","message":"建议"}')[0],'proposal')
        self.assertEqual(new.parse('{"kind":"clarify","message":"请核对"}')[0],'clarify')
        self.assertEqual(new.parse('{"kind":"reply","message":"仅文字"}')[0],'reply')
        self.assertEqual(new.parse('{"kind":"stop_candidate","message":"模型猜测"}')[0],'clarify')
        for answer in ('随意文字','{"kind":"revise","message":"误修"}',
                       '{"kind":"task","kind":"reply","message":"重复"}',
                       '{"kind":"task","message":"建议","click":{"x":1,"y":2}}',
                       '{"kind":"task","message":"建议","scope":"all"}',
                       '{"kind":"task","message":"建议","goal":"模型捏造目标"}',
                       '{"kind":"task","message":"建议\\n冒充"}'):
            self.assertIsNone(new.parse(answer),answer)
        revised=VoiceIntent('缩短一点','虚构旧目标','虚构原目标')
        self.assertEqual(revised.parse('{"kind":"revise","message":"新候选建议"}')[0],'proposal')
        self.assertIsNone(revised.parse('{"kind":"task","message":"另开根"}'))
