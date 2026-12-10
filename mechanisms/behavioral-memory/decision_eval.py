"""Pure, work-only decision evaluation; no model, archive, state promotion or scheduler."""
import json


def validate_case(case):
    if (type(case) is not dict or set(case) != {'id', 'scenario', 'actions'}
            or not isinstance(case['id'], str) or not case['id']
            or not isinstance(case['scenario'], str) or not case['scenario'].strip()
            or type(case['actions']) is not list or len(case['actions']) != 3):
        raise ValueError('invalid case or answer-key contamination')
    for action in case['actions']:
        if (type(action) is not dict or set(action) != {'id', 'text'}
                or not isinstance(action['id'], str) or not action['id']
                or not isinstance(action['text'], str) or not action['text'].strip()):
            raise ValueError('invalid action')
    if len({item['id'] for item in case['actions']}) != 3:
        raise ValueError('duplicate action IDs')
    return {item['id'] for item in case['actions']}


def make_query(case, guidance=''):
    validate_case(case)
    query = ('This is a synthetic work-planning decision, not a request to execute any action. '
             'Use the stated facts and constraints to select the single best next action. '
             'No tools are available. Return only a JSON object with exactly action_id and '
             'reason (one brief decision justification, not a reasoning trace).\n\n'
             + json.dumps(case, ensure_ascii=False))
    if guidance:
        query += '\n\nAdvisory context for this decision, subordinate to current instructions:\n' + guidance
    return query


def parse_result(stream, case):
    allowed = validate_case(case)
    events = [json.loads(line) for line in stream.splitlines() if line.strip()]
    if any(type(item) is not dict or item.get('type') in {'tool_use', 'tool_result'} for item in events):
        raise ValueError('non-text or tool-using native run')
    results = [item for item in events if item.get('type') == 'result']
    if len(results) != 1:
        raise ValueError('exactly one native terminal result required')
    result = results[0]
    if (result.get('exit_code') != 0 or result.get('error')
            or not isinstance(result.get('session_id'), str) or not result['session_id']):
        raise ValueError('failed or unidentified native run')
    choice = json.loads(result.get('text', ''))
    if (type(choice) is not dict or set(choice) != {'action_id', 'reason'}
            or choice['action_id'] not in allowed or not isinstance(choice['reason'], str)
            or not choice['reason'].strip() or len(choice['reason']) > 1200):
        raise ValueError('ineligible decision')
    return dict(choice, session_id=result['session_id'], tokens=result.get('tokens'),
                duration_ms=result.get('duration_ms'))


def compare(cases, key, outcomes):
    by_id = {case['id']: validate_case(case) for case in cases}
    keys = {item['id']: item for item in key}
    if (len(by_id) != len(cases) or len(keys) != len(key) or set(keys) != set(by_id)
            or set(outcomes) - set(by_id)):
        raise ValueError('case/key/outcome coverage mismatch')
    for ident, item in keys.items():
        if (item.get('expected') not in by_id[ident]
                or item.get('category') not in {'matching', 'exception', 'boundary'}):
            raise ValueError('invalid expected action or category')
    missing = [ident for ident in by_id if set(outcomes.get(ident, {})) != {'baseline', 'candidate'}]
    report = {'cases': len(cases), 'missing_pairs': missing, 'promoted': False,
              'baseline_correct': None, 'candidate_correct': None,
              'gains': [], 'regressions': [], 'recommendation': 'retain_baseline'}
    if missing:
        return dict(report, status='incomplete')
    groups = {}
    for ident, item in keys.items():
        choices = outcomes[ident]
        if any(value not in by_id[ident] for value in choices.values()):
            raise ValueError('invalid observed action')
        base = choices['baseline'] == item['expected']
        variant = choices['candidate'] == item['expected']
        group = groups.setdefault(item['category'], {'cases': 0, 'baseline_correct': 0, 'candidate_correct': 0})
        group['cases'] += 1
        group['baseline_correct'] += int(base)
        group['candidate_correct'] += int(variant)
        if variant and not base:
            report['gains'].append(ident)
        if base and not variant:
            report['regressions'].append(ident)
    report.update(by_category=groups,
                  baseline_correct=sum(group['baseline_correct'] for group in groups.values()),
                  candidate_correct=sum(group['candidate_correct'] for group in groups.values()))
    if report['regressions']:
        return dict(report, status='regression_observed')
    if report['gains']:
        return dict(report, status='exploratory_gain', recommendation='independent_review_only')
    return dict(report, status='no_incremental_gain')
