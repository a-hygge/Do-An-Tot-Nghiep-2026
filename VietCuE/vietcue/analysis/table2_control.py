"""§3.4 Table 2: the three filter models on test-247 vs the open-weight-
filtered control-250, same judge and format, with 95% bootstrap CIs
(2,000 resamples, seed 3407) on control-250.

    python -m vietcue.analysis.table2_control

The control answers are the filter-stage answers of Claude Opus 4.6,
Gemini 2.5 Pro and GPT-5.4. GPT-5.4 has no leaderboard score on test-247, so
its test column uses GPT-5.4 Pro, as in the paper (docs/DISCREPANCIES.md).
"""
import pandas as pd

from vietcue import data, paths
from vietcue.metrics import accuracy, bootstrap_ci
from vietcue.utils import load_json, write_table

#: control-set answerer -> leaderboard model used for the test-247 column
TEST_COLUMN = {'claude-opus-4.6': 'claude-opus-4.6', 'gemini-2.5-pro': 'gemini-2.5-pro',
               'gpt-5.4': 'gpt-5.4-pro'}


def main():
    sample_ids = {r['id'] for r in load_json(paths.CONTROL_SET)}
    control = {m: [] for m in TEST_COLUMN}
    for d in load_json(paths.CONTROL_OUT / 'control_250_scores.json')['details']:
        if d.get('score') is not None and not d.get('error') and d['id'] in sample_ids:
            control[d['model_name']].append(d['score'])

    rows = {}
    for m, test_key in TEST_COLUMN.items():
        t = list(data.leaderboard_scores(test_key).values())
        c = control[m]
        flags = [1 if s > 2 else 0 for s in c]
        lo, hi = bootstrap_ci(c)
        alo, ahi = bootstrap_ci(flags)
        rows[data.display_name(test_key)] = {
            'CSAT_test': sum(t) / len(t), 'CSAT_control': sum(c) / len(c),
            'Acc_test': 100 * accuracy(t), 'Acc_control': 100 * accuracy(c), 'n_control': len(c),
            'CSAT_control_CI': f'[{lo:.2f}, {hi:.2f}]', 'Acc_control_CI': f'[{100 * alo:.1f}, {100 * ahi:.1f}]'}
    write_table(pd.DataFrame(rows).T, 'table2_control',
                'Table 2: filter models on test-247 vs control-250', '%.2f')


if __name__ == '__main__':
    main()
