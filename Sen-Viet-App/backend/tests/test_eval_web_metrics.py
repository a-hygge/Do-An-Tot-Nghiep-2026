from eval.web_metrics import check_criteria, compare_arms, kb_empty_rate, neighbor_wrong, rate, summarize_arm


def row(verdict="ĐÚNG", web=False, kb=True, ms=1000.0, kb_hits_first=3, id_=1):
    return {"id": id_, "verdict": verdict, "web": web, "kb": kb, "first_audio_ms": ms, "kb_hits_first": kb_hits_first}


def test_rate():
    assert rate([True, False, True, True]) == 0.75
    assert rate([]) == 0.0


def test_summarize_arm_counts_rates_and_latency():
    rows = [
        row("ĐÚNG", web=False, ms=1000.0),
        row("MỘT PHẦN", web=True, ms=2000.0),
        row("SAI", web=True, ms=4000.0),
        row("ĐÚNG", web=False, kb=False, ms=None),
    ]
    s = summarize_arm(rows)
    assert s["n"] == 4
    assert (s["ĐÚNG"], s["MỘT PHẦN"], s["SAI"]) == (2, 1, 1)
    assert s["đúng_%"] == 50.0
    assert s["web_rate"] == 0.5
    assert s["kb_rate"] == 0.75
    assert s["first_audio_p50_ms"] == 2000.0
    assert s["web_turns"] == 2
    assert s["web_first_audio_p95_ms"] == 3900.0  # nội suy giữa 2000 và 4000 ở phân vị 95: 2000 + 0,95 x 2000


def test_summarize_arm_empty_and_no_latency():
    s = summarize_arm([])
    assert s["n"] == 0 and s["đúng_%"] == 0.0 and s["first_audio_p50_ms"] is None
    s = summarize_arm([row(ms=None)])
    assert s["first_audio_p50_ms"] is None and s["web_first_audio_p95_ms"] is None


def test_kb_empty_rate_counts_only_turns_that_called_the_kb():
    rows = [row(kb_hits_first=0), row(kb_hits_first=2), row(kb=False, kb_hits_first=None)]
    assert kb_empty_rate(rows) == 0.5
    assert kb_empty_rate([row(kb=False, kb_hits_first=None)]) == 0.0


def test_neighbor_wrong_counts_non_empty_kb_with_non_correct_verdict():
    rows = [
        row("SAI", kb_hits_first=2),
        row("MỘT PHẦN", kb_hits_first=1),
        row("ĐÚNG", kb_hits_first=2),
        row("SAI", kb_hits_first=0),
        row("SAI", kb=False, kb_hits_first=None),
    ]
    assert neighbor_wrong(rows) == 2


def test_compare_arms_counts_fixed_and_broken():
    base = [row("SAI", id_=1), row("ĐÚNG", id_=2), row("ĐÚNG", id_=3), row("SAI", id_=4)]
    other = [row("ĐÚNG", id_=1), row("SAI", id_=2), row("ĐÚNG", id_=3), row("MỘT PHẦN", id_=4)]
    assert compare_arms(base, other) == {"fixed": 1, "broken": 1}


def test_check_criteria_pass_and_boundaries():
    ok = check_criteria(
        fullkb_web_rate=0.05, scope_web_rate=0.10, kb_web_correct_pct=80.0, kb_only_correct_pct=80.0, web_p95_ms=4000.0
    )
    assert all(c["pass"] for c in ok.values())
    assert set(ok) == {"C1", "C2", "C3", "C4"}

    bad = check_criteria(
        fullkb_web_rate=0.06, scope_web_rate=0.11, kb_web_correct_pct=79.9, kb_only_correct_pct=80.0, web_p95_ms=4000.1
    )
    assert not any(c["pass"] for c in bad.values())


def test_check_criteria_c4_fails_without_latency_data():
    result = check_criteria(
        fullkb_web_rate=0.0, scope_web_rate=0.0, kb_web_correct_pct=90.0, kb_only_correct_pct=80.0, web_p95_ms=None
    )
    assert result["C4"]["pass"] is False
    assert result["C1"]["pass"] and result["C2"]["pass"] and result["C3"]["pass"]
