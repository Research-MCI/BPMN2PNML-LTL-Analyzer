# BPMN → PNML → LTL Analyzer

A unified Python library that takes a business process model all the way from a
**multi-format BPMN file** to **formal LTL verification**, in one coherent pipeline.

It bundles three previously separate backends into a single, dependency-light,
DB-free library:

| # | Module | Input | Output |
|---|--------|-------|--------|
| 1 | **Multi-format Parser** | `.bpmn` / `.xpdl` / `.vdx` | standardized **BPMN-JSON** |
| 2 | **Petri Net Converter** | BPMN-JSON | **PNML** (Petri Net Markup Language) |
| 3 | **LTL Analysis** | BPMN-JSON **and** PNML | deadlock/livelock verdicts + **cross-representation consistency** |

The headline feature is **dual analysis**: the same model is checked for
soundness on *both* representations (graph-based BPMN and Petri Net), and the two
verdicts are compared into a 4-quadrant confusion matrix — enabling
cross-representation consistency checking (formal checking).

---

## 📂 Project Structure

```
BPMN2PNML-LTL-Analyzer/
├── pyproject.toml
├── README.md
├── READMEpypi.md
├── LICENSE
├── examples/
│   └── usage_example.py
├── tests/
│   └── test_pipeline.py
└── src/
    ├── bpmn2pnml_ltl/            # 🎯 High-level public API (the umbrella package)
    │   ├── __init__.py
    │   └── pipeline.py           # parse → convert → analyze → cross_validate
    ├── bpmn_multiformat/         # Module 1 — multi-format parser core
    │   └── core/
    │       ├── parsers/          # new_bpmn / new_xpdl / new_vdx
    │       └── standardizer/     # standardized BPMN-JSON schema
    ├── bpmn_petrinet/            # Module 2 — BPMN → Petri Net converter core
    │   └── core/
    │       ├── parsers/          # BPMN-JSON → BPMNDiagram adapter
    │       ├── transformers/     # 11 transformation rules + engine
    │       ├── exporters/        # PNML exporter
    │       └── models/           # BPMN & Petri Net domain models
    └── bpmn_ltl/                 # Module 3 — LTL analysis core
        └── core/
            ├── parsers/          # PNML parser + BPMN-JSON parser
            ├── analyzers/        # PetriNet & BPMN LTL engines (4 rules each)
            ├── comparison/       # cross-validator + quadrant classifier
            └── models/           # analysis results, graph & net models
```

> Each module remains independently importable (`bpmn_multiformat`,
> `bpmn_petrinet`, `bpmn_ltl`), while `bpmn2pnml_ltl` orchestrates all three.

---

## 📦 Installation

```bash
pip install bpmn2pnml-ltl-analyzer
```

### Requirements
- Python 3.8+
- Runtime dependencies (installed automatically): `jsonschema`, `lxml`

No database, no web server, no cloud service — the library is pure computation.

---

## 🚀 Quick Start

### One-liner: run the whole pipeline

```python
import bpmn2pnml_ltl as bp

report = bp.run_pipeline("model.bpmn")

print(report["comparison"]["quadrant"])   # e.g. "bpmn_clean_pnml_clean"
print(report["comparison"]["agreement"])  # True / False
print(len(report["pnml"]), "bytes of PNML")
```

`run_pipeline` returns a dictionary:

```python
{
    "source_file": "model.bpmn",
    "bpmn_json":   { ... },        # Module 1 output (standardized BPMN-JSON)
    "pnml":        "<?xml ... ",   # Module 2 output (PNML string)
    "bpmn_result": { ... },        # Module 3: LTL verdict on BPMN-JSON
    "pnml_result": { ... },        # Module 3: LTL verdict on PNML
    "comparison":  { ... },        # cross-representation consistency report
}
```

---

## 🔹 Step-by-step Usage

You can also drive each module independently.

### 1. Parse a multi-format model → BPMN-JSON

```python
import bpmn2pnml_ltl as bp

# Auto-detects parser from the file extension (.bpmn / .xpdl / .vdx)
bpmn_json = bp.parse_file("model.bpmn")

# From a string instead of a file:
with open("model.bpmn", encoding="utf-8") as f:
    bpmn_json = bp.parse_string(f.read(), filename="model.bpmn")

print(bpmn_json["flowObjects"].keys())
# dict_keys(['startEvent', 'endEvent', 'task', 'gateway', 'subprocess', ...])
```

