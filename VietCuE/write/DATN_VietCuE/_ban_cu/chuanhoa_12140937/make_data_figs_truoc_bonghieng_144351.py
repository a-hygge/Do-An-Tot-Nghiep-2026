"""Sinh các hình dữ liệu cho báo cáo ĐATN từ kết quả đã phát hành trong repo VietCuE.

    cd VietCuE && python write/DATN_VietCuE/figures/src/make_data_figs.py

Mọi số liệu đọc trực tiếp từ vietcue.data / results/tables, không nhập tay.
"""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from vietcue import data, paths
from vietcue.analysis.table3_judge_agreement import human_reference
from vietcue.utils import load_json

OUT = Path(__file__).resolve().parents[1]
TAB = paths.ROOT / 'results' / 'tables'

plt.rcParams.update({
    'font.family': 'Times New Roman', 'font.size': 10, 'axes.titlesize': 10,
    'axes.spines.top': False, 'axes.spines.right': False,
    'axes.edgecolor': '#666666', 'axes.labelcolor': '#191919',
    'xtick.color': '#444444', 'ytick.color': '#444444',
    'pdf.fonttype': 42,
})
# Bảng màu đen trắng: báo cáo được in đen trắng, nên phân biệt bằng độ xám, ký hiệu và kiểu nét
BLUE, ORANGE, GRID, INK, INK2 = '#1a1a1a', '#8c8c8c', '#e6e6e6', '#191919', '#666666'
TOPIC_VI = {'Law': 'Pháp luật', 'Society': 'Xã hội', 'History': 'Lịch sử', 'Religion': 'Tôn giáo',
            'Customs': 'Phong tục', 'Education': 'Giáo dục', 'Arts': 'Nghệ thuật',
            'Politics': 'Chính trị', 'Economy': 'Kinh tế'}


def comma(x, nd=1):
    return f'{x:.{nd}f}'.replace('.', ',')


def save(fig, name):
    fig.savefig(OUT / f'{name}.pdf', bbox_inches='tight')
    plt.close(fig)
    print('wrote', name)


# 1. Phân bố chủ đề: tỉ lệ % trong tập huấn luyện và tập kiểm thử ---------------
def fig_topics():
    t = pd.read_csv(TAB / 'table7_dataset.csv', index_col=0).drop('Total')
    share = t[['Train', 'Test']] / t[['Train', 'Test']].sum() * 100
    share = share.sort_values('Test')
    y = np.arange(len(share))
    h = 0.38
    fig, ax = plt.subplots(figsize=(6.0, 3.6))
    ax.barh(y + h / 2, share['Test'], h, color=BLUE, label='Tập kiểm thử (247 câu)')
    ax.barh(y - h / 2, share['Train'], h, color=ORANGE, label='Tập huấn luyện (5.081 câu)')
    for yi, (tr, te) in enumerate(zip(share['Train'], share['Test'])):
        ax.text(te + 0.4, yi + h / 2, comma(te), va='center', fontsize=8, color=INK2)
        ax.text(tr + 0.4, yi - h / 2, comma(tr), va='center', fontsize=8, color=INK2)
    ax.set_yticks(y, [TOPIC_VI[k] for k in share.index])
    ax.set_xlabel('Tỉ lệ câu hỏi (%)')
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc='lower right')
    save(fig, 'fig_topics')


# 2. Phân bố điểm CSAT của từng mô hình ------------------------------------------
def fig_score_dist():
    lb = pd.read_csv(TAB / 'table4_leaderboard.csv').sort_values('rank')
    df = data.leaderboard_frame()
    df['name'] = df.model_key.map(data.display_name) if 'model_key' in df else df.model
    dist = (df.groupby('name').score.value_counts(normalize=True).unstack(fill_value=0) * 100)
    dist = dist.reindex(columns=range(6), fill_value=0).reindex(lb.model)
    colors = ['#f4f4f4', '#d4d4d4', '#ababab', '#808080', '#525252', '#1f1f1f']
    fig, ax = plt.subplots(figsize=(6.3, 5.2))
    y = np.arange(len(dist))[::-1]
    left = np.zeros(len(dist))
    for s in range(6):
        ax.barh(y, dist[s], left=left, color=colors[s], edgecolor='#333333', linewidth=0.4,
                label=f'{s} điểm', height=0.72)
        left += dist[s].values
    ax.axvline(0, color=INK2, lw=0.6)
    labels = [f'{r} {m}' for r, m in zip(lb['rank'], lb.model)]
    ax.set_yticks(y, labels)
    for t, g in zip(ax.get_yticklabels(), lb.group):
        t.set_color(INK)
        if g != 'proprietary':
            t.set_fontstyle('italic')  # open-source in nghiêng thay cho màu
    ax.set_xlim(0, 100); ax.set_xlabel('Tỉ lệ câu trả lời (%)')
    ax.legend(ncol=6, frameon=False, loc='upper center', bbox_to_anchor=(0.45, 1.07), fontsize=8.5,
              handlelength=1.2, columnspacing=0.9)
    save(fig, 'fig_score_dist')
    return dist


