"""Builds a tiny SYNTHETIC model registry for the test-suite (never used by the application).

Tests must not depend on the real trained model or the Kaggle dataset: this writes a registry with two versions
(`legacy`: raw-column model, threshold 0.5, no evaluation artifacts; `v1`: engineered features + metrics/importance/
drift artifacts) trained on random data in which "fraud" means extreme V4/V11/V12/V14. Every metadata file is
flagged `synthetic_test_fixture: true`. Numbers inside are meaningless by design.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

from core.features import FEATURE_COLUMNS, RAW_COLUMNS, V_COLUMNS, build_features

LEGACY_SOURCE = {"Time": "transaction_time", "Amount": "amount", **{f"V{i}": f"v{i}" for i in range(1, 29)}}


def _raw(n: int, fraud: bool, rng) -> pd.DataFrame:
    df = pd.DataFrame(rng.normal(0, 1, (n, 28)), columns=V_COLUMNS)
    if fraud:
        df["v14"] = rng.normal(-10, 2, n); df["v4"] = rng.normal(5, 1, n)
        df["v11"] = rng.normal(4, 1, n); df["v12"] = rng.normal(-10, 2, n)
    df.insert(0, "amount", rng.uniform(1, 500, n).round(2))
    df.insert(0, "transaction_time", rng.uniform(0, 5000, n))
    return df[RAW_COLUMNS]


def _booster(X: pd.DataFrame, y: np.ndarray) -> xgb.Booster:
    return xgb.train({"objective": "binary:logistic", "max_depth": 3, "eta": 0.3, "seed": 0, "nthread": 1},
                     xgb.DMatrix(X, label=y, feature_names=list(X.columns)), num_boost_round=40)


def build_models(root: Path) -> Path:
    rng = np.random.default_rng(0)
    raw = pd.concat([_raw(1500, False, rng), _raw(150, True, rng)], ignore_index=True)
    y = np.r_[np.zeros(1500), np.ones(150)]
    ver = root / "versions"
    common = {"synthetic_test_fixture": True, "created_at": "2026-01-01T00:00:00+00:00", "training_seconds": 0.1,
              "hyperparameters": {"max_depth": 3}, "libraries": {"xgboost": xgb.__version__}}
    # --- v1 (engineered features)
    d = ver / "v1"; d.mkdir(parents=True, exist_ok=True)
    feats = build_features(raw)
    _booster(feats, y).save_model(d / "model.json")
    meta = {**common, "name": "XGBoost", "version": "v1", "algorithm": "XGBClassifier (synthetic fixture)", "threshold": 0.4,
            "threshold_policy": "fixture", "feature_columns": FEATURE_COLUMNS,
            "data": {"train_time_max": 1_000_000.0, "train_rows": len(raw), "train_fraud": 150, "duplicates_removed": 0,
                     "split": "fixture", "scale_pos_weight": 10.0}, "shap_consistency_max_abs_diff": 0.0}
    (d / "metadata.json").write_text(json.dumps(meta))
    cm = {"tn": 90, "fp": 5, "fn": 3, "tp": 12}
    test = {"precision": 0.7, "recall": 0.8, "f1": 0.75, "roc_auc": 0.95, "pr_auc": 0.7, "confusion_matrix": cm}
    (d / "metrics.json").write_text(json.dumps({
        "test": test, "test_at_0.5": test, "roc_curve": [[0, 0], [0.1, 0.8], [1, 1]], "pr_curve": [[0, 1], [0.8, 0.7], [1, 0.1]],
        "comparison": {"XGBoost_tuned": {"test_at_0.5": test, "cv_5fold_at_0.5": None}}}))
    (d / "importance.json").write_text(json.dumps(
        [{"feature": f, "mean_abs_shap": 1.0 / (i + 1)} for i, f in enumerate(["v14", "v4", "v11", "v12"])]))
    (d / "drift_reference.json").write_text(json.dumps({
        "log_amount": {"edges": [None, 3.0, 5.0, None], "expected": [0.3, 0.4, 0.3]}}))
    # --- legacy (raw columns under their original names, threshold 0.5, no evaluation artifacts)
    d = ver / "legacy"; d.mkdir(parents=True, exist_ok=True)
    names = list(LEGACY_SOURCE)
    lx = pd.DataFrame({n: raw[c].astype(float) for n, c in LEGACY_SOURCE.items()})[names]
    _booster(lx, y).save_model(d / "model.json")
    (d / "metadata.json").write_text(json.dumps({**common, "name": "XGBoost", "version": "legacy", "threshold": 0.5,
                                                 "feature_columns": names, "feature_source": LEGACY_SOURCE,
                                                 "data": {}}))
    (root / "registry.json").write_text(json.dumps({"active": "v1", "versions": [
        {"version": "legacy", "created_at": "2025-01-01T00:00:00+00:00"},
        {"version": "v1", "created_at": "2026-01-01T00:00:00+00:00", "test_pr_auc": 0.7, "test_recall": 0.8}]}))
    return root
