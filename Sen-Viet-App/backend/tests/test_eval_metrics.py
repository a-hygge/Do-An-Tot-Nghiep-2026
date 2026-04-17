import pytest

from eval.metrics import ThresholdPoint, best_threshold, mrr, percentile, recall_at_k, threshold_sweep


def test_recall_and_mrr():
    ranks = [1, 3, None, 5, 2]
    assert recall_at_k(ranks, 1) == pytest.approx(0.2)
    assert recall_at_k(ranks, 5) == pytest.approx(0.8)
    assert mrr(ranks) == pytest.approx((1 + 1 / 3 + 1 / 5 + 1 / 2) / 5)
    assert recall_at_k([], 5) == 0.0
    assert mrr([]) == 0.0


def test_percentile_interpolates():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([1, 2, 3, 4, 5], 95) == pytest.approx(4.8)
    assert percentile([7], 95) == 7
    assert percentile([5, 1, 3], 0) == 1
    assert percentile([5, 1, 3], 100) == 5
    with pytest.raises(ValueError):
        percentile([], 50)


IN_KB = [(True, 0.9), (True, 0.8), (False, 0.7), (True, 0.55)]
OUT_KB = [0.5, 0.65, 0.3, 0.2]


def test_threshold_sweep_counts_each_rate():
    points = {p.threshold: p for p in threshold_sweep(IN_KB, OUT_KB, [0.5, 0.6, 0.7, 0.8])}
    assert points[0.5] == ThresholdPoint(0.5, hit_rate=0.75, answered_rate=1.0, false_accept_rate=0.5)
    assert points[0.6] == ThresholdPoint(0.6, hit_rate=0.5, answered_rate=0.75, false_accept_rate=0.25)
    assert points[0.7] == ThresholdPoint(0.7, hit_rate=0.5, answered_rate=0.75, false_accept_rate=0.0)
    assert points[0.8] == ThresholdPoint(0.8, hit_rate=0.5, answered_rate=0.5, false_accept_rate=0.0)


def test_best_threshold_maximizes_hits_under_the_false_accept_limit():
    points = threshold_sweep(IN_KB, OUT_KB, [0.5, 0.6, 0.7, 0.8])
    assert best_threshold(points, max_false_accept=0.1).threshold == 0.7   # hoà hit_rate thì chọn ngưỡng thấp hơn
    assert best_threshold(points, max_false_accept=0.3).threshold == 0.6
    assert best_threshold(points, max_false_accept=0.6).threshold == 0.5


def test_best_threshold_falls_back_to_lowest_false_accept_when_none_qualifies():
    points = threshold_sweep(IN_KB, [0.95, 0.96], [0.5, 0.9, 0.97])
    assert best_threshold(points, max_false_accept=0.0).threshold == 0.97
