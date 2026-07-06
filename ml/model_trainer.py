"""
ml/model_trainer.py
--------------------
Trains, evaluates, and persists a scikit-learn logistic regression model
for predicting lucid dream probability.

Why logistic regression?
  - Interpretable: coefficients tell us which features matter most.
  - Fast to train on small datasets (14-90 rows is tiny for neural nets).
  - Probabilistic output: we get P(lucid) not just a binary prediction.
  - Regularisation (C parameter) prevents overfitting on limited data.

Pipeline:
  StandardScaler → LogisticRegression (L2, C=1.0)

Saved to disk as: ml/models/{user_id}.joblib
"""

import uuid
import os
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.model_selection import cross_val_score
from sklearn.metrics import roc_auc_score

from ml.feature_engineering import build_feature_matrix, get_feature_names

# ── Model storage path ────────────────────────────────────────────────────────
MODEL_DIR = Path(__file__).parent / "models"
MODEL_DIR.mkdir(exist_ok=True)


def _model_path(user_id: uuid.UUID) -> Path:
    return MODEL_DIR / f"{user_id}.joblib"


def _meta_path(user_id: uuid.UUID) -> Path:
    return MODEL_DIR / f"{user_id}_meta.json"


# ── Training ──────────────────────────────────────────────────────────────────

def train_model(
    db,
    user_id: uuid.UUID,
    window_days: int = 90,
) -> dict:
    """
    Train a logistic regression model for the given user and save it to disk.

    Args:
        db:          Active SQLAlchemy session.
        user_id:     Target user UUID.
        window_days: Training window in days.

    Returns:
        Training metadata dict:
        {
            "user_id":        str,
            "trained_at":     ISO timestamp,
            "n_samples":      int,
            "n_lucid":        int,
            "lucid_rate":     float,
            "cv_auc_mean":    float,
            "cv_auc_std":     float,
            "feature_names":  list[str],
            "top_features":   list[dict],  # most influential features
        }

    Raises:
        ValueError: If not enough data to train (< 14 rows or < 2 lucid dreams).
    """
    X, y = build_feature_matrix(db, user_id, window_days=window_days)

    n_samples = len(X)
    n_lucid   = int(y.sum())
    n_negative = n_samples - n_lucid

    if n_samples < 14:
        raise ValueError(f"Need at least 14 nights of data (have {n_samples}).")
    if n_lucid < 2:
        raise ValueError(
            f"Need at least 2 lucid dreams to train (have {n_lucid}). "
            "Keep logging — your first lucid dream unlocks predictions."
        )
    if n_negative < 2:
        raise ValueError("Need at least 2 non-lucid nights to train.")

    # ── Build pipeline ────────────────────────────────────────────────────────
    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(
            C=1.0,
            max_iter=1000,
            class_weight="balanced",   # Handle imbalanced classes (lucid rare)
            random_state=42,
            solver="lbfgs",
        )),
    ])

    # ── Cross-validation ──────────────────────────────────────────────────────
    # Use min(5, n_samples//3) folds to handle small datasets
    cv_folds = min(5, n_samples // 3)
    if cv_folds >= 2:
        try:
            import math
            cv_scores = cross_val_score(
                pipeline, X, y,
                cv=cv_folds,
                scoring="roc_auc",
            )
            mean_val = float(cv_scores.mean())
            std_val = float(cv_scores.std())
            cv_auc_mean = 0.0 if math.isnan(mean_val) else round(mean_val, 3)
            cv_auc_std  = 0.0 if math.isnan(std_val) else round(std_val, 3)
        except Exception:
            cv_auc_mean = 0.0
            cv_auc_std  = 0.0
    else:
        cv_auc_mean = 0.0
        cv_auc_std  = 0.0

    # ── Final fit on all data ─────────────────────────────────────────────────
    pipeline.fit(X, y)

    # ── Feature importance ────────────────────────────────────────────────────
    feature_names = get_feature_names(X)
    coefs = pipeline.named_steps["clf"].coef_[0]
    feature_importance = sorted(
        zip(feature_names, coefs),
        key=lambda x: abs(x[1]),
        reverse=True,
    )[:10]

    top_features = [
        {
            "feature": name,
            "coefficient": round(float(coef), 3),
            "direction": "+" if coef > 0 else "-",
        }
        for name, coef in feature_importance
    ]

    # ── Save ──────────────────────────────────────────────────────────────────
    model_path = _model_path(user_id)
    joblib.dump(pipeline, model_path)

    meta = {
        "user_id":       str(user_id),
        "trained_at":    datetime.now(timezone.utc).isoformat(),
        "n_samples":     n_samples,
        "n_lucid":       n_lucid,
        "lucid_rate":    round(n_lucid / n_samples * 100, 1),
        "cv_auc_mean":   cv_auc_mean,
        "cv_auc_std":    cv_auc_std,
        "feature_names": feature_names,
        "top_features":  top_features,
        "model_path":    str(model_path),
    }
    with open(_meta_path(user_id), "w") as f:
        json.dump(meta, f, indent=2)

    return meta


# ── Loading ───────────────────────────────────────────────────────────────────

def load_model(user_id: uuid.UUID) -> Optional[Pipeline]:
    """Load a trained pipeline from disk. Returns None if not found."""
    path = _model_path(user_id)
    if not path.exists():
        return None
    return joblib.load(path)


def load_meta(user_id: uuid.UUID) -> Optional[dict]:
    """Load training metadata. Returns None if not found."""
    path = _meta_path(user_id)
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def model_exists(user_id: uuid.UUID) -> bool:
    """Check if a trained model exists for this user."""
    return _model_path(user_id).exists()


def delete_model(user_id: uuid.UUID) -> None:
    """Delete trained model and metadata (e.g., on account deletion)."""
    for p in [_model_path(user_id), _meta_path(user_id)]:
        if p.exists():
            p.unlink()
