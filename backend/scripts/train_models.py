"""
Train calibrated XGBoost fraud classifier (5-fold stratified CV + isotonic calibration)
and Isolation Forest anomaly detector on synthetic claims data.
Saves artifacts & full validation metrics to backend/app/ml/artifacts/.
"""
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import IsolationForest
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    classification_report,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from scripts.generate_synthetic_data import generate_dataset

FEATURE_COLUMNS = [
    "claim_amount_ratio",
    "claimed_damage_pct",
    "weather_severity_score",
    "days_since_policy_start",
    "prior_claims_count",
    "duplicate_image_match",
    "location_distance_km",
    "multi_insurer_overlap",
    "village_cluster_claim_rate",
    "weather_adjusted_cluster_rate",
    "exif_mismatch",
    "shared_identity_count",
]


def _make_xgb() -> XGBClassifier:
    return XGBClassifier(
        n_estimators=140,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_lambda=1.5,
        eval_metric="logloss",
        random_state=42,
    )


def train_and_save(regenerate_csv: bool = True) -> dict:
    artifacts_dir = Path(__file__).resolve().parents[1] / "app" / "ml" / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    csv_path = artifacts_dir / "synthetic_claims.csv"

    if regenerate_csv or not csv_path.exists():
        df = generate_dataset()
        df.to_csv(csv_path, index=False)
    else:
        df = pd.read_csv(csv_path)

    X = df[FEATURE_COLUMNS].values
    y = df["is_fraud"].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # 1. Stratified 5-Fold Cross-Validation on training set
    threshold = 0.50
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    fold_roc_aucs, fold_pr_aucs, fold_precisions, fold_recalls = [], [], [], []

    for tr_idx, va_idx in skf.split(X_train, y_train):
        fold_scaler = StandardScaler()
        X_tr_s = fold_scaler.fit_transform(X_train[tr_idx])
        X_va_s = fold_scaler.transform(X_train[va_idx])

        fold_model = CalibratedClassifierCV(_make_xgb(), method="isotonic", cv=3)
        fold_model.fit(X_tr_s, y_train[tr_idx])
        va_prob = fold_model.predict_proba(X_va_s)[:, 1]
        va_pred = (va_prob >= threshold).astype(int)

        fold_roc_aucs.append(roc_auc_score(y_train[va_idx], va_prob))
        fold_pr_aucs.append(average_precision_score(y_train[va_idx], va_prob))
        fold_precisions.append(precision_score(y_train[va_idx], va_pred, zero_division=0))
        fold_recalls.append(recall_score(y_train[va_idx], va_pred, zero_division=0))

    # 2. Fit production scaler, raw XGB (for SHAP TreeExplainer), and calibrated XGB
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    xgb_raw = _make_xgb()
    xgb_raw.fit(X_train_scaled, y_train)

    xgb_calibrated = CalibratedClassifierCV(_make_xgb(), method="isotonic", cv=5)
    xgb_calibrated.fit(X_train_scaled, y_train)

    y_prob = xgb_calibrated.predict_proba(X_test_scaled)[:, 1]
    y_pred = (y_prob >= threshold).astype(int)
    test_roc_auc = float(roc_auc_score(y_test, y_prob))
    test_pr_auc = float(average_precision_score(y_test, y_prob))
    test_brier = float(brier_score_loss(y_test, y_prob))
    test_prec = float(precision_score(y_test, y_pred, zero_division=0))
    test_rec = float(recall_score(y_test, y_pred, zero_division=0))

    print(
        f"5-Fold CV ROC-AUC: {np.mean(fold_roc_aucs):.4f} (+/- {np.std(fold_roc_aucs):.4f}) | "
        f"PR-AUC: {np.mean(fold_pr_aucs):.4f}"
    )
    print(
        f"Test Calibrated ROC-AUC: {test_roc_auc:.4f} | PR-AUC: {test_pr_auc:.4f} | "
        f"Brier: {test_brier:.4f} | Precision@{threshold}: {test_prec:.3f} | Recall@{threshold}: {test_rec:.3f}"
    )
    print(classification_report(y_test, y_pred, digits=3))

    # Verify every feature has non-zero importance
    importances = {
        col: round(float(imp), 4)
        for col, imp in zip(FEATURE_COLUMNS, xgb_raw.feature_importances_)
    }
    zero_features = [col for col, imp in importances.items() if imp <= 0.0]
    if zero_features:
        raise ValueError(f"Zero-importance features detected: {zero_features}")

    # 3. Isolation Forest trained on genuine scaled claims
    X_genuine_scaled = X_train_scaled[y_train == 0]
    iso = IsolationForest(
        n_estimators=120,
        contamination=0.08,
        random_state=42,
    )
    iso.fit(X_genuine_scaled)

    joblib.dump(xgb_raw, artifacts_dir / "xgb_fraud_model.joblib")
    joblib.dump(xgb_calibrated, artifacts_dir / "xgb_calibrated_model.joblib")
    joblib.dump(iso, artifacts_dir / "iso_forest_model.joblib")
    joblib.dump(scaler, artifacts_dir / "scaler.joblib")

    meta = {
        "feature_columns": FEATURE_COLUMNS,
        "feature_importances": importances,
        "calibration_method": "isotonic",
        "threshold": threshold,
        "roc_auc": round(test_roc_auc, 4),
        "pr_auc": round(test_pr_auc, 4),
        "brier_score": round(test_brier, 4),
        "cv_metrics": {
            "n_splits": 5,
            "roc_auc_mean": round(float(np.mean(fold_roc_aucs)), 4),
            "roc_auc_std": round(float(np.std(fold_roc_aucs)), 4),
            "pr_auc_mean": round(float(np.mean(fold_pr_aucs)), 4),
            "precision_at_threshold": round(float(np.mean(fold_precisions)), 4),
            "recall_at_threshold": round(float(np.mean(fold_recalls)), 4),
        },
        "test_metrics": {
            "roc_auc": round(test_roc_auc, 4),
            "pr_auc": round(test_pr_auc, 4),
            "brier_score": round(test_brier, 4),
            "precision_at_threshold": round(test_prec, 4),
            "recall_at_threshold": round(test_rec, 4),
        },
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
    }
    (artifacts_dir / "feature_meta.json").write_text(
        json.dumps(meta, indent=2),
        encoding="utf-8",
    )
    print(f"Saved calibrated ML artifacts & CV metrics to {artifacts_dir}")
    return meta


if __name__ == "__main__":
    train_and_save()
