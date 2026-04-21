"""§6 "Relation to judged quality", Figure 3 and App. K: CLC against the
1-5 scores that the frontier-filter run attached to the three filter models'
answers on the training corpus (5,973 (item, model) pairs whose gold
contains a lexicon term).

    python -m vietcue.analysis.clc_validation

These scores are LLM scores from the filter run (each filter model scored
its own answer, docs/DISCREPANCIES.md), not human scores.
"""
import pandas as pd
from scipy.stats import kendalltau, spearmanr

from vietcue import data
from vietcue.metrics import Lexicon, clc
from vietcue.utils import write_table

FILTER_MODELS = [('claude-opus-4.6', 'Claude Opus 4.6'), ('gemini-2.5-pro', 'Gemini 2.5 Pro'),
                 ('gpt-5.4', 'GPT-5.4')]


def pairs_frame(lex: Lexicon) -> pd.DataFrame:
    rows = []
    for it in data.train_items():
        gold = lex.terms_in(it.get('answer', ''))
        if not gold:
            continue
        for key, name in FILTER_MODELS:
            ans, score = it.get(f'{key}_answer', ''), it.get(f'{key}_csat_score')
            if not ans or score is None:
                continue
            rows.append({'id': it['id'], 'topic': data.topic(it), 'model': name, 'score': int(score),
                         'clc': clc(gold, lex.terms_in(ans))})
    return pd.DataFrame(rows)


def main():
    df = pairs_frame(Lexicon())
    print(f'(item, model) pairs with a gold lexicon term: {len(df)}')

    bins = df.groupby('score').clc.agg(['count', 'mean', 'std'])
    bins['pct_clc0'] = df.groupby('score').clc.apply(lambda s: 100 * (s == 0).mean())
    write_table(bins, 'figure3_clc_by_score', 'Figure 3 / App. B: mean CLC by score bin', '%.3f')

    rho, p = spearmanr(df.score, df.clc)
    tau, p_tau = kendalltau(df.score, df.clc)
    print(f'Spearman rho = {rho:.3f} (p = {p:.3g});  Kendall tau = {tau:.3f} (p = {p_tau:.3g})')

    write_table(df.pivot_table(values='clc', index='score', columns='model', aggfunc='mean'),
                'appK_clc_by_score_model', 'App. K: mean CLC by score bin and filter model', '%.3f')

    lifts = {}
    for t in data.TOPICS:
        sub = df[df.topic == t]
        if (sub.score == 1).any() and (sub.score == 5).any():
            c1, c5 = sub[sub.score == 1].clc.mean(), sub[sub.score == 5].clc.mean()
            lifts[t] = {'n': len(sub), 'n_bin1': int((sub.score == 1).sum()),
                        'clc_bin1': c1, 'clc_bin5': c5, 'lift': c5 - c1}
    write_table(pd.DataFrame(lifts).T, 'appK_clc_lift_by_topic',
                'App. K: CLC lift from score bin 1 to 5 per sub-topic', '%.3f')


if __name__ == '__main__':
    main()
