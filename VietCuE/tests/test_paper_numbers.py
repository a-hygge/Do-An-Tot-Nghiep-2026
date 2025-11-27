"""Regression tests: paper numbers recomputed from the released outputs.

    python -m pytest tests -q        (about 30 s, no API calls)

Values are those printed in ARR submission 7093. Known differences between
the paper and the data are documented in docs/DISCREPANCIES.md and tested
here at their *data* value, marked with the discrepancy number.
"""
import statistics
from itertools import combinations

import pytest
from scipy.stats import mannwhitneyu, spearmanr, wilcoxon

from vietcue import data, paths
from vietcue.metrics import Lexicon, accuracy, agreement, bootstrap_ci, clc, holm
from vietcue.prompts import parse_score
from vietcue.utils import load_json


@pytest.fixture(scope='module')
def lex():
    return Lexicon()


def mean(d):
    return sum(d.values()) / len(d)


def test_dataset_sizes():
    assert len(data.test_items()) == 247
    assert len(data.train_items()) == 5081
    assert len(load_json(paths.CONTROL_SET)) == 250


def test_table4_leaderboard():
    expected = {'gpt-5': (2.58, 54.3), 'gemini-3.1-pro': (2.53, 50.6), 'gpt-5.4-pro': (2.49, 47.8),
                'claude-opus-4.6': (2.31, 40.1), 'deepseek-r1': (2.32, 37.7), 'llama-3.1-8b': (1.51, 10.5)}
    for m, (csat, acc) in expected.items():
        s = data.leaderboard_scores(m)
        assert len(s) == 247
        assert round(mean(s), 2) == csat
        assert round(100 * accuracy(s.values()), 1) == acc


def test_table3_aspect_prompt_vs_human_ab():
    import pandas as pd
    from vietcue.analysis.table3_judge_agreement import human_reference
    human = human_reference('AB')
    judged = {r['sample_id']: r['score'] for r in load_json(
        paths.JUDGE_VALIDATION / 'judge_scores' / 'aspect_based.json')['details']}
    ids = sorted(set(human) & set(judged))
    a = agreement([human[i] for i in ids], [judged[i] for i in ids])
    assert (round(a['kappa_q'], 3), round(a['alpha'], 3), round(a['EM'], 1)) == (0.742, 0.734, 61.1)
    assert pd.notna(a['L1']) and round(a['L1'], 3) == 0.494


def _model_clc(lex, m):
    items = data.test_items()
    vals = [v for q, ans in data.responses(m).items()
            if (v := clc(lex.terms_in(items[q]['gold_answer']), lex.terms_in(ans))) is not None]
    return len(vals), round(100 * statistics.mean(vals), 1)


def test_table5_clc(lex):
    """Revised lexicon v2 (default since the CLC revision)."""
    assert len(lex.terms) == 175
    assert _model_clc(lex, 'gpt-5') == (82, 45.7)
    assert _model_clc(lex, 'claude-sonnet-4.6') == (82, 69.9)
    assert _model_clc(lex, 'gemini-3.1-pro') == (82, 74.8)


def test_table5_clc_v1():
    """Original 166-term lexicon (numbers of the first paper version)."""
    lex1 = Lexicon(paths.LEXICON_V1)
    assert len(lex1.terms) == 166
    assert _model_clc(lex1, 'gpt-5') == (104, 44.7)
    assert _model_clc(lex1, 'claude-sonnet-4.6') == (104, 82.7)


def test_clc_validation_rho(lex):
    from vietcue.analysis.clc_validation import pairs_frame
    df = pairs_frame(lex)
    assert len(df) == 2484
    assert round(spearmanr(df.score, df.clc)[0], 3) == 0.172
    df1 = pairs_frame(Lexicon(paths.LEXICON_V1))
    assert len(df1) == 5973
    assert round(spearmanr(df1.score, df1.clc)[0], 3) == 0.116


def test_table2_control():
    sample = {r['id'] for r in load_json(paths.CONTROL_SET)}
    sc = [d['score'] for d in load_json(paths.CONTROL_OUT / 'control_250_scores.json')['details']
          if d['model_name'] == 'claude-opus-4.6' and d.get('score') is not None and d['id'] in sample]
    assert round(sum(sc) / len(sc), 2) == 3.62
    assert tuple(round(x, 2) for x in bootstrap_ci(sc)) == (3.47, 3.78)


