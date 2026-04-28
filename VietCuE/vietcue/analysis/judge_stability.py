"""§4 "Judge stability": spread of per-model mean CSAT across four scoring
passes (run 0 = released leaderboard score, runs 1-3 = re-scores) on the
494-pair sample, and Spearman correlation of the 19-model ranking between
every pair of passes.

    python -m vietcue.analysis.judge_stability
"""
import statistics
from collections import defaultdict
from itertools import combinations

import pandas as pd
from scipy.stats import spearmanr

from vietcue import paths
from vietcue.utils import load_json, write_table


def main():
    sample = load_json(paths.JUDGE_STABILITY / 'sample_494.json')
    runs = {0: {(r['id'], r['model_name']): r['run0_score'] for r in sample}}
    for i in (1, 2, 3):
        p = paths.JUDGE_STABILITY / f'run_{i}.json'
        if p.exists():
            runs[i] = {(d['id'], d['model_name']): d['score'] for d in load_json(p)['details']
                       if d.get('score') is not None}
    ids = sorted(runs)

    keys = sorted({k for r in runs.values() for k in r}, key=str)
    swings = [k for k in keys if (s := [runs[i][k] for i in ids if k in runs[i]]) and max(s) - min(s) >= 2]
    print(f'Runs: {ids}; pairs: {len(keys)}; pairs swinging >= 2 points: {len(swings)}')

    per_model = defaultdict(dict)
    for i in ids:
        by_model = defaultdict(list)
        for (_, model), score in runs[i].items():
            by_model[model].append(score)
        for model, s in by_model.items():
            per_model[model][i] = statistics.mean(s)
    table = pd.DataFrame(per_model).T[ids]
    table['mean'] = table[ids].mean(axis=1)
    table['std'] = table[ids].apply(lambda r: statistics.pstdev(r), axis=1)
    write_table(table, 'judge_stability', 'Judge stability: per-model mean CSAT per scoring pass', '%.3f')
    print(f'\nMean per-model std: {table["std"].mean():.3f}   max: {table["std"].max():.3f}')

    rhos = []
    for a, b in combinations(ids, 2):
        rho, p = spearmanr(table[a], table[b])
        rhos.append(rho)
        print(f'  Spearman(run{a}, run{b}) = {rho:.3f}  p = {p:.2g}')
    print(f'Mean pairwise Spearman rho = {statistics.mean(rhos):.3f} (range {min(rhos):.2f}-{max(rhos):.2f})')


if __name__ == '__main__':
    main()
