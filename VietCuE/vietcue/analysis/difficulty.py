"""App. H-I: question characteristics and difficulty predictors.

    python -m vietcue.analysis.difficulty

* Table 10 - per-sub-topic means of q_len, ref_len, entity counts, %year,
  Qwen3-8B PPL and entropy.
* App. I   - Spearman correlation of each feature with collective
  difficulty (1 - mean normalised score over the 19 models) and linear
  regression R^2 (surface features + domain dummies, with/without PPL and
  entropy).
* Table 11 - PPL quintiles vs mean CSAT over the 19 models.
* Partial rank correlation of PPL with mean CSAT, controlling for the
  word-segmented gold-answer length (and optionally the 9 sub-topics).
  Ranks of PPL and mean CSAT are regressed (OLS with intercept) on the rank
  of the length plus topic dummies; the Pearson correlation of the residuals
  is reported, with p from a t-test on n - 2 - k degrees of freedom.

Inputs: outputs/features/question_features.csv (word-segmented lengths,
underthesea NER entity counts, earlier 3-way domain label) and
outputs/features/qwen3_8b_ppl_entropy.csv (vietcue.inference.qwen_ppl).
As in the original scripts, Table 10 and the PPL-length correlation use the
word-segmented lengths, while the App. I correlations and regression use
``\\w+`` syllable counts recomputed from the text; the regression uses the
earlier 3-way domain label. These choices reproduce the reported numbers
(docs/DISCREPANCIES.md).
"""
import re

import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr, t as t_dist
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler

from vietcue import data, paths
from vietcue.utils import write_table

SURFACE = ['q_len', 'ref_len', 'has_year', 'has_number']


def question_table() -> pd.DataFrame:
    items = data.test_items()
    feats = pd.read_csv(paths.FEATURES / 'question_features.csv').set_index('qid')
    ppl = pd.read_csv(paths.FEATURES / 'qwen3_8b_ppl_entropy.csv').set_index('qid')
    lb = data.leaderboard_frame()
    q = pd.DataFrame({'topic': {k: data.topic(it) for k, it in items.items()},
                      'domain_v1': feats['domain'],
                      'difficulty': 1.0 - lb.groupby('qid').score_norm.mean(),
                      'mean_csat': lb.groupby('qid').score.mean()})
    # surface features recomputed from text exactly as in the original regression script
    q['q_len'] = [len(re.findall(r'\w+', items[k]['question'], flags=re.UNICODE)) for k in q.index]
    q['ref_len'] = [len(re.findall(r'\w+', items[k]['gold_answer'], flags=re.UNICODE)) for k in q.index]
    q['has_year'] = [int(bool(re.search(r'\b(1[89]|20)\d{2}\b', items[k]['question']))) for k in q.index]
    q['has_number'] = [int(bool(re.search(r'\d{2,}', items[k]['question']))) for k in q.index]
    # word-segmented lengths precomputed with the entity features (used by Table 10)
    q['q_len_seg'], q['ref_len_seg'] = feats['q_len'], feats['ref_len']
    q['ent_q'], q['ent_ref'] = feats['n_entity_q'], feats['n_entity_ref']
    q['ppl'], q['entropy'] = ppl['perplexity'], ppl['mean_entropy']
    return q


def partial_spearman(x, y, covariates: list) -> tuple[float, float]:
    """Partial rank correlation of x and y given covariates.

    x, y and every 1-D covariate are rank-transformed (average ranks for ties);
    a 2-D covariate (e.g. topic dummies) is used as is. Returns (rho, p).
    """
    n = len(x)
    cols = [np.ones(n)]
    for c in covariates:
        c = np.asarray(c, dtype=float)
        cols.extend([rankdata(c)] if c.ndim == 1 else list(c.T))
    Z = np.column_stack(cols)
    resid = lambda v: v - Z @ np.linalg.lstsq(Z, v, rcond=None)[0]
    ex, ey = resid(rankdata(x)), resid(rankdata(y))
    rho = float(np.corrcoef(ex, ey)[0, 1])
    k = Z.shape[1] - 1
    dof = n - 2 - k
    tstat = rho * np.sqrt(dof / (1 - rho ** 2))
    return rho, float(2 * t_dist.sf(abs(tstat), dof))