`.bpmn`, `.xpdl`, and `.vdx` all produce the **same standardized JSON schema**,
so everything downstream is format-agnostic.

### 2. Convert BPMN-JSON → PNML

```python
pnml = bp.convert_to_pnml(bpmn_json)
with open("model.pnml", "w", encoding="utf-8") as f:
    f.write(pnml)
```

Output (PNML, structure only):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<pnml type="http://www.informatik.hu-berlin.de/top/pntd/ptNetb" id="noID">
  <net>
    <place id="Flow_0fmpt9e">
      <name><text>p_Flow_0fm</text></name>
      <initialMarking><text>0</text></initialMarking>
    </place>
    ...
  </net>
</pnml>
```

### 3. Analyze the Petri Net (PNML)

```python
result = bp.analyze_pnml(pnml)
print(result.is_safe)              # True if no critical deadlock
print(result.summary)              # {'total_errors': 0, 'deadlock_count': 0, ...}
for err in result.errors:
    print(err.error_type, err.severity, err.message)
```

### 4. Analyze the BPMN-JSON directly (graph-based)

```python
result = bp.analyze_bpmn_json(bpmn_json)
print(result.summary)
```

Both engines detect the **same four defect classes**:

| Rule | Defect |
|------|--------|
| 1 | Loop Deadlock |
| 2 | Resource Deadlock |
| 3 | Improper Structuring Deadlock |
| 4 | Conditional Livelock *(warning severity)* |

### 5. Cross-validate the two representations

```python
report = bp.cross_validate(bpmn_json, pnml)
print(report["comparison"]["quadrant"])
```

Example `comparison` output:

```json
{
  "bpmn_verdict": "clean",
  "pnml_verdict": "clean",
  "quadrant": "bpmn_clean_pnml_clean",
  "agreement": true,
  "per_defect": {
    "Loop Deadlock":                 { "bpmn": false, "pnml": false, "agreement": true },
    "Resource Deadlock":             { "bpmn": false, "pnml": false, "agreement": true },
    "Improper Structuring Deadlock": { "bpmn": false, "pnml": false, "agreement": true },
    "Conditional Livelock":          { "bpmn": false, "pnml": false, "agreement": true }
  },
  "bpmn_error_count": 0,
  "pnml_error_count": 0
}
```

---

## 🧭 The 4 Quadrants (Cross-Representation Consistency)

A representation is labelled **DEFECT** if it produced *any* error (critical or
warning), otherwise **CLEAN**. Comparing the BPMN-JSON verdict against the PNML
verdict gives four quadrants:

| Quadrant | BPMN-JSON | PNML | Meaning |
|----------|-----------|------|---------|
| Q1 | Clean | Clean | Both agree the model is sound |
| Q2 | Defect | Clean | Disagreement — flagged only by graph analysis |
| Q3 | Defect | Defect | Both agree a defect exists |
| Q4 | Clean | Defect | Disagreement — flagged only by Petri Net analysis |

`agreement == True` for Q1 and Q3; the off-diagonal (Q2/Q4) marks
representation-level disagreements worth investigating.

---

## 📖 Public API Reference

| Function | Description |
|----------|-------------|
| `parse_file(path, sibling_files=None)` | Read a `.bpmn`/`.xpdl`/`.vdx` file → BPMN-JSON |
| `parse_string(xml, filename="model.bpmn", sibling_roots=None)` | Parse XML content string → BPMN-JSON |
| `convert_to_pnml(bpmn_json, original_filename="model.bpmn")` | BPMN-JSON → PNML string |
| `analyze_pnml(pnml)` | LTL analysis on PNML → `AnalysisResult` |
| `analyze_bpmn_json(bpmn_json, filename="model.bpmn")` | LTL analysis on BPMN-JSON → `AnalysisResult` |
| `cross_validate(bpmn_json, pnml, filename="model.bpmn")` | Dual analysis + quadrant report |
| `run_pipeline(path, sibling_files=None)` | Full chain in one call |
| `SUPPORTED_EXTENSIONS` | `('.bpmn', '.xpdl', '.vdx')` |

`sibling_files` / `sibling_roots` let you supply external subprocess files to
resolve `callActivity` hierarchies.

---

## 🧩 Common Usage Flows

There are four typical ways people interact with this library. Each one uses a
different subset of the three modules — pick the flow that matches your goal.

| Flow | Goal | Modules used |
|------|------|--------------|
| 1 | Full pipeline: BPMN → PNML → LTL + cross-validation | 1 → 2 → 3 |
| 2 | LTL analysis on **BPMN only** (no Petri Net) | 1 → 3 |
| 3 | LTL analysis on an **existing PNML** model | 3 |
| 4 | **Convert** BPMN → Petri Net (PNML) only | 1 → 2 |

---

### Flow 1 — Full pipeline (BPMN → convert PNML → LTL analysis)

The complete chain: parse a multi-format model, convert it to a Petri Net, run
LTL analysis on **both** representations, and cross-validate the two verdicts.

```python
import json
import bpmn2pnml_ltl as bp