# 3. Ma trận nhầm lẫn: judge theo khía cạnh so với người chấm ----------------
def fig_judge_confusion():
    human = human_reference('B')
    judged = {r['sample_id']: r['score'] for r in load_json(
        paths.JUDGE_VALIDATION / 'judge_scores' / 'aspect_based.json')['details'] if r.get('score') is not None}
    ids = sorted(set(human) & set(judged))
    m = np.zeros((6, 6), dtype=int)
    for i in ids:
        m[int(human[i]), int(judged[i])] += 1
    fig, ax = plt.subplots(figsize=(3.9, 3.5))
    # Nền trắng, chỉ kẻ ô; ô trên đường chéo (judge trùng người chấm) in đậm
    ax.imshow(np.zeros_like(m), cmap='Greys', vmin=0, vmax=1)
    for k in range(7):
        ax.axhline(k - 0.5, color=INK2, lw=0.6); ax.axvline(k - 0.5, color=INK2, lw=0.6)
    for a in range(6):
        for b in range(6):
            if m[a, b]:
                ax.text(b, a, m[a, b], ha='center', va='center', fontsize=9, color=INK,
                        fontweight='bold' if a == b else 'normal')
    ax.set_xticks(range(6)); ax.set_yticks(range(6))
    ax.set_xlabel('Điểm của judge GPT-5'); ax.set_ylabel('Điểm của người chấm')
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    save(fig, 'fig_judge_confusion')
    return len(ids), int(np.trace(m)), int(sum(m[a, b] for a in range(6) for b in range(6) if abs(a - b) <= 1))


# 4. Phép viết lại: Δ2 và Δ3 theo mô hình ----------------------------------------
def fig_rewrite():
    t = pd.read_csv(TAB / 'table6_cue_rewrite.csv', index_col=0).sort_values('delta3')
    y = np.arange(len(t))
    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    ax.axvline(0, color=INK2, lw=0.8)
    for col, sig, c, mk, ls, lab, dy in [('delta2', 'holm2', BLUE, 'o', '-', 'v2: thêm ``Ở Việt Nam,\'\'', 0.12),
                                         ('delta3', 'holm3', ORANGE, 's', '--', 'v3: thêm ``Ở Trung Quốc,\'\'', -0.12)]:
        for yi, (d, s) in enumerate(zip(t[col], t[sig])):
            ax.plot([0, d], [yi + dy, yi + dy], color=c, lw=1.2, ls=ls)
            ax.scatter(d, yi + dy, s=46, marker=mk, color=c if s else 'white', edgecolor=c, linewidth=1.6, zorder=3)
        ax.scatter([], [], s=46, marker=mk, color=c, label=lab.replace("``", '"').replace("''", '"'))
    ax.scatter([], [], s=46, color='white', edgecolor=INK, linewidth=1.6, label='chưa có ý nghĩa sau Holm')
    ax.set_yticks(y, t.index)
    ax.set_xlabel('Chênh lệch Δ so với câu gốc v1 (điểm CSAT)')
    ax.xaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: comma(v, 1)))
    ax.legend(frameon=False, loc='lower center', bbox_to_anchor=(0.45, 1.0), ncol=3, fontsize=8.5,
              handletextpad=0.3, columnspacing=1.2)
    save(fig, 'fig_rewrite')


