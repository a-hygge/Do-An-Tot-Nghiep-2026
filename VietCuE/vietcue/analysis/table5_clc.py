"""§6 Table 5: Cultural Lexicon Coverage per model on test-247 (Eq. 1).

    python -m vietcue.analysis.table5_clc

CLC is averaged over items whose gold answer contains at least one lexicon
term (82 of 247 with the v2 lexicon; 104 with the original 166-term v1). The "non-echo" column additionally drops gold terms that
already occur in the question (items with >= 1 remaining term), the
question-echo analysis of the current release (not in the 7093 paper text).
Also writes results/tables/figure1_data.csv (accuracy vs CLC, Figure 1).
"""
import statistics

import pandas as pd

from vietcue import data
from vietcue.metrics import Lexicon, accuracy, bootstrap_ci, clc
from vietcue.utils import write_table


def clc_per_model(lex: Lexicon) -> pd.DataFrame:
    items = data.test_items()
    gold_t = {q: lex.terms_in(it['gold_answer']) for q, it in items.items()}
    q_t = {q: lex.terms_in(it['question']) for q, it in items.items()}
    rows = {}
    for key in data.leaderboard_models():
        full, noecho = [], []
        for q, ans in data.responses(key).items():
            out = lex.terms_in(ans)
            if (v := clc(gold_t[q], out)) is not None:
                full.append(v)
            if (v := clc(gold_t[q] - q_t[q], out)) is not None:
                noecho.append(v)
        sc = data.leaderboard_scores(key)
        lo, hi = bootstrap_ci(full)
        lo_ne, hi_ne = bootstrap_ci(noecho)
        rows[data.display_name(key)] = {
            'CLC': 100 * statistics.mean(full), 'CI_low': 100 * lo, 'CI_high': 100 * hi, 'n': len(full),
            'CLC_non_echo': 100 * statistics.mean(noecho), 'CI_ne_low': 100 * lo_ne, 'CI_ne_high': 100 * hi_ne,
            'n_non_echo': len(noecho),
            'Acc': 100 * accuracy(sc.values()),
        }
    return pd.DataFrame(rows).T


def main():
    lex = Lexicon()
    print(f'{len(lex.terms)} unique lexicon terms')
    df = clc_per_model(lex).sort_values('CLC', ascending=False)
    df[['n', 'n_non_echo']] = df[['n', 'n_non_echo']].astype(int)
    df['rank_non_echo'] = df.CLC_non_echo.rank(ascending=False, method='first').astype(int)
    write_table(df[['CLC', 'CI_low', 'CI_high', 'n']], 'table5_clc',
                'Table 5: Cultural Lexicon Coverage (%), lexicon v2, 95% bootstrap CI', '%.1f')
    write_table(df[['CLC', 'CLC_non_echo', 'CI_ne_low', 'CI_ne_high', 'rank_non_echo', 'n_non_echo']], 'clc_question_echo',
                'CLC with / without question-echo terms', '%.1f')
    write_table(df[['Acc', 'CLC']], 'figure1_data', 'Figure 1 data: accuracy vs CLC', '%.1f')


if __name__ == '__main__':
    main()
