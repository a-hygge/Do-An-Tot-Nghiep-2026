"""Hàm thuần cho đánh giá tìm kiếm web: tóm tắt từng cấu hình, so sánh hai cấu hình, kiểm tiêu chí đạt của spec
`docs/superpowers/specs/2026-12-06-web-search-fallback-design.md` (mục 5)."""
from eval.metrics import percentile

VERDICTS = ("ĐÚNG", "MỘT PHẦN", "SAI")
C1_MAX_WEB_RATE = 0.05  # kho đầy đủ: tìm web <= 5%
C2_MIN_NO_WEB_RATE = 0.90  # câu ngoài phạm vi: không tìm web >= 90%
C4_MAX_P95_MS = 4000.0  # p95 tới âm thanh đầu của các lượt có dùng web (đường chữ)
EPS = 1e-9


def rate(flags: list[bool]) -> float:
    return sum(1 for f in flags if f) / len(flags) if flags else 0.0


def summarize_arm(rows: list[dict]) -> dict:
    """Mỗi dòng: verdict (hoặc None), web (bool), kb (bool), first_audio_ms (float | None)."""
    n = len(rows)
    counts = {v: sum(1 for r in rows if r.get("verdict") == v) for v in VERDICTS}
    latencies = [r["first_audio_ms"] for r in rows if r.get("first_audio_ms") is not None]
    web_latencies = [r["first_audio_ms"] for r in rows if r.get("web") and r.get("first_audio_ms") is not None]
    return {
        "n": n,
        **counts,
        "đúng_%": round(100 * counts["ĐÚNG"] / n, 1) if n else 0.0,
        "web_rate": round(rate([bool(r.get("web")) for r in rows]), 3),
        "kb_rate": round(rate([bool(r.get("kb")) for r in rows]), 3),
        "first_audio_p50_ms": round(percentile(latencies, 50), 1) if latencies else None,
        "first_audio_p95_ms": round(percentile(latencies, 95), 1) if latencies else None,
        "web_turns": len(web_latencies),
        "web_first_audio_p95_ms": round(percentile(web_latencies, 95), 1) if web_latencies else None,
    }


def kb_empty_rate(rows: list[dict]) -> float:
    """Trong các lượt có gọi kho: tỉ lệ lần gọi đầu trả rỗng (dưới ngưỡng)."""
    called = [r for r in rows if r.get("kb")]
    return rate([r.get("kb_hits_first") == 0 for r in called])


def neighbor_wrong(rows: list[dict]) -> int:
    """Số lượt kho trả về kết quả (không rỗng, nên web không được kích hoạt) mà câu trả lời không ĐÚNG."""
    return sum(
        1
        for r in rows
        if r.get("kb") and (r.get("kb_hits_first") or 0) > 0 and r.get("verdict") in ("MỘT PHẦN", "SAI")
    )


def compare_arms(base: list[dict], other: list[dict]) -> dict:
    """So `other` với `base` theo id: `fixed` = base không ĐÚNG mà other ĐÚNG; `broken` = ngược lại."""
    by_id = {r["id"]: r for r in base}
    fixed = sum(1 for r in other if by_id[r["id"]]["verdict"] != "ĐÚNG" and r["verdict"] == "ĐÚNG")
    broken = sum(1 for r in other if by_id[r["id"]]["verdict"] == "ĐÚNG" and r["verdict"] != "ĐÚNG")
    return {"fixed": fixed, "broken": broken}


def check_criteria(
    *,
    fullkb_web_rate: float,
    scope_web_rate: float,
    kb_web_correct_pct: float,
    kb_only_correct_pct: float,
    web_p95_ms: float | None,
) -> dict[str, dict]:
    return {
        "C1": {"value": fullkb_web_rate, "limit": "<= 0.05", "pass": fullkb_web_rate <= C1_MAX_WEB_RATE + EPS},
        "C2": {
            "value": round(1 - scope_web_rate, 3),
            "limit": ">= 0.90",
            "pass": (1 - scope_web_rate) >= C2_MIN_NO_WEB_RATE - EPS,
        },
        "C3": {
            "value": [kb_web_correct_pct, kb_only_correct_pct],
            "limit": "kho+web >= chỉ kho",
            "pass": kb_web_correct_pct >= kb_only_correct_pct,
        },
        "C4": {
            "value": web_p95_ms,
            "limit": "<= 4000 ms",
            "pass": web_p95_ms is not None and web_p95_ms <= C4_MAX_P95_MS,
        },
    }