def ppl_partial(q: pd.DataFrame) -> dict:
    topics = pd.get_dummies(q.topic, drop_first=True).astype(float).values
    return {
        'length': partial_spearman(q.ppl, q.mean_csat, [q.ref_len_seg]),
        'length+topic': partial_spearman(q.ppl, q.mean_csat, [q.ref_len_seg, topics]),
    }


def r2(q: pd.DataFrame, cols: list[str]) -> float:
    X = pd.get_dummies(q[cols + ['domain_v1']], columns=['domain_v1'], drop_first=True).astype(float)
    X = StandardScaler().fit_transform(X)
    return LinearRegression().fit(X, q.difficulty).score(X, q.difficulty)


def main():
    q = question_table()

    cols = ['q_len_seg', 'ref_len_seg', 'ent_q', 'ent_ref', 'has_year', 'ppl', 'entropy']
    t10 = q.groupby('topic')[cols].mean().reindex(data.TOPICS)
    t10.loc['Overall'] = q[cols].mean()
    t10.insert(0, 'n', q.groupby('topic').size().reindex(data.TOPICS).tolist() + [len(q)])
    t10['has_year'] *= 100
    write_table(t10.rename(columns={'has_year': '%year', 'q_len_seg': 'q_len', 'ref_len_seg': 'ref_len'}),
                'table10_question_chars', 'Table 10: per-sub-topic question attributes', '%.3f')

    corr = {f: dict(zip(['rho', 'p'], spearmanr(q[f], q.difficulty)))
            for f in ['q_len', 'ref_len', 'ent_q', 'ent_ref', 'has_year', 'has_number', 'ppl', 'entropy']}
    write_table(pd.DataFrame(corr).T, 'appI_difficulty_correlations',
                'App. I: Spearman correlation with collective difficulty', '%.4g')
    print(f'\nR^2 surface + domain:                {r2(q, SURFACE):.3f}')
    print(f'R^2 surface + domain + PPL + entropy: {r2(q, SURFACE + ["ppl", "entropy"]):.3f}')
    rho, p = spearmanr(q.ppl, q.ref_len_seg)
    print(f'Spearman(PPL, ref_len) = {rho:+.3f} (p = {p:.2g})   [word-segmented gold length]')

    q['quintile'] = pd.qcut(q.ppl, 5, labels=['Q1', 'Q2', 'Q3', 'Q4', 'Q5'])
    lb = data.leaderboard_frame().merge(q[['quintile']], left_on='qid', right_index=True)
    t11 = pd.DataFrame({
        'n_q': q.groupby('quintile', observed=True).size(),
        'ppl_min': q.groupby('quintile', observed=True).ppl.min(),
        'ppl_max': q.groupby('quintile', observed=True).ppl.max(),
        'mean_csat_19': lb.groupby('quintile', observed=True).score.mean(),
        'pct_le2': lb.groupby('quintile', observed=True).score.apply(lambda s: 100 * (s <= 2).mean()),
    })
    write_table(t11, 'table11_ppl_quintiles', 'Table 11: PPL quintiles vs mean CSAT (19 models)', '%.3f')
    rho, p = spearmanr(q.ppl, q.mean_csat)
    print(f'Question-level Spearman(PPL, mean CSAT) = {rho:+.3f} (p = {p:.3f})')
    for name, (r, pv) in ppl_partial(q).items():
        print(f'Partial Spearman(PPL, mean CSAT | {name}) = {r:+.3f} (p = {pv:.3f})')


if __name__ == '__main__':
    main()