# 5. Tinh chỉnh: CSAT theo epoch ---------------------------------------------------
def fig_finetune():
    t = pd.read_csv(TAB / 'table13_finetune.csv', index_col=0)
    x = np.arange(t.shape[1])
    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    for (name, row), c, mk, ls in zip(t.iterrows(), [BLUE, ORANGE], ['o', 's'], ['-', '--']):
        ax.plot(x, row.values, color=c, lw=2, ls=ls, marker=mk, ms=6, label=name)
        ax.text(x[-1] + 0.12, row.values[-1], name, va='center', fontsize=9, color=INK)
    ax.set_xticks(x, ['Gốc'] + [f'Epoch {i}' for i in range(1, t.shape[1])])
    ax.set_ylabel('CSAT trung bình (0--5)'.replace('--', '–'))
    ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.set_ylim(1.75, 2.0); ax.set_xlim(-0.3, x[-1] + 0.9)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: comma(v, 2)))
    ax.legend(frameon=False, loc='lower right', fontsize=8.5)
    save(fig, 'fig_finetune')


# 6. CLC theo độ chính xác (82 câu) và CLC không lặp (38 câu) ------------------------
def fig_clc_accuracy():
    lb = pd.read_csv(TAB / 'table4_leaderboard.csv').set_index('model')
    f1 = pd.read_csv(TAB / 'figure1_data.csv', index_col=0)
    ne = pd.read_csv(TAB / 'clc_question_echo.csv', index_col=0)
    show = ['Gemini 3.1 Pro', 'Claude Sonnet 4.6', 'Qwen3.5 397B', 'GPT-5.4 Pro', 'GPT-5',
            'Llama 3.1 8B', 'Llama 3.2 90B Vision', 'GPT-OSS 20B']
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.6))
    for ax, ycol, src, title, ylab in [
            (axes[0], 'CLC', f1, '(a) CLC trên 82 câu', 'CLC (%)'),
            (axes[1], 'CLC_non_echo', ne, '(b) CLC không lặp trên 38 câu', 'CLC không lặp (%)')]:
        for name in src.index:
            closed = lb.loc[name, 'group'] == 'proprietary'
            ax.scatter(f1.loc[name, 'Acc'], src.loc[name, ycol], s=34, marker='o' if closed else 's',
                       color=INK if closed else 'white', edgecolor=INK, linewidth=1.2, zorder=3)
            if name in show:
                ax.annotate(name, (f1.loc[name, 'Acc'], src.loc[name, ycol]), xytext=(4, 3),
                            textcoords='offset points', fontsize=7.5, color=INK)
        ax.set_title(title); ax.set_xlabel('Độ chính xác (%)'); ax.set_ylabel(ylab)
        ax.grid(True, color=GRID); ax.set_axisbelow(True)
    axes[0].scatter([], [], s=34, marker='o', color=INK, label='closed-source')
    axes[0].scatter([], [], s=34, marker='s', color='white', edgecolor=INK, linewidth=1.2, label='open-source')
    axes[0].legend(frameon=False, loc='upper left', fontsize=8.5)
    fig.tight_layout()
    save(fig, 'fig_clc_accuracy')


# 7. CLC trung bình theo mức điểm ở bước lọc (tập huấn luyện) ------------------------
def fig_clc_by_score():
    b = pd.read_csv(TAB / 'figure3_clc_by_score.csv')
    fig, ax = plt.subplots(figsize=(4.6, 3.1))
    ax.bar(b.score, b['mean'], color='white', edgecolor=INK, linewidth=1.0, width=0.6)
    for s, m, n in zip(b.score, b['mean'], b['count']):
        n_vi = f'{n:,}'.replace(',', '.')
        ax.text(s, m + 0.02, f'{comma(m, 3)}\nn = {n_vi}', ha='center', va='bottom',
                fontsize=7.5, color=INK)
    ax.set_ylim(0, 1.1)
    ax.set_xlabel('Điểm chấm trực tiếp ở bước lọc (1–5)')
    ax.set_ylabel('CLC trung bình')
    ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: comma(v, 1)))
    save(fig, 'fig_clc_by_score')


if __name__ == '__main__':
    fig_topics()
    fig_clc_accuracy()
    fig_clc_by_score()
    d = fig_score_dist()
    print('score dist (rows=models):'); print(d.round(1).to_string())
    print('judge confusion n, exact, within1:', fig_judge_confusion())
    fig_rewrite()
    fig_finetune()
