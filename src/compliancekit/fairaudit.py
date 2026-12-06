"""fairaudit - group fairness audit for automated decisions.

Reads a CSV of decisions (one row per case) and reports, per group, the
selection rate and - when true outcomes are available - true and false positive
rates, together with the standard disparity measures: demographic parity
difference, disparate impact ratio (checked against the four-fifths rule of
thumb), equal opportunity difference and equalized odds difference.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import Dict, Iterable, List, Optional

POSITIVE = {"1", "1.0", "true", "yes", "y", "approved", "positive"}


def _is_pos(value, positive: Optional[str]) -> bool:
    v = str(value).strip().lower()
    return v == positive.strip().lower() if positive is not None else v in POSITIVE


def _rate(num: int, den: int) -> Optional[float]:
    return num / den if den else None


def audit(rows: Iterable[Dict], group: str, pred: str, label: Optional[str] = None,
          positive: Optional[str] = None, threshold: float = 0.8) -> Dict:
    """Compute per-group rates and disparity measures.

    ``positive`` is the value that counts as the favourable decision/outcome;
    by default 1/true/yes/approved are recognised.
    """
    stats: Dict[str, Dict[str, int]] = {}
    for row in rows:
        g = str(row[group]).strip()
        s = stats.setdefault(g, {"n": 0, "selected": 0, "tp": 0, "fp": 0, "pos": 0, "neg": 0})
        yhat = _is_pos(row[pred], positive)
        s["n"] += 1
        s["selected"] += yhat
        if label:
            if _is_pos(row[label], positive):
                s["pos"] += 1
                s["tp"] += yhat
            else:
                s["neg"] += 1
                s["fp"] += yhat
    if len(stats) < 2:
        raise ValueError("need at least two groups to compare")

    groups = {}
    for g, s in sorted(stats.items()):
        entry = {"n": s["n"], "selection_rate": _rate(s["selected"], s["n"])}
        if label:
            entry["true_positive_rate"] = _rate(s["tp"], s["pos"])
            entry["false_positive_rate"] = _rate(s["fp"], s["neg"])
        groups[g] = entry

    def spread(key):
        vals = [e[key] for e in groups.values() if e.get(key) is not None]
        return max(vals) - min(vals) if len(vals) >= 2 else None

    sel = {g: e["selection_rate"] for g, e in groups.items()}
    hi, lo = max(sel, key=sel.get), min(sel, key=sel.get)
    ratio = sel[lo] / sel[hi] if sel[hi] > 0 else None
    summary = {
        "demographic_parity_difference": spread("selection_rate"),
        "disparate_impact_ratio": ratio,
        "most_selected_group": hi,
        "least_selected_group": lo,
        "threshold": threshold,
        "passes_threshold": None if ratio is None else ratio >= threshold,
    }
    if label:
        tpr, fpr = spread("true_positive_rate"), spread("false_positive_rate")
        summary["equal_opportunity_difference"] = tpr
        summary["equalized_odds_difference"] = (
            None if tpr is None or fpr is None else max(tpr, fpr))
    return {"group_column": group, "decision_column": pred, "label_column": label,
            "records": sum(s["n"] for s in stats.values()),
            "groups": groups, "summary": summary}


def _fmt(v) -> str:
    return "n/a" if v is None else f"{v:.3f}"


def render_markdown(report: Dict) -> str:
    has_label = report["label_column"] is not None
    s = report["summary"]
    head = "| Group | Cases | Selection rate |" + (" TPR | FPR |" if has_label else "")
    sep = "|---|---:|---:|" + ("---:|---:|" if has_label else "")
    lines = [f"### Fairness audit by `{report['group_column']}`", "",
             f"Decision column `{report['decision_column']}`, {report['records']} cases.", "",
             head, sep]
    for g, e in report["groups"].items():
        row = f"| {g} | {e['n']} | {_fmt(e['selection_rate'])} |"
        if has_label:
            row += f" {_fmt(e['true_positive_rate'])} | {_fmt(e['false_positive_rate'])} |"
        lines.append(row)
    verdict = {True: "PASS", False: "FAIL", None: "n/a"}[s["passes_threshold"]]
    lines += ["", "| Measure | Value |", "|---|---:|",
              f"| Demographic parity difference | {_fmt(s['demographic_parity_difference'])} |",
              f"| Disparate impact ratio ({s['least_selected_group']} vs "
              f"{s['most_selected_group']}) | {_fmt(s['disparate_impact_ratio'])} |"]
    if has_label:
        lines += [f"| Equal opportunity difference | {_fmt(s['equal_opportunity_difference'])} |",
                  f"| Equalized odds difference | {_fmt(s['equalized_odds_difference'])} |"]
    lines += ["", f"Disparate impact ratio against threshold {s['threshold']:g}: **{verdict}**"]
    return "\n".join(lines)


def read_rows(path: str, columns: List[str]) -> List[Dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"columns not found in {path}: {missing}")
        return list(reader)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="fairaudit", description=__doc__.split("\n\n")[0])
    p.add_argument("--data", required=True, help="CSV with one row per decision")
    p.add_argument("--group", required=True, help="column holding the group (e.g. region)")
    p.add_argument("--pred", required=True, help="column holding the model decision")
    p.add_argument("--label", help="column holding the true outcome (optional)")
    p.add_argument("--positive", help="value meaning the favourable outcome (default: 1/true/yes)")
    p.add_argument("--threshold", type=float, default=0.8,
                   help="minimum acceptable disparate impact ratio (default 0.8)")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p.add_argument("--out", help="write the report to a file")
    p.add_argument("--fail", action="store_true",
                   help="exit with status 1 when the threshold is not met (for CI gates)")
    args = p.parse_args(argv)
    try:
        cols = [args.group, args.pred] + ([args.label] if args.label else [])
        report = audit(read_rows(args.data, cols), args.group, args.pred, args.label,
                       args.positive, args.threshold)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(report, indent=2) if args.format == "json" else render_markdown(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"report written to {args.out}")
    else:
        print(text)
    return 1 if args.fail and report["summary"]["passes_threshold"] is False else 0


if __name__ == "__main__":
    raise SystemExit(main())
