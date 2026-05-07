"""App. B Table 7: per-category train / test counts (9 categories).

    python -m vietcue.analysis.table7_dataset
"""
from collections import Counter

import pandas as pd

from vietcue import data
from vietcue.utils import write_table


def main():
    train = Counter(data.topic(it) for it in data.train_items())
    test = Counter(data.topic(it) for it in data.test_items().values())
    df = pd.DataFrame({'Train': train, 'Test': test}).reindex(data.TOPICS).fillna(0).astype(int)
    df = df.sort_values('Train', ascending=False)
    df['Total'] = df.Train + df.Test
    df.loc['Total'] = df.sum()
    write_table(df, 'table7_dataset', 'Table 7: per-category train/test counts', '%d')


if __name__ == '__main__':
    main()
