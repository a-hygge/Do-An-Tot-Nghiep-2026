from dataclasses import dataclass


def recall_at_k(ranks: list[int | None], k: int) -> float:
    """`ranks[i]` là vị trí (từ 1) của id đúng trong kết quả; None nếu không có trong số đã lấy."""
    if not ranks:
        return 0.0
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)


def mrr(ranks: list[int | None]) -> float:
    """Mean Reciprocal Rank."""
    if not ranks:
        return 0.0
    return sum(1 / r for r in ranks if r) / len(ranks)


def percentile(values: list[float], p: float) -> float:
    """Phân vị p (0..100), nội suy tuyến tính giữa hai giá trị kề nhau."""
    if not values:
        raise ValueError("percentile of empty list")
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    pos = (len(xs) - 1) * p / 100
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


@dataclass(frozen=True)
class ThresholdPoint:
    threshold: float
    hit_rate: float  # trong kho: top-1 đúng id VÀ điểm >= ngưỡng (bot lấy được đúng nguồn)
    answered_rate: float  # trong kho: có kết quả >= ngưỡng (đúng hoặc sai)
    false_accept_rate: float  # ngoài kho: có kết quả >= ngưỡng (trả về nhầm)


def threshold_sweep(
    in_kb: list[tuple[bool, float]], out_kb: list[float], thresholds: list[float]
) -> list[ThresholdPoint]:
    """`in_kb`: (top-1 đúng id?, điểm top-1) cho mỗi câu trong kho; `out_kb`: điểm top-1 mỗi câu ngoài kho."""
    points = []
    for t in thresholds:
        hit = sum(1 for correct, score in in_kb if correct and score >= t) / len(in_kb) if in_kb else 0.0
        answered = sum(1 for _, score in in_kb if score >= t) / len(in_kb) if in_kb else 0.0
        false_accept = sum(1 for score in out_kb if score >= t) / len(out_kb) if out_kb else 0.0
        points.append(ThresholdPoint(t, hit, answered, false_accept))
    return points


def best_threshold(points: list[ThresholdPoint], max_false_accept: float = 0.1) -> ThresholdPoint:
    """Ngưỡng có `hit_rate` cao nhất mà `false_accept_rate` <= `max_false_accept`; hoà thì chọn ngưỡng thấp hơn.
    Không ngưỡng nào thoả thì lấy ngưỡng có `false_accept_rate` thấp nhất (hoà thì ngưỡng thấp hơn)."""
    allowed = [p for p in points if p.false_accept_rate <= max_false_accept]
    if allowed:
        return min(allowed, key=lambda p: (-p.hit_rate, p.threshold))
    return min(points, key=lambda p: (p.false_accept_rate, p.threshold))
