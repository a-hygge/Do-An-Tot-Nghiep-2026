"""§7.2 Table 6: paired cue rewrite. For each model, v2 (correct marker
"ở Việt Nam") and v3 (incorrect marker "ở Trung Quốc") are compared with the
original v1 on the items scored in both variants: mean CSAT change and a
two-sided paired Wilcoxon signed-rank test (zero_method='wilcox'). Holm's
correction is applied across all 18 tests. Also App. M: GPT-5.4 Pro's
Delta_2 by sub-topic.

    python -m vietcue.analysis.table6_cue_rewrite
"""
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

from vietcue import data, paths
from vietcue.metrics import holm
from vietcue.utils import write_table

MODELS = ['claude-opus-4.6', 'claude-sonnet-4.6', 'gemini-3.1-pro', 'deepseek-r1', 'gpt-5',
          'gpt-5.4-pro', 'qwen3.5-397b', 'qwen3-next-80b', 'llama-3.3-70b']
DISPLAY = {'gemini-3.1-pro': 'Gemini 3.1 Pro'}


def load(version: str, model: str) -> dict[int, int]:
    return data.scores(paths.CUE_REWRITE_OUT / 'judge_scores' / version / f'{model}.json')


def paired(a: dict, b: dict) -> dict:
    common = sorted(set(a) & set(b))
    sa, sb = np.array([a[q] for q in common]), np.array([b[q] for q in common])
    p = wilcoxon(sb, sa, zero_method='wilcox', alternative='two-sided').pvalue
    return {'n': len(common), 'delta': sb.mean() - sa.mean(), 'p': p}


def main():
    rows, pvals = {}, {}
    for m in MODELS:
        v1 = load('v1_original', m)
        r2, r3 = paired(v1, load('v2_vn_explicit', m)), paired(v1, load('v3_tq_explicit', m))
        name = DISPLAY.get(m, data.display_name(m))
        rows[name] = {'n2': r2['n'], 'delta2': r2['delta'], 'p2': r2['p'],
                      'n3': r3['n'], 'delta3': r3['delta'], 'p3': r3['p']}
        pvals[(name, 2)], pvals[(name, 3)] = r2['p'], r3['p']

    rejected = holm(pvals)
    df = pd.DataFrame(rows).T
    df['holm2'] = [rejected[(n, 2)] for n in df.index]
    df['holm3'] = [rejected[(n, 3)] for n in df.index]
    df[['n2', 'n3']] = df[['n2', 'n3']].astype(int)
    write_table(df[['n2', 'delta2', 'p2', 'holm2', 'n3', 'delta3', 'p3', 'holm3']], 'table6_cue_rewrite',
                'Table 6: mean CSAT change vs v1 (holm = significant after Holm over 18 tests)', '%.4f')
    print(f"\nDelta_2 significant after Holm: {int(df.holm2.sum())}/9;  "
          f"Delta_3 < 0 at uncorrected .05: {int(((df.delta3 < 0) & (df.p3 < .05)).sum())}/9, "
          f"after Holm: {int(df.holm3.sum())}/9")

    # App. M: GPT-5.4 Pro Delta_2 per sub-topic
    items = data.test_items()
    v1, v2 = load('v1_original', 'gpt-5.4-pro'), load('v2_vn_explicit', 'gpt-5.4-pro')
    by_topic = {}
    for q in set(v1) & set(v2):
        by_topic.setdefault(data.topic(items[q]), []).append(v2[q] - v1[q])
    appm = pd.DataFrame({t: {'n': len(d), 'delta2': float(np.mean(d))} for t, d in by_topic.items()}).T
    appm = appm.reindex([t for t in data.TOPICS if t in appm.index])
    appm['n'] = appm['n'].astype(int)
    write_table(appm, 'appM_gpt54pro_delta2_by_topic', 'App. M: GPT-5.4 Pro Delta_2 by sub-topic', '%.3f')


if __name__ == '__main__':
    main()
