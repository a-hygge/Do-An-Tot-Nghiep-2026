"""Đo chất lượng truy hồi (Recall@1/3/5, MRR), phân bố điểm top-1 và quét ngưỡng.

Cần Qdrant local chạy (docker compose -f docker-compose.dev.yml up -d qdrant) với collection vietcue_qa_v1.
Chạy (từ backend): PYTHONUTF8=1 .venv/Scripts/python -m eval.eval_retrieval
Ghi eval/results/retrieval.json và in bảng markdown.
"""
import asyncio
import json
from collections import defaultdict

from qdrant_client import AsyncQdrantClient

from app.embedding import GeminiEmbedder, query_text
from eval.common import DATA_DIR, RESULTS_DIR, gemini_client
from eval.metrics import best_threshold, mrr, percentile, recall_at_k, threshold_sweep

QDRANT_URL = "http://localhost:6333"
COLLECTION = "vietcue_qa_v1"
EMBED_MODEL = "gemini-embedding-2"
EMBED_DIM = 768
TOP_K = 5
BATCH = 20
CURRENT_THRESHOLD = 0.6
GRID = [round(0.40 + 0.01 * i, 2) for i in range(51)]  # 0,40 .. 0,90
TABLE_GRID = [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.68, 0.70, 0.75, 0.80, 0.85]


async def top_hits(qdrant: AsyncQdrantClient, embedder: GeminiEmbedder, queries: list[str]) -> list[list[tuple[int, float]]]:
    """Với mỗi câu: danh sách (id, điểm) top-5, KHÔNG áp ngưỡng."""
    results: list[list[tuple[int, float]]] = []
    for start in range(0, len(queries), BATCH):
        vectors = await embedder.embed([query_text(q) for q in queries[start : start + BATCH]])
        for vector in vectors:
            response = await qdrant.query_points(
                collection_name=COLLECTION, query=vector, limit=TOP_K, with_payload=False
            )
            results.append([(int(p.id), float(p.score)) for p in response.points])
    return results


def rank_of(gold: int, hits: list[tuple[int, float]]) -> int | None:
    for position, (point_id, _) in enumerate(hits, start=1):
        if point_id == gold:
            return position
    return None


def describe(values: list[float]) -> dict:
    if not values:
        return {}
    return {
        "n": len(values),
        "min": round(min(values), 3),
        "p10": round(percentile(values, 10), 3),
        "p50": round(percentile(values, 50), 3),
        "p90": round(percentile(values, 90), 3),
        "max": round(max(values), 3),
    }