def test_table6_cue_rewrite_and_holm():
    def load(v, m):
        return data.scores(paths.CUE_REWRITE_OUT / 'judge_scores' / v / f'{m}.json')
    models = ['claude-opus-4.6', 'claude-sonnet-4.6', 'gemini-3.1-pro', 'deepseek-r1', 'gpt-5',
              'gpt-5.4-pro', 'qwen3.5-397b', 'qwen3-next-80b', 'llama-3.3-70b']
    p = {}
    for m in models:
        v1 = load('v1_original', m)
        for k, v in (('2', 'v2_vn_explicit'), ('3', 'v3_tq_explicit')):
            other = load(v, m)
            common = sorted(set(v1) & set(other))
            p[(m, k)] = wilcoxon([other[q] for q in common], [v1[q] for q in common]).pvalue
            if (m, k) == ('gpt-5.4-pro', '2'):
                assert round(statistics.mean(other[q] - v1[q] for q in common), 3) == 0.178
    rej = holm(p)
    assert [m for m in models if rej[(m, '2')]] == ['gpt-5.4-pro']
    assert sum(rej[(m, '3')] for m in models) == 5


def test_co_ag_pooled_delta():
    from vietcue.analysis.co_ag import tag
    tags = {q: tag(it['question'])[0] for q, it in data.test_items().items()}
    co, ag = [], []
    for m in data.leaderboard_models():
        for q, s in data.leaderboard_scores(m).items():
            (co if tags[q] == 'Co' else ag).append(s)
    assert round(statistics.mean(co) - statistics.mean(ag), 3) == 0.121
    assert mannwhitneyu(co, ag).pvalue < 1e-8          # paper: < 1e-9 (DISCREPANCIES #15)


def test_co_ag_question_level():
    from vietcue.analysis.co_ag import tag
    tags = {q: tag(it['question'])[0] for q, it in data.test_items().items()}
    per_q = {q: [] for q in tags}
    for m in data.leaderboard_models():
        for q, s in data.leaderboard_scores(m).items():
            per_q[q].append(s)
    co = [statistics.mean(v) for q, v in per_q.items() if tags[q] == 'Co']
    ag = [statistics.mean(v) for q, v in per_q.items() if tags[q] == 'Ag']
    assert (len(co), len(ag)) == (106, 141)
    assert round(mannwhitneyu(co, ag, alternative='two-sided').pvalue, 3) == 0.094


def test_judge_stability_sample():
    sample = load_json(paths.JUDGE_STABILITY / 'sample_494.json')
    assert len(sample) == 494 and len({r['id'] for r in sample}) == 26
    run0 = {(r['id'], r['model_name']): r['run0_score'] for r in sample}
    runs = [run0] + [{(d['id'], d['model_name']): d['score'] for d in load_json(
        paths.JUDGE_STABILITY / f'run_{i}.json')['details'] if d.get('score') is not None} for i in (1, 2, 3)]
    models = sorted({m for _, m in run0})
    means = [[statistics.mean(s for (q, mm), s in r.items() if mm == m) for m in models] for r in runs]
    stds = [statistics.pstdev(col) for col in zip(*means)]
    assert round(statistics.mean(stds), 3) == 0.071
    rhos = [spearmanr(a, b)[0] for a, b in combinations(means, 2)]
    assert round(statistics.mean(rhos), 3) == 0.863


def test_difficulty_regression_r2():
    from vietcue.analysis.difficulty import SURFACE, question_table, r2
    q = question_table()
    assert round(r2(q, SURFACE), 3) == 0.140
    assert round(r2(q, SURFACE + ['ppl', 'entropy']), 3) == 0.168


def test_ppl_partial_correlation():
    from vietcue.analysis.difficulty import ppl_partial, question_table
    res = ppl_partial(question_table())
    assert round(res['length'][0], 3) == 0.047
    assert round(res['length+topic'][0], 3) == 0.122


def test_model_agreement():
    scores = {m: data.leaderboard_scores(m) for m in data.leaderboard_models()}
    qids = sorted(data.test_items())
    rhos = [spearmanr([scores[a][q] for q in qids], [scores[b][q] for q in qids])[0]
            for a, b in combinations(scores, 2)]
    assert len(rhos) == 171
    assert round(statistics.mean(rhos), 3) == 0.418         # paper: 0.40 (DISCREPANCIES #25)


def test_table13_finetune():
    def m(name):
        return round(mean(data.scores(paths.FINETUNE_OUT / 'judge_scores' / f'{name}.json')), 2)
    assert [m('qwen3-4b-base-v2')] + [m(f'qwen3-4b-sft-ep{e}') for e in range(1, 6)] == \
        [1.80, 1.94, 1.94, 1.87, 1.91, 1.89]
    assert [m('qwen3-8b-base-v2')] + [m(f'qwen3-8b-sft-ep{e}') for e in range(1, 6)] == \
        [1.89, 1.94, 1.90, 1.96, 1.86, 1.95]


def test_parse_score_variants():
    assert parse_score('A: 2\nB: 1\nC: 3\nSCORE: 2') == 2
    assert parse_score('A: 4 điểm, kết luận chưa rõ ràng.') == 4
    assert parse_score('A: 4 điểm, kết luận chưa rõ ràng.', any_digit_fallback=False) is None
    assert parse_score('3', 'zero_shot') == 3
