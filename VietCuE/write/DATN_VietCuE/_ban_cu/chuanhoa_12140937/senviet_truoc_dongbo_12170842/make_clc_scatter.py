"""Hình CLC (bộ 166 thuật ngữ, như bài báo) theo độ chính xác cho 19 mô hình.

    cd VietCuE && python write/DATN_VietCuE/figures/src/make_clc_scatter.py

CLC tính lại bằng vietcue.analysis.table5_clc.clc_per_model với paths.LEXICON_V1;
độ chính xác và nhóm mô hình đọc từ results/tables/table4_leaderboard.csv.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

from vietcue import paths
from vietcue.metrics import Lexicon
from vietcue.analysis.table5_clc import clc_per_model

OUT = Path(__file__).resolve().parents[1]
INK, GRID = '#191919', '#e6e6e6'
plt.rcParams.update({
    'font.family': 'Times New Roman', 'font.size': 10,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.edgecolor': '#666666', 'axes.labelcolor': INK,
    'xtick.color': '#444444', 'ytick.color': '#444444', 'pdf.fonttype': 42,
})

# Vị trí nhãn (tọa độ dữ liệu); nhãn xa điểm được nối bằng đường mảnh
POS = {
    'GPT-5': (52.5, 47.5, 'right'), 'Gemini 3.1 Pro': (51.6, 80.9, 'left'),
    'GPT-5.4 Pro': (48.8, 68.4, 'left'), 'Claude Sonnet 4.6': (45.0, 86.5, 'left'),
    'Claude Opus 4.6': (44.5, 78.3, 'left'), 'Qwen3.5 397B': (37.5, 87.0, 'center'),
    'Qwen3-Next 80B': (30.0, 86.5, 'center'), 'DeepSeek-R1': (41.5, 75.2, 'left'),
    'GPT-5.4 Nano': (41.5, 73.2, 'left'), 'GPT-5.4 Mini': (41.5, 71.2, 'left'),
    'Gemini 2.5 Flash': (34.0, 67.8, 'center'), 'GPT-4o': (31.5, 73.8, 'left'),
    'Gemini 2.5 Pro': (27.5, 73.0, 'right'), 'Llama 3.3 70B': (24.5, 77.0, 'right'),
    'GPT-4o Mini': (24.5, 81.5, 'right'), 'GPT-OSS 120B': (27.0, 65.5, 'left'),
    'GPT-OSS 20B': (20.0, 70.5, 'left'), 'Llama 3.2 90B Vision': (12.0, 64.7, 'left'),
    'Llama 3.1 8B': (11.5, 75.2, 'left'),
}


def comma_fmt(v, _):
    return f'{v:.0f}'


def main():
    lb = pd.read_csv(paths.ROOT / 'results' / 'tables' / 'table4_leaderboard.csv').set_index('model')
    clc = clc_per_model(Lexicon(paths.LEXICON_V1))
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    for name in lb.index:
        x, y = lb.loc[name, 'Acc'], clc.loc[name, 'CLC']
        closed = lb.loc[name, 'group'] == 'proprietary'
        ax.scatter(x, y, s=36, marker='o' if closed else 's', color=INK if closed else 'white',
                   edgecolor=INK, linewidth=1.2, zorder=3)
        tx, ty, ha = POS[name]
        far = abs(tx - x) > 1.6 or abs(ty - y) > 1.2
        ax.annotate(name, (x, y), xytext=(tx, ty), textcoords='data', fontsize=7.5, color=INK,
                    ha=ha, va='center',
                    arrowprops=dict(arrowstyle='-', color='#888888', lw=0.5, shrinkA=1, shrinkB=3)
                    if far else None)
    ax.scatter([], [], s=36, marker='o', color=INK, label='closed-source')
    ax.scatter([], [], s=36, marker='s', color='white', edgecolor=INK, linewidth=1.2, label='open-source')
    ax.legend(frameon=False, loc='lower left', fontsize=8.5)
    ax.set_xlim(5, 62); ax.set_ylim(40, 90)
    ax.set_xlabel('Độ chính xác (%)'); ax.set_ylabel('CLC (%)')
    ax.xaxis.set_major_formatter(plt.FuncFormatter(comma_fmt))
    ax.grid(True, color=GRID); ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(OUT / 'fig_clc_accuracy.pdf', bbox_inches='tight')
    print('wrote fig_clc_accuracy')


if __name__ == '__main__':
    main()