async def main() -> None:
    paraphrases = json.loads((DATA_DIR / "paraphrases.json").read_text(encoding="utf-8"))
    out_of_kb = json.loads((DATA_DIR / "out_of_kb.json").read_text(encoding="utf-8"))
    off_topic, vietnam = out_of_kb["off_topic"], out_of_kb["vietnam_outside_kb"]

    embedder = GeminiEmbedder(gemini_client(), EMBED_MODEL, EMBED_DIM)
    qdrant = AsyncQdrantClient(url=QDRANT_URL)
    count = (await qdrant.get_collection(COLLECTION)).points_count
    print(f"collection {COLLECTION}: {count} điểm")

    in_hits = await top_hits(qdrant, embedder, [r["paraphrase"] for r in paraphrases])
    off_hits = await top_hits(qdrant, embedder, off_topic)
    vn_hits = await top_hits(qdrant, embedder, vietnam)

    ranks = [rank_of(r["id"], h) for r, h in zip(paraphrases, in_hits)]
    by_category: dict[str, list[int | None]] = defaultdict(list)
    for r, rank in zip(paraphrases, ranks):
        by_category[r["category"]].append(rank)

    def row(rank_list: list[int | None]) -> dict:
        return {
            "n": len(rank_list),
            "recall@1": round(recall_at_k(rank_list, 1), 3),
            "recall@3": round(recall_at_k(rank_list, 3), 3),
            "recall@5": round(recall_at_k(rank_list, 5), 3),
            "mrr": round(mrr(rank_list), 3),
        }

    retrieval = {"all": row(ranks), **{c: row(v) for c, v in sorted(by_category.items())}}

    in_kb = [(rank == 1, hits[0][1]) for rank, hits in zip(ranks, in_hits)]
    off_scores = [h[0][1] for h in off_hits]
    vn_scores = [h[0][1] for h in vn_hits]
    all_out = off_scores + vn_scores

    sweep_all = threshold_sweep(in_kb, all_out, GRID)
    sweep_off = threshold_sweep(in_kb, off_scores, GRID)
    sweep_vn = threshold_sweep(in_kb, vn_scores, GRID)
    best = {
        f"fa<={limit}": {
            "all_out": best_threshold(sweep_all, limit).__dict__,
            "off_topic": best_threshold(sweep_off, limit).__dict__,
        }
        for limit in (0.05, 0.10, 0.20)
    }

    distributions = {
        "in_kb_top1_correct": describe([s for (ok, s) in in_kb if ok]),
        "in_kb_top1_wrong": describe([s for (ok, s) in in_kb if not ok]),
        "out_off_topic_top1": describe(off_scores),
        "out_vietnam_top1": describe(vn_scores),
    }
    misses = [
        {"id": r["id"], "category": r["category"], "paraphrase": r["paraphrase"], "rank": rank, "top1": hits[0]}
        for r, rank, hits in zip(paraphrases, ranks, in_hits)
        if rank != 1
    ]

    result = {
        "retrieval": retrieval,
        "distributions": distributions,
        "sweep_table": {
            "all_out": [p.__dict__ for p in sweep_all if p.threshold in TABLE_GRID],
            "off_topic_only": [p.__dict__ for p in sweep_off if p.threshold in TABLE_GRID],
            "vietnam_only": [p.__dict__ for p in sweep_vn if p.threshold in TABLE_GRID],
        },
        "best_threshold": best,
        "current_threshold_point": next(p.__dict__ for p in sweep_all if p.threshold == CURRENT_THRESHOLD),
        "not_rank1": misses,
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "retrieval.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n## Truy hồi (100 câu diễn đạt lại)")
    print("| Nhóm | n | Recall@1 | Recall@3 | Recall@5 | MRR |\n|---|---|---|---|---|---|")
    for name, r in retrieval.items():
        print(f"| {name} | {r['n']} | {r['recall@1']:.2f} | {r['recall@3']:.2f} | {r['recall@5']:.2f} | {r['mrr']:.3f} |")
    print("\n## Phân bố điểm top-1")
    for name, d in distributions.items():
        print(f"- {name}: {d}")
    print("\n## Quét ngưỡng (ngoài kho = 30 câu)")
    print("| Ngưỡng | hit_rate | answered | FA tất cả | FA lạc đề | FA Việt Nam |\n|---|---|---|---|---|---|")
    for a, o, v in zip(
        [p for p in sweep_all if p.threshold in TABLE_GRID],
        [p for p in sweep_off if p.threshold in TABLE_GRID],
        [p for p in sweep_vn if p.threshold in TABLE_GRID],
    ):
        print(f"| {a.threshold:.2f} | {a.hit_rate:.2f} | {a.answered_rate:.2f} | {a.false_accept_rate:.2f} | {o.false_accept_rate:.2f} | {v.false_accept_rate:.2f} |")
    print("\n## Ngưỡng đề xuất")
    for name, b in best.items():
        print(f"- {name}: tất cả ngoài kho -> {b['all_out']}; lạc đề -> {b['off_topic']}")
    print(f"\n{len(misses)} câu không đứng hạng 1 (xem not_rank1 trong retrieval.json)")


if __name__ == "__main__":
    asyncio.run(main())
