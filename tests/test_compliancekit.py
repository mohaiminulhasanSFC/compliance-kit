import math

from compliancekit import audit, build, check, render_markdown, template


def _rows():
    # group A: 10 cases, 6 approved; group B: 10 cases, 3 approved
    rows = []
    for g, approved, repaid in [("A", 1, 1)] * 5 + [("A", 1, 0)] + [("A", 0, 1)] + [("A", 0, 0)] * 3:
        rows.append({"grp": g, "approved": str(approved), "repaid": str(repaid)})
    for g, approved, repaid in [("B", 1, 1)] * 3 + [("B", 0, 1)] * 3 + [("B", 0, 0)] * 4:
        rows.append({"grp": g, "approved": str(approved), "repaid": str(repaid)})
    return rows


def test_audit_numbers():
    r = audit(_rows(), "grp", "approved", "repaid")
    assert r["groups"]["A"]["selection_rate"] == 0.6
    assert r["groups"]["B"]["selection_rate"] == 0.3
    assert math.isclose(r["groups"]["A"]["true_positive_rate"], 5 / 6)
    assert math.isclose(r["groups"]["B"]["true_positive_rate"], 3 / 6)
    assert math.isclose(r["groups"]["A"]["false_positive_rate"], 1 / 4)
    assert r["groups"]["B"]["false_positive_rate"] == 0.0
    s = r["summary"]
    assert math.isclose(s["demographic_parity_difference"], 0.3)
    assert math.isclose(s["disparate_impact_ratio"], 0.5)
    assert s["passes_threshold"] is False
    assert math.isclose(s["equal_opportunity_difference"], 5 / 6 - 0.5)
    assert math.isclose(s["equalized_odds_difference"], 5 / 6 - 0.5)


def test_audit_without_labels_and_custom_positive():
    rows = [{"g": "x", "d": "grant"}, {"g": "x", "d": "deny"},
            {"g": "y", "d": "grant"}, {"g": "y", "d": "grant"}]
    r = audit(rows, "g", "d", positive="grant")
    assert r["summary"]["disparate_impact_ratio"] == 0.5
    assert "equal_opportunity_difference" not in r["summary"]
    assert "FAIL" in render_markdown(r)


def test_single_group_is_rejected():
    try:
        audit([{"g": "x", "d": "1"}], "g", "d")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_check_finds_gaps_and_build_lists_them():
    spec = template()
    gaps = check(spec)
    assert not gaps["complete"] and gaps["completeness_percent"] == 0.0
    spec["model"].update(name="Credit risk v3", version="3.0", owner="Risk analytics",
                         date="2026-12-01", type="logistic regression", description="Scores loans.")
    card = build(spec, fairness=audit(_rows(), "grp", "approved"))
    assert "# Model card: Credit risk v3" in card
    assert "Open documentation gaps" in card
    assert "Fairness audit by `grp`" in card
    for heading in ("Govern", "Map", "Measure", "Manage"):
        assert f"## {heading} - " in card


def test_complete_spec_passes():
    spec = template()
    for section in spec.values():
        for key in section:
            section[key] = {"auc": 0.9} if key == "performance_metrics" else "documented"
    assert check(spec)["complete"]
    assert "Open documentation gaps" not in build(spec)
