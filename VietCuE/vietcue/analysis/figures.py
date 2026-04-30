"""Figures 1 and 3 of the paper, drawn from the released outputs.

    python -m vietcue.analysis.figures   # -> results/figures/figure{1,3}_*.{pdf,png}

Figure 1: accuracy (share of CSAT > 2) vs Cultural Lexicon Coverage, 19 models.
Figure 3: mean CLC by score bin on the 5,973 training pairs (bars annotated
with mean and n). Figure 2 (construction pipeline) is a TikZ diagram in the
paper source and has no data. No plotting script survived for Figure 1, so
this layout is a re-drawing of the same numbers, not the original file.
"""
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

from vietcue import data, paths  # noqa: E402
from vietcue.analysis.clc_validation import pairs_frame  # noqa: E402
from vietcue.analysis.table5_clc import clc_per_model  # noqa: E402
from vietcue.metrics import Lexicon  # noqa: E402

GROUP_COLOR = {'proprietary': '#2a6fdb', 'open-weight': '#e07b39'}


def _save(fig, name):
    paths.FIGURES.mkdir(parents=True, exist_ok=True)
    for ext in ('pdf', 'png'):
        fig.savefig(paths.FIGURES / f'{name}.{ext}', dpi=200, bbox_inches='tight')
    plt.close(fig)
    print(f'-> results/figures/{name}.pdf|.png')


def figure1(lex: Lexicon):
    df = clc_per_model(lex)
    group = {data.display_name(k): data.model_group(k) for k in data.leaderboard_models()}
    fig, ax = plt.subplots(figsize=(5.2, 3.8))
    for g, color in GROUP_COLOR.items():
        sub = df[[group[m] == g for m in df.index]]
        ax.scatter(sub.Acc, sub.CLC, s=28, color=color, label=g, zorder=3)
    for m, r in df.iterrows():
        ax.annotate(m, (r.Acc, r.CLC), fontsize=6, xytext=(3, 2), textcoords='offset points')
    ax.set_xlabel('Accuracy (% items with CSAT > 2)')
    ax.set_ylabel('Cultural Lexicon Coverage (%)')
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    _save(fig, 'figure1_accuracy_vs_clc')


def figure3(lex: Lexicon):
    bins = pairs_frame(lex).groupby('score').clc.agg(['mean', 'count'])
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    ax.bar(bins.index, bins['mean'], color='#2a6fdb', width=0.6)
    for s, r in bins.iterrows():
        ax.text(s, r['mean'] + 0.01, f"{r['mean']:.3f}\nn={int(r['count'])}", ha='center', fontsize=7)
    ax.set_xlabel('Direct-prompt score (1-5, LLM judge)')
    ax.set_ylabel('Mean CLC')
    ax.set_ylim(0, 1.1)
    ax.grid(alpha=0.3, axis='y')
    _save(fig, 'figure3_clc_by_score')


def main():
    lex = Lexicon()
    figure1(lex)
    figure3(lex)


if __name__ == '__main__':
    main()
