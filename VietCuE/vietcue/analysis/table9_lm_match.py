"""App. G Table 9: aspect-based accuracy (Acc_C, CSAT > 2) vs strict binary
LM-match accuracy (Acc_M) on the same 19 x 247 (model, question) pairs.

    python -m vietcue.analysis.table9_lm_match

Acc_C is computed from the leaderboard scores (the original script copied
these values from the paper source). Ties in Acc_M are ranked in alphabetical
model-key order, as in the original. Note (docs/DISCREPANCIES.md): for GPT-5,
Gemini 3.1 Pro, Llama 3.3 70B and Qwen3.5 397B the released LM-match files
judged a different generation run than the leaderboard answers.
"""
import pandas as pd
from scipy.stats import pearsonr, spearmanr

from vietcue import data, paths
from vietcue.metrics import accuracy
from vietcue.utils import load_json, write_table


def main():
    rows, pair_counts = [], {'C_pass_M_true': 0, 'C_pass_M_false': 0, 'C_fail_M_true': 0, 'C_fail_M_false': 0}
    false_by_score = {}
    for key in sorted(data.leaderboard_models()):
        sc = data.leaderboard_scores(key)
        lm = {int(r['id']): r.get('lm_match') is True for r in load_json(paths.LM_MATCH / 'per_model' / f'{key}.json')}
        acc_c = 100 * accuracy(sc.values())
        acc_m = 100 * sum(lm.values()) / len(lm)
        rows.append({'key': key, 'model': data.display_name(key), 'Acc_C': round(acc_c, 1), 'Acc_M': acc_m,
                     'mean_csat': sum(sc.values()) / len(sc)})
        for q, s in sc.items():
            c, m = s > 2, lm.get(q, False)
            pair_counts[f"C_{'pass' if c else 'fail'}_M_{'true' if m else 'false'}"] += 1
            if c and not m:
                false_by_score[s] = false_by_score.get(s, 0) + 1

    df = pd.DataFrame(rows)
    df['rank_C'] = df.mean_csat.rank(ascending=False, method='first').astype(int)
    df = df.sort_values('Acc_M', ascending=False, kind='stable')
    df['rank_M'] = range(1, len(df) + 1)
    df['delta'] = df.Acc_C - df.Acc_M
    df['ratio'] = df.Acc_C / df.Acc_M
    df = df.sort_values('rank_C').set_index('model')
    write_table(df[['Acc_C', 'Acc_M', 'delta', 'ratio', 'rank_C', 'rank_M']], 'table9_lm_match',
                'Table 9: aspect accuracy vs binary LM-match', '%.1f')

    rho, p = spearmanr(df.Acc_C, df.Acc_M)
    r, pr = pearsonr(df.Acc_C, df.Acc_M)
    print(f'\nMeans: Acc_C {df.Acc_C.mean():.1f}  Acc_M {df.Acc_M.mean():.1f}  '
          f'delta {df.delta.mean():+.1f}  ratio {df.ratio.mean():.1f}')
    print(f'Spearman rho = {rho:+.2f} (p = {p:.3f});  Pearson r = {r:+.2f} (p = {pr:.3f})')
    print(f'Models moving >= 3 ranks: {int(((df.rank_C - df.rank_M).abs() >= 3).sum())}')
    n_cf = pair_counts['C_pass_M_false']
    print(f'Pairs: {sum(pair_counts.values())}; {pair_counts}')
    print(f'Pass CSAT but fail LM-match: {n_cf} ({100 * n_cf / sum(pair_counts.values()):.1f}%), '
          f'of which score 3: {100 * false_by_score.get(3, 0) / n_cf:.1f}%  (by score: {false_by_score})')


if __name__ == '__main__':
    main()
