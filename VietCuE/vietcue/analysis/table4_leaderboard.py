"""§5 leaderboard: Table 4 (mean CSAT, accuracy) and Table 8 (per sub-topic),
plus the numbers quoted in Finding 1.

    python -m vietcue.analysis.table4_leaderboard

Group means are averages of the per-model values rounded to two decimals
(CSAT) / one decimal (accuracy), as in the original table script.
"""
from collections import Counter

import pandas as pd

from vietcue import data
from vietcue.metrics import accuracy
from vietcue.utils import write_table


def main():
    items = data.test_items()
    topic_of = {qid: data.topic(it) for qid, it in items.items()}
    n_topic = Counter(topic_of.values())

    rows, per_item = [], {}
    for key in data.leaderboard_models():
        sc = data.leaderboard_scores(key)
        per_item[key] = sc
        row = {'model': data.display_name(key), 'group': data.model_group(key),
               'CSAT': round(sum(sc.values()) / len(sc), 2), 'Acc': round(100 * accuracy(sc.values()), 1)}
        for t in data.TOPICS:
            vals = [s for q, s in sc.items() if topic_of[q] == t]
            row[f'{t} ({n_topic[t]})'] = round(sum(vals) / len(vals), 2)
        rows.append(row)

    df = pd.DataFrame(rows).sort_values('CSAT', ascending=False, kind='stable')
    df.insert(0, 'rank', range(1, len(df) + 1))
    df = df.sort_values(['group', 'rank'], ascending=[False, True]).set_index('model')

    write_table(df[['rank', 'group', 'CSAT', 'Acc']], 'table4_leaderboard',
                'Table 4: mean CSAT and accuracy (CSAT > 2) on test-247', '%.2f')
    write_table(df.drop(columns=['group']), 'table8_subtopic',
                'Table 8: per-sub-topic CSAT on test-247', '%.2f')

    # plain-float mean in rank order, formatted like the original script
    # (the open-weight CSAT mean is 1.965 and prints as 1.97)
    print('\nGroup means (of rounded per-model values):')
    for g in ('proprietary', 'open-weight'):
        sub = df[df.group == g].sort_values('rank')
        print(f'  {g:12s} CSAT {sum(sub.CSAT) / len(sub):.2f}  Acc {sum(sub.Acc) / len(sub):.1f}')

    # Finding 1
    qids = list(items)
    all_ge4 = sum(1 for q in qids if all(per_item[m][q] >= 4 for m in per_item))
    modal2 = sum(1 for m in per_item if Counter(per_item[m].values()).most_common(1)[0][0] == 2)
    print(f'\nItems scored >= 4 by all {len(per_item)} models: {all_ge4}/{len(qids)}')
    print(f'Models whose modal score is 2: {modal2}/{len(per_item)}')


if __name__ == '__main__':
    main()
