"""Vẽ lại 3 biểu đồ đo đạc chương 5 (recall_k, rag_theo_nhom, do_tre).

Số liệu lấy từ Bảng tab:sys-recall, tab:sys-rag (đoạn văn theo nhóm) và
tab:sys-latency trong chapters/05_he_thong.tex. Nhãn tiếng Việt, dấu phẩy thập phân.
Chạy: python make_charts_ch5_senviet.py <thư_mục_ra>
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)

DARK = "#3F8F7A"
LIGHT = "#A8D5C6"
PINK = "#EF8FA5"
TEXT = "#24443B"
AXIS = "#7E9E93"

plt.rcParams.update({
    "font.family": "Arial",
    "font.size": 11,
    "text.color": TEXT,
    "axes.labelcolor": TEXT,
    "xtick.color": TEXT,
    "ytick.color": TEXT,
    "axes.edgecolor": AXIS,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def vn(x, nd):
    return f"{x:.{nd}f}".replace(".", ",")


def tick_fmt(nd):
    return FuncFormatter(lambda v, _: vn(v, nd))


def bars(ax, groups, series, width, labels_fmt):
    x = np.arange(len(groups))
    k = len(series)
    for i, (name, vals, color) in enumerate(series):
        pos = x + (i - (k - 1) / 2) * width
        bs = ax.bar(pos, vals, width, color=color, label=name)
        for b, v in zip(bs, vals):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), labels_fmt(v),
                    ha="center", va="bottom", fontsize=9, color=TEXT,
                    transform=ax.transData)
    ax.set_xticks(x)
    ax.set_xticklabels(groups)
    return x


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# 1. Recall@k (Bảng tab:sys-recall: 91/100, 99/100; Văn hóa 42/49, 48/49; Pháp luật 28/30)
fig, ax = plt.subplots(figsize=(7.0, 3.3))
groups = ["Tất cả (n=100)", "Văn hóa (n=49)", "Pháp luật (n=30)", "Lịch sử (n=21)"]
r1 = [0.91, 42 / 49, 28 / 30, 1.0]
r3 = [0.99, 48 / 49, 1.0, 1.0]
r5 = [1.0, 1.0, 1.0, 1.0]
bars(ax, groups, [("Recall@1", r1, DARK), ("Recall@3", r3, LIGHT), ("Recall@5", r5, PINK)],
     0.26, lambda v: vn(v, 2))
for t in ax.texts:
    t.set_y(t.get_position()[1] + 0.008)
ax.set_ylim(0.6, 1.08)
ax.set_yticks([0.6, 0.7, 0.8, 0.9, 1.0])
ax.yaxis.set_major_formatter(tick_fmt(1))
ax.set_ylabel("Tỉ lệ tìm đúng")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=3, frameon=False)
save(fig, "recall_k")

# 2. RAG theo nhóm (Văn hóa 33/49, Lịch sử 14/21, Pháp luật 24/30)
fig, ax = plt.subplots(figsize=(6.8, 3.2))
groups = ["Tất cả (100)", "Văn hóa (49)", "Lịch sử (21)", "Pháp luật (30)"]
no_rag = [71.0, 100 * 33 / 49, 100 * 14 / 21, 100 * 24 / 30]
rag = [100.0, 100.0, 100.0, 100.0]
bars(ax, groups, [("Không dùng RAG", no_rag, LIGHT), ("Có RAG", rag, DARK)],
     0.36, lambda v: f"{v:.0f}%")
for t in ax.texts:
    t.set_y(t.get_position()[1] + 1)
ax.set_ylim(0, 118)
ax.set_yticks(range(0, 101, 20))
ax.set_ylabel("Câu trả lời đúng (%)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=2, frameon=False)
save(fig, "rag_theo_nhom")

# 3. Độ trễ phía máy khách (Bảng tab:sys-latency, ms -> s)
fig, ax = plt.subplots(figsize=(6.8, 3.2))
groups = ["Không tra cứu (12)", "Có tra cứu RAG (18)", "Tất cả (30)"]
p50 = [0.861, 1.916, 1.732]
p95 = [1.025, 2.693, 2.556]
ax.axhline(0.7, ls="--", color=AXIS, lw=1.2, label="Khoảng chờ VAD 0,7 s", zorder=0)
bars(ax, groups, [("Trung vị (p50)", p50, DARK), ("p95", p95, PINK)],
     0.36, lambda v: vn(v, 2) + " s")
for t in ax.texts:
    t.set_y(t.get_position()[1] + 0.03)
ax.set_ylim(0, 3.0)
ax.set_yticks(np.arange(0, 3.01, 0.5))
ax.yaxis.set_major_formatter(tick_fmt(1))
ax.set_ylabel("Từ lúc nói xong đến khi trợ lý nói (s)", fontsize=10)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=3, frameon=False)
save(fig, "do_tre")
