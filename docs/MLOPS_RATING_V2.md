# 📊 MLOps Maturity Assessment — V2 (Code-Verified)

**Evaluation Date:** November 2026
**Repository:** `sg_project_template` (Branch: `mlops`, HEAD `3a9ec16`)
**Methodology:** Every claim in `README.md`, `docs/ARCHITECTURE.md` and `docs/MLOPS_RATING.md` was re-verified against the running code (executed pipelines, MLflow API probes, pytest runs, config diffs). Findings below are reproducible.
**Supersedes:** `docs/MLOPS_RATING.md` (self-assessed 8.8/10 — see [§7](#7-v1-vs-v2--what-changed-and-why-the-gap-exists))

---

## 🎯 Executive Summary

**Overall Rating: 7.0 / 10 — Advanced Scaffold, Pre-Production Lifecycle**

`sg_project_template` is an **excellent architectural reference** and a **genuinely modern MLOps scaffold**. The Clean Architecture layering is real (not cosmetic), the observability stack is production-shaped, and the Dagster orchestration layer exists and is wired into Docker Compose.

However, the **end-to-end MLOps loop is not yet closed**. Three of its most load-bearing claims do not survive contact with the code:

| Claim | Reality |
| :--- | :--- |
| "Low-Latency ONNX Serving" | The ONNX path **silently returns wrong predictions** when a client sends features in a different dict order. |
| "MLflow Model Registry — Version Tagged, promoted via stages/aliases" | Registered versions are **not loadable** — no MLflow flavor, no signature, no `input_example`. |
| "CML PR gatekeeping" — automated PR evaluations | The CI report is **hardcoded**. It reports "Accuracy 96.8%" regardless of what the model actually scores. |

**The V1 rating of 8.8/10 was derived from the documentation, not from the code.** Every pillar scored ≥8.5/10 in V1, including ones that fail functionally today (Data Versioning 8.5/10 with a DVC remote pointing at a dead port; Data Validation 8.5/10 for "Pandera schema validation" that does not exist in the codebase).

**Fix the three P0 defects and this becomes an 8.5–9.0 repository.** The gap is execution, not design.

---

## 📈 Scorecard: 10 Core MLOps Pillars

| # | Pillar | Score | Status | Evidence |
| :--- | :--- | :---: | :---: | :--- |
| **1** | Software Architecture & Clean Design | **9.0** | 🟢 Exceptional | Real `typing.Protocol` domain interfaces; domain layer has zero infra imports; `docs/ARCHITECTURE.md` rules hold under inspection. |
| **2** | Experiment Tracking & Metadata | **7.5** | 🟡 Good | MLflow tracking works (socket probe + SQLite fallback is well engineered) — but no dataset→model lineage, and registry artifacts are unloadable. |
| **3** | Model Packaging & High-Speed Serving | **6.0** | 🔴 Defective | ONNX export is real, but the serving path has a silent wrong-prediction bug and never returns probabilities. |
| **4** | Data Validation & Data Contracts | **5.5** | 🔴 Thin | Pandera is a declared dependency with **zero imports**. Validation = 3 hand-rolled checks. |
| **5** | Data & Artifact Versioning | **5.0** | 🔴 Broken | DVC remote endpoint points at a non-existent port; `dvc push`/`pull` cannot succeed. |
| **6** | Model & Data Drift Monitoring | **7.0** | 🟡 Good | Evidently is genuinely wired end-to-end (CLI + API + Prometheus gauges). No concept drift, no auto-retrain trigger. |
| **7** | CI/CD & Continuous Machine Learning | **4.5** | 🔴 Hollow | The CML report is hardcoded. No metric gate exists. CI runs a 2-file subset of the suite. |
| **8** | Testing & Quality Assurance | **8.0** | 🟢 Strong | `11 passed, 1 skipped in 20.59s`; Pyright run as a pytest case. Misses the P0 #1 defect entirely. |
| **9** | Infrastructure & Orchestration | **8.5** | 🟢 Strong | 10-service Compose stack, Dagster SDAs + daily cron, optimized multi-stage Dockerfile. |
| **10** | Production Observability & Telemetry | **8.0** | 🟢 Strong | Prometheus + Grafana + 4 custom ML metrics + 6 alert rules. Minor gauge-reset bug. |

**Aggregate: 69 / 100 → 7.0 / 10**

---

## 🔍 Method — How These Numbers Were Produced

No score in this document comes from reading the README. The following checks were executed against the working tree:

| Check | Command / Probe | Result |
| :--- | :--- | :--- |
| Test suite health | `pytest tests/ -m "not integration" -q` | `11 passed, 1 skipped, 2 deselected in 20.59s` |
| Registry loadability | `mlflow.pyfunc.load_model("models:/probe_model/1")` | ❌ `MlflowException: No such artifact: ''` |
| Registry `source` value | `client.get_model_version(...).source` | ⚠️ `data/models/random_forest.onnx` (bare local path) |
| Feature-order correctness | ONNX vs sklearn, shuffled request dict | ❌ class `0` → class `1` |
| Pandera adoption | `grep -rn "pandera" src/ --include="*.py"` | ❌ no matches (dependency unused) |
| Feature store adoption | `grep -rn "DuckDBFeatureStore" src/` | ❌ no callers (dead code) |
| Drift method surface | `grep -rniE "ks_2samp\|chi2" src/` | ❌ no matches (Evidently preset only) |
| DVC remote reachability | `nc -z localhost 9010` | ❌ closed — endpoint does not exist |
| CML report provenance | Read `cml_train_eval.yaml` L58–71 | ❌ literal `echo` strings |
| Drift report formats | `ls data/reports/` | `*.html`, `*.json` — no markdown |

---

## 🔴 Critical Defects

### P0-1 · ONNX Serving Silently Returns Wrong Predictions

**Location:** `src/application/services/inference_service.py` — L56, L74-75

`_feature_names` is populated **only inside the `.pkl` fallback branch** (L52-56). The `.onnx` branch returns early at L47 and never sets it. Consequently, `predict()` falls through to L77:

```python
if self._feature_names:
    features_vec = [float(request.features.get(f, 0.0)) for f in self._feature_names]
else:
    features_vec = [float(val) for val in request.features.values()]   # <-- dict INSERTION order
```

`PredictRequest.features` is declared as a bare `dict[str, Any]` (`src/domain/schemas/ml_schemas.py:8`) — a JSON object has **no ordering guarantee**, and there is no validation that the required keys are present.

**Reproduction:**

```
Training feature order: ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
sklearn (correct order) -> [0]
ONNX   (correct order) -> [0]
ONNX   (shuffled order) -> [1]   <-- WRONG FEATURE VECTOR
```

**Impact:** Any client (browser, curl, a service posting JSON with alphabetically-sorted keys) that does not send features in exactly the training order receives a confident, wrong class label with a 200 OK. This is the component the README markets as the primary serving path.

**Why tests miss it:** `tests/test_ml_pipeline.py:75-82` sends features in canonical order, which is the one ordering that happens to be correct.

**Fix:**
1. Persist the training feature order alongside the ONNX artifact (sidecar `*.features.json`, or embed it in an MLflow signature — see P0-2).
2. In `InferenceService._load_active_model()`, load that order for the `.onnx` branch.
3. Validate the request against the expected feature set and **reject** unknown/missing keys with a `422` rather than silently defaulting to `0.0` (note L75 currently coerces missing features to `0.0`, a second silent-corruption path).
4. Add a regression test that shuffles the request dict and asserts the prediction is unchanged.

---

### P0-2 · MLflow Model Registry Entries Are Not Loadable

**Location:** `src/infra/ml/mlflow_tracker.py` — `register_model()` L133-171

The registry never calls `mlflow.sklearn.log_model()` / `mlflow.onnx.log_model()`. It creates a model version whose `source` is a **raw file path**, not a logged model:

- With an active run → `source = "runs:/<run_id>/<file>.onnx"` (a raw artifact, no flavor)
- Without an active run → `source = "data/models/random_forest.onnx"` (a bare local relative path)

In both cases there is **no MLflow flavor, no `ModelSignature`, no `input_example`, and no `conda.yaml`/environment capture**.

**Reproduction:**

```python
mlflow.pyfunc.load_model("models:/probe_model/1")
→ MlflowException: No such artifact: ''
```

**Impact:** The registry is nominal. `get_latest_model()` returns `ModelMetadata` whose `artifact_path` points at something `mlflow` cannot load. The README's claim that models "can be promoted through stages (`Staging` ➔ `Production`) or designated via model aliases without code changes" is true only in the sense that a version *row* exists.

**Fix:**

```python
mlflow.onnx.log_model(
    onnx_model=onnx_path,
    registered_model_name=model_name,
    signature=infer_signature(sample_input, sample_output),
    input_example=sample_input_df,
)
# then transition the *returned* version to Staging
```

Add a round-trip test asserting `mlflow.pyfunc.load_model(f"models:/{name}/{version}")` succeeds and returns identical predictions to the ONNX engine.

---

### P0-3 · The Continuous Machine Learning Report Is Hardcoded

**Location:** `.github/workflows/cml_train_eval.yaml` — L58-71

```yaml
echo "| Accuracy | 96.8% |" >> report.md
...
echo "- **Status**: ✅ No significant drift detected" >> report.md
```

These are **literal strings**. The workflow trains a model and runs drift analysis, then **discards both results** and writes fixed values. No metric is ever parsed from the run.

**Impact:** The flagship CML feature **cannot detect a regression**. A model scoring 0.30 and a model scoring 0.99 produce an identical green PR comment. There is no gate (`exit 1`) on metric regression anywhere in the workflow.

**Additional CI weaknesses in the same file:**
- L48 runs only `tests/test_ml_pipeline.py tests/test_ml_api.py` — the full suite, `test_static.py` (Pyright), `test_dagster.py`, `test_db.py`, `test_api.py` and `test_ui.py` are all skipped in CI.
- L28 pins `uv python install 3.14` while `pyproject.toml` declares `requires-python = ">=3.12"` and the local venv is 3.13 — no version matrix is tested.
- No `dvc push`/`dvc pull`, no MLflow server service container, no artifact publishing step, no cache of `data/`.

**Fix:** Parse the real metrics out of the run (e.g. `mlflow.sklearn.log_model` → read the client, or have `./run train` emit `data/metrics/<run>.json`) and template them into the report; then `exit 1` when accuracy < the baseline threshold.

---

## 🟠 High-Severity Defects

### P1-1 · Dagster Registry Asset Registers an Invalid Source

**Location:** `src/orchestration/dagster/assets.py` — `registered_model_version()`

Each asset constructs its **own** `MLflowTracker()`, so `_active_run_id` is `None` at registration time → `source` becomes a bare local path (P0-2). Additionally, `onnx_model_artifact()` calls `tracker.log_artifact(onnx_path)` on a tracker with no active run, which raises inside MLflow and is **silently swallowed** by the catch-all in `log_artifact()`.

**Impact:** The Dagster path — the "real" orchestration path — produces the least trustworthy artifacts of the three execution routes (CLI, Dagster, direct API).

**Fix:** Share one tracker instance across assets (module-level, or scoped via `context.run`).

### P1-2 · DVC Remote Points at a Non-Existent Endpoint

```
.dvc/config          url = s3://data
                     endpointurl = http://localhost:9010     <-- wrong
compose.yaml         RustFS API      = 9100
                     RustFS console  = 9101
```

Port `9010` matches nothing in the stack. Additionally the DVC bucket (`data`) disagrees with the application bucket (`artifacts`, `storage.py:20`).

**Impact:** `dvc push` / `dvc pull` — the only raw-data versioning mechanism in the repo — cannot work. The "Data & Artifact Versioning" pillar is effectively non-functional.

**Fix:** `endpointurl = http://localhost:9100`; reconcile bucket naming; add `dvc push` to CI to prove it.

### P1-3 · Every Failure Mode Is Fail-Open

`mlflow_tracker.py` and `storage.py` use catch-all `except Exception: logger.warning(...)` in **12+ sites**. Tracking failures, registry failures, and artifact-upload failures **never fail the pipeline**.

**Impact:** A pipeline that silently lost every model artifact still exits `0` and still reports success. Combined with the hardcoded CML report, a total tracking outage is invisible end-to-end.

**Fix:** Introduce a strictness switch (`STRICT_MLOPS: bool = False` in `Settings`), enabled in CI/production, where tracking/registry/upload failures raise instead of warn.

---

## 🟡 Medium & Low-Severity Gaps

| # | Finding | Location | Impact |
| :--- | :--- | :--- | :--- |
| M1 | **No dataset→model lineage.** SHA256 checksum is computed but never logged to MLflow or attached to the run. | `ingest.py:77-92` | Cannot trace a model version back to its training data. |
| M2 | **No promotion gates.** `transition_stage` exists but nothing evaluates a threshold. No champion/challenger, no auto-promotion, no regression-triggered rollback. | `mlflow_tracker.py:173` | Promotion is entirely manual. |
| M3 | **No probabilities returned.** `PredictResponse.probabilities` is always `None`; the ONNX engine returns only the label output. | `inference_service.py:99`, `ml_schemas.py:26` | No confidence score → no abstention, human-in-the-loop, or threshold routing. |
| M4 | **Drift gauge reset.** `_update_model_status_metric` calls `ML_DATA_DRIFT_DETECTED.set(0)` on every service init, clobbering real drift state. | `routers/ml.py:66-70` | Drift state can be silently reset to "no drift". |
| M5 | **No concept drift / prediction drift.** Only data drift (feature distribution) is computed; no comparison of predicted vs. actual labels. | `evaluate.py` | Model degradation from behavioural shift is invisible. |
| M6 | **Drift is on-demand only.** No scheduled trigger, no automatic retrain on drift detection. | — | The daily Dagster schedule retrains unconditionally but ignores drift findings. |
| M7 | **No model card / data card.** | — | No documented intended use, limitations, or evaluation protocol. |
| M8 | **No `dependabot.yml`, no security scanning, no pre-commit hooks.** | `.github/` | Dependency CVEs and secret leaks surface late. |
| M9 | **SQLite MLflow backend in Compose.** | `compose.yaml:98` | Single-writer, no HA, no concurrent-run safety for a "production" registry. |
| M10 | **Secrets in defaults.** `AWS_SECRET_ACCESS_KEY="rustfsadmin"`, `GRAFANA_ADMIN_PASSWORD="admin"` ship as code defaults. | `config.py:24-25,43` | Acceptable for local dev; must be gated before any shared deployment. |

---

## 📑 False / Stale Claims in Project Documentation

These are not opinion differences — each is a checkable statement that the code contradicts.

| Documented Claim | Source | Actual State |
| :--- | :--- | :--- |
| "Pandera schema validation on ingestion" | `ARCHITECTURE.md:181`, `MLOPS_RATING.md:32` | ❌ `grep -rn "pandera" src/` → **zero imports**. Dependency declared in `pyproject.toml:74`, never used. `validate_schema()` checks only: empty, target present, target-nulls. |
| "Statistical drift detection (Evidently / **Chi-Square / KS-test**)" | `MLOPS_RATING.md:34` | ❌ Only Evidently `DataDriftPreset`. No KS-test, no Chi-Square anywhere in `src/`. |
| "**markdown** report exports" | `MLOPS_RATING.md:34` | ❌ `data/reports/` contains `.html` and `.json` only. |
| "DuckDB analytical feature storage" | `MLOPS_RATING.md:32` | ⚠️ `DuckDBFeatureStore` has **zero callers** — dead code. |
| "Pipeline DAG Orchestration" listed as a **gap** | `MLOPS_RATING.md:76-79` | ⚠️ **Stale.** Dagster *does* exist (`src/orchestration/dagster/`, 6 SDAs, daily cron, wired into `compose.yaml:70`). |
| "Pipeline Orchestration ❌ Not in Code ... not a dedicated DAG orchestrator (Dagster)" | `missing_parts.md:17` | ⚠️ **Stale.** Same as above. |
| "Header says 8.8/10, footer says 90/100 → 9.0/10" | `MLOPS_RATING.md:6` vs `:40` | ⚠️ Self-contradictory. |
| "CML PR gatekeeping" / "automated PR evaluations" | `MLOPS_RATING.md:17,63-64` | ❌ The report is hardcoded (P0-3). No gate exists. |
| "Model Registry ... promoted via stages or aliases" | `README.md:113` | ⚠️ Stages transition correctly; but the registered artifact is unloadable (P0-2). |

---

## 🛠️ Prioritized Remediation Roadmap

### P0 — Correctness (blocking for any production claim)

1. **Fix feature ordering in ONNX serving.** Persist the training feature order with the model; load it in the `.onnx` branch of `InferenceService._load_active_model()`; validate request keys and reject unknown/missing features with `422` instead of coercing to `0.0`. Add a test that shuffles the request dict.
2. **Log models with a real MLflow flavor.** `mlflow.onnx.log_model(..., signature=..., input_example=...)`; transition the returned version; add a `mlflow.pyfunc.load_model` round-trip test.
3. **Replace the hardcoded CML report** with metrics parsed from the actual run, and add a failing threshold gate (`exit 1` on regression).

### P1 — Make the lifecycle functional

4. Fix `.dvc/config` → `http://localhost:9100`; reconcile bucket names; add `dvc push` to CI.
5. Share one tracker instance across the Dagster assets.
6. Add `STRICT_MLOPS` mode so tracking/registry/upload failures raise rather than warn.

### P2 — Maturity

7. Log `dataset_checksum` as an MLflow tag on every run → real lineage (M1).
8. Implement metric-threshold promotion (Staging → Production) with champion/challenger comparison (M2).
9. Either adopt Pandera for real contracts, or drop it and correct the docs (M-gap).
10. Return class probabilities from the ONNX engine and populate `PredictResponse.probabilities` (M3).
11. Add prediction-drift / concept-drift metrics alongside data drift (M5).
12. CI: run the **full** suite including `test_static.py` and `test_dagster.py`; add a Python version matrix; add `dependabot.yml`.

### P3 — Production hardening

13. Replace SQLite MLflow backend with PostgreSQL in Compose (M9).
14. Add model cards / data cards to the registry (M7).
15. Gate default credentials behind an explicit "local development" assertion (M10).

---

## 🏁 Final Verdict

| Rating | Tier | Description |
| :---: | :--- | :--- |
| **7.0 / 10** | **Advanced Scaffold / Pre-Production** | A superb architectural reference and a modern, well-instrumented MLOps skeleton. The Clean Architecture and observability layers are genuinely production-grade. The **lifecycle is not yet closed**: the registry cannot serve what it registers, CI reports numbers it never measured, and the serving path can silently mispredict. Clear the three P0 items and this is an 8.5–9.0 repository. |

> **The gap between 7.0 and 9.0 is execution, not design.** The blueprint is right. The wiring needs to be finished.

---

## 📌 Appendix A — Reproduction Commands

```bash
# 1. Test suite health
pytest tests/ -m "not integration" -q

# 2. Registry loadability (expect: MlflowException: No such artifact)
MLFLOW_TRACKING_URI=sqlite:///data/mlflow/probe.db python -c "
import mlflow; mlflow.set_tracking_uri('sqlite:///data/mlflow/probe.db')
print(mlflow.pyfunc.load_model('models:/probe_model/1'))"

# 3. Feature-order defect (expect: class 0 vs class 1)
python - <<'EOF'
import numpy as np, joblib
from src.infra.serving.onnx_engine import ONNXInferenceEngine
pkl = joblib.load("data/models/random_forest.pkl")
s = {"sepal_length":5.1,"sepal_width":3.5,"petal_length":1.4,"petal_width":0.2}
eng = ONNXInferenceEngine("data/models/random_forest.onnx")
print("correct:", eng.predict(np.array([[s[f] for f in pkl["features"]]], dtype=np.float32)))
sh = {k: s[k] for k in ["petal_width","sepal_length","sepal_width","petal_length"]}
print("shuffled:", eng.predict(np.array([list(sh.values())], dtype=np.float32)))
EOF

# 4. Unused dependencies
grep -rn "pandera" src/ --include="*.py"              # -> empty
grep -rn "DuckDBFeatureStore" src/ --include="*.py"   # -> empty (except its own file)

# 5. Broken DVC endpoint
grep endpointurl .dvc/config; nc -z localhost 9010    # -> 9010 CLOSED

# 6. Hardcoded CML report
sed -n '58,71p' .github/workflows/cml_train_eval.yaml
```
