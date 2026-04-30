"""App. J: universal difficulty and model disagreement.

    python -m vietcue.analysis.model_agreement

Items hard for every model (max score <= 1), items easy for every model
(min score >= 4), and the mean pairwise Spearman correlation between the 19
models' item-score vectors (171 pairs). The paper reports 0.40; the released
scores give 0.418 (docs/DISCREPANCIES.md).
"""
from itertools import combinations

import pandas as pd
from scipy.stats import spearmanr

from vietcue import data


def main():
    items = data.test_items()
    scores = pd.DataFrame({data.display_name(m): data.leaderboard_scores(m) for m in data.leaderboard_models()})
    hard = scores.index[scores.max(axis=1) <= 1]
    easy = scores.index[scores.min(axis=1) >= 4]
    print(f'Items with max score <= 1 (hard for all): {len(hard)} '
          f'{sorted(data.topic(items[q]) for q in hard)}')
    print(f'Items with min score >= 4 (easy for all): {len(easy)}')
    rhos = [spearmanr(scores[a], scores[b])[0] for a, b in combinations(scores.columns, 2)]
    print(f'Mean pairwise Spearman over {len(rhos)} model pairs: {sum(rhos) / len(rhos):.3f} '
          f'(range {min(rhos):.2f}-{max(rhos):.2f})')


if __name__ == '__main__':
    main()