# One call does everything: parse → convert → analyze (BPMN & PNML) → cross-validate
report = bp.run_pipeline("model.bpmn")

# Persist the generated PNML if you want it
with open("model.pnml", "w", encoding="utf-8") as f:
    f.write(report["pnml"])

comparison = report["comparison"]
print("BPMN verdict :", comparison["bpmn_verdict"])   # clean / defect
print("PNML verdict :", comparison["pnml_verdict"])   # clean / defect
print("Quadrant     :", comparison["quadrant"])       # e.g. bpmn_clean_pnml_clean
print("Agreement    :", comparison["agreement"])      # True / False
print(json.dumps(comparison["per_defect"], indent=2))
```

> Prefer the explicit steps? `run_pipeline` is equivalent to:
> ```python
> bpmn_json = bp.parse_file("model.bpmn")
> pnml      = bp.convert_to_pnml(bpmn_json)
> report    = bp.cross_validate(bpmn_json, pnml)
> ```

---

### Flow 2 — LTL analysis for BPMN only (standardize → analyze)

You only care about the BPMN model itself and want a soundness verdict **without**
converting to a Petri Net. `parse_file` produces standardized BPMN-JSON, which the
graph-based LTL engine analyzes directly.

```python
import bpmn2pnml_ltl as bp

# 1. Parse & standardize (.bpmn / .xpdl / .vdx → standardized BPMN-JSON)
bpmn_json = bp.parse_file("model.bpmn")

# 2. LTL analysis directly on the BPMN graph
result = bp.analyze_bpmn_json(bpmn_json)

print("Is safe      :", result.is_safe)                  # no critical deadlock
print("Total errors :", result.summary["total_errors"])
for err in result.errors:
    print(f" - {err.error_type} [{err.severity}] {err.message}")
```

---

### Flow 3 — You already have a PNML model → analyze it directly

If a Petri Net (PNML) already exists — produced elsewhere, or exported earlier —
skip parsing and conversion entirely and go straight to LTL analysis.

```python
import bpmn2pnml_ltl as bp

# Load an existing .pnml file (or any PNML string)
with open("model.pnml", "r", encoding="utf-8") as f:
    pnml = f.read()

result = bp.analyze_pnml(pnml)

print("Is safe        :", result.is_safe)
print("Deadlock count :", result.summary["deadlock_count"])
print("Livelock count :", result.summary["livelock_count"])
for err in result.errors:
    print(f" - {err.error_type} [{err.severity}] {err.message}")
```

---

### Flow 4 — Convert BPMN → Petri Net (PNML) only

You just need the Petri Net representation, without any analysis.

```python
import bpmn2pnml_ltl as bp

# 1. Parse (multi-format → BPMN-JSON)
bpmn_json = bp.parse_file("model.bpmn")

# 2. Convert (BPMN-JSON → PNML) and save
pnml = bp.convert_to_pnml(bpmn_json)
with open("model.pnml", "w", encoding="utf-8") as f:
    f.write(pnml)

print("PNML written:", len(pnml), "bytes")
```

---

See [`examples/usage_example.py`](examples/usage_example.py) for a runnable script.

---

## 🧪 Running Tests

```bash
pip install -e ".[dev]"
pytest
```

---

## 📜 License

MIT © Lalu Aldo
