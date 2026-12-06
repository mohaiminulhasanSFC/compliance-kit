"""modelcard - governance documentation for AI decision systems.

Builds a Markdown model card from a JSON specification and checks the
specification for documentation gaps. Sections follow the four functions of
the NIST AI Risk Management Framework 1.0 (Govern, Map, Measure, Manage).

This tool organises documentation; it is not an official NIST product and does
not certify compliance with any law, regulation or standard.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Dict, List, Optional, Tuple

from .fairaudit import render_markdown as render_fairness

# section -> [(field, question the field answers, required?)]
SCHEMA: Dict[str, List[Tuple[str, str, bool]]] = {
    "model": [
        ("name", "Model name", True),
        ("version", "Version", True),
        ("owner", "Team or person who owns the model", True),
        ("date", "Date of this card", True),
        ("type", "Model type / algorithm", True),
        ("description", "What the model does, in one paragraph", True),
    ],
    "govern": [
        ("accountable_owner", "Who is accountable for the model's outcomes?", True),
        ("risk_tier", "Internal risk classification (e.g. low / medium / high)", True),
        ("applicable_policies", "Policies, laws or regulations that apply", True),
        ("review_cadence", "How often is the model reviewed, and by whom?", True),
        ("approval_record", "Who approved deployment, and when?", False),
    ],
    "map": [
        ("intended_use", "Decisions the model supports and its intended users", True),
        ("out_of_scope_uses", "Uses the model must not be put to", True),
        ("affected_stakeholders", "People and groups affected by its decisions", True),
        ("data_sources", "Where training and evaluation data come from", True),
        ("privacy_considerations", "Personal or sensitive data involved and protections applied", True),
        ("third_party_components", "External models, data or services relied on", False),
    ],
    "measure": [
        ("performance_metrics", "Evaluation metrics and their values", True),
        ("evaluation_data", "Data the metrics were measured on", True),
        ("fairness_assessment", "How fairness across groups was assessed and the result", True),
        ("explainability_method", "How individual decisions can be explained", True),
        ("known_limitations", "Known failure modes and limitations", True),
        ("security_testing", "Robustness or adversarial testing performed", False),
    ],
    "manage": [
        ("human_oversight", "When and how a human reviews or overrides decisions", True),
        ("monitoring_plan", "What is monitored in production (drift, performance) and thresholds", True),
        ("incident_response", "What happens when the model misbehaves; who is contacted", True),
        ("retirement_criteria", "Conditions for retraining, rollback or retirement", True),
        ("change_log", "Notable changes since the previous version", False),
    ],
}

TITLES = {
    "model": "Model overview",
    "govern": "Govern - accountability and policy",
    "map": "Map - context, purpose and data",
    "measure": "Measure - performance, fairness and transparency",
    "manage": "Manage - oversight, monitoring and response",
}


def template() -> Dict:
    """An empty specification with every field present."""
    return {sec: {f: ({} if f == "performance_metrics" else "") for f, _, _ in fields}
            for sec, fields in SCHEMA.items()}


def _empty(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, dict)):
        return len(value) == 0
    return False


def check(spec: Dict) -> Dict:
    """List missing required/optional fields and a completeness percentage."""
    missing_required, missing_optional, total_required = [], [], 0
    for sec, fields in SCHEMA.items():
        for name, question, required in fields:
            total_required += required
            if _empty(spec.get(sec, {}).get(name)):
                (missing_required if required else missing_optional).append(
                    {"field": f"{sec}.{name}", "question": question})
    done = total_required - len(missing_required)
    return {"complete": not missing_required,
            "completeness_percent": round(100 * done / total_required, 1),
            "missing_required": missing_required,
            "missing_optional": missing_optional}


def _render_value(value) -> str:
    if isinstance(value, dict):
        rows = ["| Item | Value |", "|---|---|"] + [f"| {k} | {v} |" for k, v in value.items()]
        return "\n".join(rows)
    if isinstance(value, list):
        return "\n".join(f"- {v}" for v in value)
    return str(value).strip()


def build(spec: Dict, fairness: Optional[Dict] = None) -> str:
    """Render the Markdown model card. ``fairness`` is a fairaudit JSON report."""
    gaps = check(spec)
    model = spec.get("model", {})
    title = model.get("name") or "Untitled model"
    out = [f"# Model card: {title}", ""]
    meta = [f"**{label}:** {model[key]}" for key, label in
            (("version", "Version"), ("owner", "Owner"), ("date", "Date"), ("type", "Type"))
            if not _empty(model.get(key))]
    if meta:
        out += ["  \n".join(meta), ""]
    out += [f"Documentation completeness: **{gaps['completeness_percent']}%** of required fields.",
            ""]
    for sec, fields in SCHEMA.items():
        out += [f"## {TITLES[sec]}", ""]
        for name, question, required in fields:
            if sec == "model" and name != "description":
                continue
            value = spec.get(sec, {}).get(name)
            if _empty(value):
                if not required:
                    continue
                body = "_Not documented._"
            else:
                body = _render_value(value)
            out += [f"**{question}**", "", body, ""]
        if sec == "measure" and fairness:
            out += [render_fairness(fairness), ""]
    if gaps["missing_required"]:
        out += ["## Open documentation gaps", ""]
        out += [f"- `{g['field']}`: {g['question']}" for g in gaps["missing_required"]]
        out.append("")
    out += ["---", "",
            "_Structure follows the Govern, Map, Measure and Manage functions of the NIST AI "
            "Risk Management Framework 1.0. This card is documentation, not a certification "
            "of compliance._"]
    return "\n".join(out) + "\n"


def _load(path: str) -> Dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="modelcard", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init", help="write an empty specification to fill in")
    i.add_argument("spec")
    c = sub.add_parser("check", help="report documentation gaps (exit 1 if any required)")
    c.add_argument("spec")
    b = sub.add_parser("build", help="render the Markdown model card")
    b.add_argument("spec")
    b.add_argument("--fairness", help="fairaudit JSON report to embed")
    b.add_argument("-o", "--out", default="MODEL_CARD.md")
    args = p.parse_args(argv)
    try:
        if args.cmd == "init":
            with open(args.spec, "x", encoding="utf-8") as fh:
                json.dump(template(), fh, indent=2)
            print(f"wrote template to {args.spec}")
            return 0
        spec = _load(args.spec)
        if args.cmd == "check":
            gaps = check(spec)
            print(f"completeness: {gaps['completeness_percent']}% of required fields")
            for g in gaps["missing_required"]:
                print(f"  MISSING  {g['field']}: {g['question']}")
            for g in gaps["missing_optional"]:
                print(f"  optional {g['field']}: {g['question']}")
            return 0 if gaps["complete"] else 1
        fairness = _load(args.fairness) if args.fairness else None
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(build(spec, fairness))
        print(f"model card written to {args.out}")
        return 0
    except FileExistsError:
        print(f"error: {args.spec} already exists", file=sys.stderr)
        return 2
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
