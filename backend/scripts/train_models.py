"""
Train XGBoost fraud classifier + Isolation Forest anomaly detector on synthetic claims data
and persist artifacts with joblib inside backend/app/ml/artifacts/.
"""
import json
from pathlib import Path
import joblib
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.model_selection import train_test_split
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
    "exif_mismatch",
]


def train_and_save() -> None:
    artifacts_dir = Path(__file__).resolve().parents[1] / "app" / "ml" / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    csv_path = artifacts_dir / "synthetic_claims.csv"

    if csv_path.exists():
        df = pd.read_csv(csv_path)
    else:
        df = generate_dataset()
        df.to_csv(csv_path, index=False)

    X = df[FEATURE_COLUMNS].values
    y = df["is_fraud"].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    xgb = XGBClassifier(
        n_estimators=160,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="logloss",
        random_state=42,
    )
    xgb.fit(X_train_scaled, y_train)

    y_prob = xgb.predict_proba(X_test_scaled)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)
    auc = roc_auc_score(y_test, y_prob)
    print(f"XGBoost ROC-AUC: {auc:.4f}")
    print(classification_report(y_test, y_pred, digits=3))

    # Train Isolation Forest on genuine claims so anomalies stand out cleanly
    X_genuine_scaled = X_train_scaled[y_train == 0]
    iso = IsolationForest(
        n_estimators=120,
        contamination=0.08,
        random_state=42,
    )
    iso.fit(X_genuine_scaled)

    joblib.dump(xgb, artifacts_dir / "xgb_fraud_model.joblib")
    joblib.dump(iso, artifacts_dir / "iso_forest_model.joblib")
    joblib.dump(scaler, artifacts_dir / "scaler.joblib")

    importances = {
        col: round(float(imp), 4)
        for col, imp in zip(FEATURE_COLUMNS, xgb.feature_importances_)
    }
    meta = {
        "feature_columns": FEATURE_COLUMNS,
        "feature_importances": importances,
        "roc_auc": round(float(auc), 4),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
    }
    (artifacts_dir / "feature_meta.json").write_text(
        json.dumps(meta, indent=2),
        encoding="utf-8",
    )
    print(f"Saved ML artifacts to {artifacts_dir}")


if __name__ == "__main__":
    train_and_save()
