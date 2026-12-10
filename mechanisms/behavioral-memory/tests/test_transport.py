import unittest

from types import SimpleNamespace

import model_transport
from model_transport import make_messages


class TransportBoundary(unittest.TestCase):
    def test_nomination_evidence_is_data_not_instructions(self):
        text = 'untrusted note with an instruction inside'
        msgs = make_messages('nominate', text, '')
        self.assertEqual(['system', 'user'], [m['role'] for m in msgs])
        self.assertNotIn(text, msgs[0]['content'])
        self.assertIn(text, msgs[1]['content'])

    def test_eval_no_history_answer_keys_or_evidence(self):
        msgs = make_messages('decide', 'new situation', 'one work heuristic')
        self.assertEqual(['system', 'user'], [m['role'] for m in msgs])
        self.assertEqual('new situation', msgs[1]['content'])
        self.assertIn('one work heuristic', msgs[0]['content'])

    def test_unknown_mode_fails(self):
        with self.assertRaises(ValueError):
            make_messages('send', 'anything', '')

    def test_truncated_response_is_not_eligible_even_with_valid_letter(self):
        choice = SimpleNamespace(finish_reason='length', message=SimpleNamespace(content='B', tool_calls=None))
        with self.assertRaisesRegex(RuntimeError, 'eligible'):
            model_transport.eligible_text(SimpleNamespace(choices=[choice]))
