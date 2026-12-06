# compliance-kit

Governance paperwork for AI decision systems, generated from data instead of
written by hand: a group fairness audit and a model card structured around the
NIST AI Risk Management Framework.

Two command-line tools and a Python API. No dependencies beyond Python.

| Tool | What it does |
|---|---|
| `fairaudit` | Per-group selection, true-positive and false-positive rates with the standard disparity measures; can fail a CI pipeline when a threshold is missed |
| `modelcard` | Builds a Markdown model card from a JSON specification and lists documentation gaps, organised by Govern / Map / Measure / Manage |

## Install

```
pip install git+https://github.com/mohaiminulhasanSFC/compliance-kit
```

## fairaudit

```
fairaudit --data examples/decisions.csv --group region --pred approved --label repaid --fail
```

| Group | Cases | Selection rate | TPR | FPR |
|---|---:|---:|---:|---:|
| north | 134 | 0.612 | 0.766 | 0.250 |
| south | 133 | 0.451 | 0.641 | 0.024 |
| west | 133 | 0.571 | 0.767 | 0.163 |

| Measure | Value |
|---|---:|
| Demographic parity difference | 0.161 |
| Disparate impact ratio (south vs north) | 0.737 |
| Equal opportunity difference | 0.125 |
| Equalized odds difference | 0.226 |

Disparate impact ratio against threshold 0.8: **FAIL**

- `--label` is optional; without it only selection rates are compared.
- `--positive grant` sets which value means the favourable outcome.
- `--fail` returns exit status 1 when the ratio is below `--threshold`, so the
  audit can gate a release.
- `--format json --out fairness.json` saves a report that `modelcard` can embed.

(`examples/decisions.csv` is synthetic.)

## modelcard

```
modelcard init spec.json          # empty specification to fill in
modelcard check spec.json         # lists what is still undocumented; exit 1 if required fields are missing
modelcard build spec.json --fairness fairness.json -o MODEL_CARD.md
```

The specification asks 24 required questions in five sections, for example:

- **Govern**: who is accountable, risk tier, applicable policies, review cadence
- **Map**: intended use, out-of-scope uses, affected stakeholders, data sources, privacy
- **Measure**: metrics, evaluation data, fairness assessment, explainability, limitations
- **Manage**: human oversight, monitoring plan, incident response, retirement criteria

Undocumented required fields appear in the card as "Not documented" and in an
"Open documentation gaps" list, so a missing answer is visible instead of
silently absent.

## Scope

The model card layout follows the four functions of the NIST AI Risk
Management Framework 1.0. This project is not a NIST product, and neither tool
certifies compliance with any law, regulation or standard. The 0.8 default
threshold is the "four-fifths" rule of thumb; whether a disparity is acceptable
in a given setting is a legal and organisational judgement.

## Research context

Part of the author's research on compliance-focused analytical frameworks for
cloud-based enterprise decision systems: transparency, accountability and
human oversight in AI-assisted business operations. Explanations for the
"explainability" section can be produced with [xai-lens](https://github.com/mohaiminulhasanSFC/xai-lens);
monitoring evidence with [resilience-monitor](https://github.com/mohaiminulhasanSFC/resilience-monitor).

## Development

```
pip install -e . pytest
pytest
```

MIT License.
