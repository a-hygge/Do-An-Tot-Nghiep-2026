"""Vẽ các biểu đồ kết quả đánh giá cho báo cáo từ backend/eval/results/*.json."""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

RESULTS = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)

for name in ("arial.ttf", "arialbd.ttf", "ariali.ttf"):
    font_manager.fontManager.addfont(f"C:/Windows/Fonts/{name}")
plt.rcParams.update({
    "font.family": "Arial", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#7E9E93", "axes.labelcolor": "#24443B", "xtick.color": "#24443B", "ytick.color": "#24443B",
    "text.color": "#24443B",
})
PRIMARY, LOTUS, TINT, MUTED, DARK = "#3F8F7A", "#EF8FA5", "#A8D5C6", "#7E9E93", "#2F7D68"

retr = json.loads((RESULTS / "retrieval.json").read_text(encoding="utf-8"))
rag = json.loads((RESULTS / "rag_vs_norag.json").read_text(encoding="utf-8"))
lat = json.loads((RESULTS / "latency.json").read_text(encoding="utf-8"))


def label_bars(ax, bars, fmt="{:.2f}", dy=0.01):
    for bar in bars:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + dy, fmt.format(bar.get_height()),
                ha="center", va="bottom", fontsize=8)


# 1. Recall@k
fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=220)
groups = [("all", "Tất cả (n=100)"), ("Culture", "Culture (n=49)"), ("Law", "Law (n=30)"), ("History", "History (n=21)")]
ks = [("recall@1", "Recall@1", PRIMARY), ("recall@3", "Recall@3", TINT), ("recall@5", "Recall@5", LOTUS)]
width = 0.26
for i, (key, name, color) in enumerate(ks):
    values = [retr["retrieval"][g][key] for g, _ in groups]
    bars = ax.bar([x + (i - 1) * width for x in range(len(groups))], values, width, label=name, color=color)
    label_bars(ax, bars)
ax.set_xticks(range(len(groups)), [name for _, name in groups])
ax.set_ylim(0.6, 1.08)
ax.set_ylabel("Tỉ lệ tìm đúng")
ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.16))
fig.tight_layout()
fig.savefig(OUT / "fig_retrieval.png")
plt.close(fig)

# 2. Ngưỡng điểm: phân bố điểm top-1 và đường cong hit rate / nhận nhầm
dist = retr["distributions"]
rows = [
    ("in_kb_top1_correct", "Trong KB, top-1 đúng (91)", PRIMARY),
    ("in_kb_top1_wrong", "Trong KB, top-1 sai (9)", DARK),
    ("out_off_topic_top1", "Ngoài KB, lạc đề (15)", LOTUS),
    ("out_vietnam_top1", "Ngoài KB, về Việt Nam (15)", "#C0566F"),
]
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.6, 3.1), dpi=220, gridspec_kw={"width_ratios": [1.1, 1]})
for i, (key, name, color) in enumerate(rows):
    d = dist[key]
    y = len(rows) - 1 - i
    ax1.plot([d["min"], d["max"]], [y, y], color=color, lw=1.2)
    ax1.plot([d["p10"], d["p90"]], [y, y], color=color, lw=6, solid_capstyle="butt")
    ax1.plot([d["p50"]], [y], "o", color="white", ms=4, mec=color)
ax1.set_yticks(range(len(rows)), [r[1] for r in reversed(rows)], fontsize=7.5)
ax1.axvline(0.60, color=MUTED, ls="--", lw=1)
ax1.axvline(0.68, color="#C0566F", ls="-", lw=1.4)
ax1.text(0.595, len(rows) - 0.35, "0,60 cũ", ha="right", fontsize=7.5, color=MUTED)
ax1.text(0.685, len(rows) - 0.35, "0,68 mới", ha="left", fontsize=7.5, color="#C0566F")
ax1.set_ylim(-0.5, len(rows))
ax1.set_xlabel("Điểm tương đồng top-1")
ax1.set_title("Phân bố điểm (min–max, p10–p90, trung vị)", fontsize=8.5)

sweep = retr["sweep_table"]["all_out"]
ts = [p["threshold"] for p in sweep]
ax2.plot(ts, [p["hit_rate"] for p in sweep], "-o", color=PRIMARY, ms=3.5, label="Tìm đúng nguồn (trong KB)")
ax2.plot(ts, [p["false_accept_rate"] for p in sweep], "-o", color="#C0566F", ms=3.5, label="Nhận nhầm (ngoài KB)")
ax2.axvline(0.68, color="#C0566F", lw=1, alpha=0.6)
ax2.set_xlabel("Ngưỡng điểm")
ax2.set_ylabel("Tỉ lệ")
ax2.set_ylim(-0.03, 1.05)
ax2.legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.24))
ax2.set_title("Tìm đúng so với nhận nhầm theo ngưỡng", fontsize=8.5)
fig.tight_layout()
fig.savefig(OUT / "fig_threshold.png")
plt.close(fig)

# 3. RAG so với không RAG
fig, ax = plt.subplots(figsize=(6.2, 2.9), dpi=220)
cats = [("overall", "Tất cả (100)"), ("Culture", "Culture (49)"), ("History", "History (21)"), ("Law", "Law (30)")]
no = [rag["summary"]["overall"]["no_rag"]["đúng_%"]] + [rag["summary"]["by_category"][c]["no_rag"]["đúng_%"] for c, _ in cats[1:]]
yes = [rag["summary"]["overall"]["rag"]["đúng_%"]] + [rag["summary"]["by_category"][c]["rag"]["đúng_%"] for c, _ in cats[1:]]
w = 0.36
b1 = ax.bar([x - w / 2 for x in range(4)], no, w, label="Không dùng RAG", color=TINT)
b2 = ax.bar([x + w / 2 for x in range(4)], yes, w, label="Có RAG", color=PRIMARY)
label_bars(ax, b1, "{:.0f}%", 1.5)
label_bars(ax, b2, "{:.0f}%", 1.5)
ax.set_xticks(range(4), [n for _, n in cats])
ax.set_ylim(0, 118)
ax.set_ylabel("Câu trả lời đúng (%)")
ax.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.15))
fig.tight_layout()
fig.savefig(OUT / "fig_rag.png")
plt.close(fig)

# 4. Độ trễ
fig, ax = plt.subplots(figsize=(6.2, 2.9), dpi=220)
parts = [("without_rag", "Không tra cứu (12)"), ("with_rag", "Có tra cứu RAG (18)"), ("all", "Tất cả (30)")]
p50 = [lat["summary"][k]["client_ms"]["p50"] / 1000 for k, _ in parts]
p95 = [lat["summary"][k]["client_ms"]["p95"] / 1000 for k, _ in parts]
b1 = ax.bar([x - w / 2 for x in range(3)], p50, w, label="Trung vị (p50)", color=PRIMARY)
b2 = ax.bar([x + w / 2 for x in range(3)], p95, w, label="p95", color=LOTUS)
label_bars(ax, b1, "{:.2f} s", 0.04)
label_bars(ax, b2, "{:.2f} s", 0.04)
ax.axhline(0.7, color=MUTED, ls="--", lw=1, label="Khoảng chờ VAD 0,7 s")
ax.set_xticks(range(3), [n for _, n in parts])
ax.set_ylim(0, 3.2)
ax.set_ylabel("Từ lúc nói xong đến khi bot nói (s)")
ax.legend(frameon=False, ncol=3, loc="upper left", fontsize=8.5)
fig.tight_layout()
fig.savefig(OUT / "fig_latency.png")
plt.close(fig)
print("figures ok")
