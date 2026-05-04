"""§4 Table 3: agreement of the four GPT-5 judge prompts with the human
reference on GPT-4o's 247 answers.

    python -m vietcue.analysis.table3_judge_agreement               # --reference AB (paper)
    python -m vietcue.analysis.table3_judge_agreement --reference B

``AB``: mean of annotators A (sample_id 1-175) and B (73-247) where both
exist, single score elsewhere -> 247 items. This is the reference of the
paper (kappa_q 0.742 for the aspect prompt). ``B``: annotator B only (175
items), the reference used by the current public release, because A's scores
coincide with LLM scores pre-filled in the annotation sheet
(data/human_annotations/excluded/README.md, docs/DISCREPANCIES.md).
"""
import argparse

import pandas as pd

from vietcue import paths
from vietcue.metrics import agreement
from vietcue.utils import load_json, write_table

STRATEGIES = [('zero_shot', 'Zero-shot'), ('cot', 'CoT'), ('demonstration', 'Few-shot'),
              ('aspect_based', 'Aspect')]


def _annotator(path) -> dict[int, float]:
    df = pd.read_excel(path)
    df['human_score'] = pd.to_numeric(df['human_score'], errors='coerce')
    return {int(s): float(h) for s, h in zip(df['sample_id'], df['human_score']) if pd.notna(h)}


def human_reference(kind: str) -> dict[int, float]:
    b = _annotator(paths.ANNOTATOR_B)
    if kind == 'B':
        return b
    a = _annotator(paths.ANNOTATOR_A)
    ref = {}
    for sid in range(1, 248):
        if sid in a and sid in b:
            ref[sid] = (a[sid] + b[sid]) / 2
        elif sid in a or sid in b:
            ref[sid] = a.get(sid, b.get(sid))
    return ref


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reference', choices=['AB', 'B'], default='AB')
    args = ap.parse_args()

    human = human_reference(args.reference)
    rows = {'Human': {'n': len(human), 'mean': sum(human.values()) / len(human), 'L1': 0.0, 'L2': 0.0,
                      'EM': 100.0, 'within1': 100.0, 'kappa_q': 1.0, 'alpha': 1.0}}
    for key, name in STRATEGIES:
        judged = {r['sample_id']: r['score'] for r in load_json(
            paths.JUDGE_VALIDATION / 'judge_scores' / f'{key}.json')['details'] if r.get('score') is not None}
        ids = sorted(set(human) & set(judged))
        rows[name] = agreement([human[i] for i in ids], [judged[i] for i in ids])
    df = pd.DataFrame(rows).T[['n', 'mean', 'L1', 'L2', 'EM', 'within1', 'kappa_q', 'alpha']]
    df['n'] = df['n'].astype(int)

    if args.reference == 'AB':
        a, b = _annotator(paths.ANNOTATOR_A), _annotator(paths.ANNOTATOR_B)
        both = sorted(set(a) & set(b))
        from sklearn.metrics import cohen_kappa_score
        k = cohen_kappa_score([int(a[i]) for i in both], [int(b[i]) for i in both], weights='quadratic')
        print(f'Inter-annotator quadratic kappa on {len(both)} shared items: {k:.3f}')
    write_table(df, f'table3_judge_agreement_{args.reference}',
                f'Table 3: judge prompts vs human reference ({args.reference})', '%.3f')


if __name__ == '__main__':
    main()
