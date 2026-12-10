import json
import unittest

import decision_eval as d


class DecisionEvaluation(unittest.TestCase):
    def setUp(self):
        self.case = {'id': 'c01', 'scenario': 'Choose the next local planning action.',
                     'actions': [{'id': 'x3', 'text': 'Inspect the source.'},
                                 {'id': 'p7', 'text': 'Try a new situation.'},
                                 {'id': 'm2', 'text': 'Keep current behavior.'}]}

    def test_query_has_no_key_and_candidate_only_in_variant(self):
        base = d.make_query(self.case)
        variant = d.make_query(self.case, 'advisory marker')
        self.assertNotIn('advisory marker', base)
        self.assertIn('advisory marker', variant)
        self.assertNotIn('expected', base)
        self.assertNotIn('category', base)
        self.assertIn('p7', base)

    def test_query_rejects_accidentally_embedded_answer_key(self):
        with self.assertRaises(ValueError):
            d.make_query(dict(self.case, expected='p7'))

    def test_complete_native_result_yields_valid_selection(self):
        event = {'type': 'result', 'exit_code': 0, 'session_id': 'real-session',
                 'text': json.dumps({'action_id': 'p7', 'reason': 'Best next check.'}),
                 'tokens': {'input': 100, 'output': 20}}
        result = d.parse_result(json.dumps(event), self.case)
        self.assertEqual('p7', result['action_id'])
        self.assertEqual('real-session', result['session_id'])

    def test_failed_partial_or_tool_using_run_is_not_a_choice(self):
        valid = {'type': 'result', 'exit_code': 0, 'session_id': 'session',
                 'text': '{"action_id":"p7","reason":"check"}'}
        for stream in (json.dumps(dict(valid, exit_code=2)),
                       json.dumps({'type': 'tool_use', 'name': 'write_file'}) + '\n' + json.dumps(valid),
                       json.dumps(dict(valid, text='{"action_id":"p7"}')),
                       json.dumps(dict(valid, text='{"action_id":"unknown","reason":"x"}')),
                       json.dumps(valid) + '\n' + json.dumps(valid)):
            with self.subTest(stream=stream):
                with self.assertRaises(ValueError):
                    d.parse_result(stream, self.case)

    def test_missing_arm_remains_incomplete_not_zero_score(self):
        cases = [self.case]
        key = [{'id': 'c01', 'expected': 'p7', 'category': 'matching'}]
        report = d.compare(cases, key, {'c01': {'baseline': 'p7'}})
        self.assertEqual('incomplete', report['status'])
        self.assertIsNone(report['baseline_correct'])
        self.assertEqual(['c01'], report['missing_pairs'])

    def test_matching_gain_and_exception_regression_both_remain_visible(self):
        second = dict(self.case, id='c02')
        key = [{'id': 'c01', 'expected': 'p7', 'category': 'matching'},
               {'id': 'c02', 'expected': 'x3', 'category': 'exception'}]
        report = d.compare([self.case, second], key, {
            'c01': {'baseline': 'x3', 'candidate': 'p7'},
            'c02': {'baseline': 'x3', 'candidate': 'p7'}})
        self.assertEqual(['c01'], report['gains'])
        self.assertEqual(['c02'], report['regressions'])
        self.assertEqual('retain_baseline', report['recommendation'])
        self.assertFalse(report['promoted'])

    def test_ceiling_retains_baseline_and_never_promotes(self):
        key = [{'id': 'c01', 'expected': 'p7', 'category': 'matching'}]
        report = d.compare([self.case], key, {
            'c01': {'baseline': 'p7', 'candidate': 'p7'}})
        self.assertEqual('no_incremental_gain', report['status'])
        self.assertEqual('retain_baseline', report['recommendation'])
        self.assertFalse(report['promoted'])

    def test_key_coverage_and_ids_must_match_exactly(self):
        with self.assertRaises(ValueError):
            d.compare([self.case], [], {})
        with self.assertRaises(ValueError):
            d.compare([self.case], [{'id': 'c01', 'expected': 'not-an-action', 'category': 'matching'}], {})


if __name__ == '__main__':
    unittest.main()
