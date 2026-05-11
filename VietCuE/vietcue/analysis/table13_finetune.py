"""App. N Table 13: mean CSAT on test-247 of Qwen3-4B / Qwen3-8B before
fine-tuning and after each of the 5 SFT epochs (one generation, one judge
pass per checkpoint).

    python -m vietcue.analysis.table13_finetune

Judged files (outputs/finetune/judge_scores/) and the answer files they
scored (outputs/finetune/responses/):
    qwen3-{4b,8b}-base-v2     <- qwen3-{4b,8b}-baseline.json
    qwen3-{4b,8b}-sft-ep{N}   <- qwen3-{4b,8b}-sft-epoch{N}.json
    qwen3-8b-ft-fullsft3ep    <- qwen3-8b-sft.json  (second generation from the final 8B checkpoint)
Other judged files are earlier exploratory runs not reported in the paper.
"""
import pandas as pd

from vietcue import data, paths
from vietcue.utils import write_table


def mean_csat(name: str) -> float:
    s = data.scores(paths.FINETUNE_OUT / 'judge_scores' / f'{name}.json')
    return sum(s.values()) / len(s)


def main():
    rows = {}
    for size in ('4b', '8b'):
        rows[f'Qwen3-{size.upper()}'] = {'Base': mean_csat(f'qwen3-{size}-base-v2'),
                                         **{f'ep{e}': mean_csat(f'qwen3-{size}-sft-ep{e}') for e in range(1, 6)}}
    write_table(pd.DataFrame(rows).T, 'table13_finetune', 'Table 13: mean CSAT by SFT epoch', '%.2f')
    print(f'\nSecond generation from the final Qwen3-8B checkpoint: {mean_csat("qwen3-8b-ft-fullsft3ep"):.2f}')


if __name__ == '__main__':
    main()
