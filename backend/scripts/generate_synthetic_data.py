"""
Generate a realistic synthetic crop insurance claims dataset for training
BimaRakshak AI's XGBoost fraud classifier and Isolation Forest anomaly detector.
"""
from pathlib import Path
import numpy as np
import pandas as pd


def generate_dataset(n_samples: int = 3000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    # 82% genuine claims, 18% fraudulent/anomalous claims
    n_fraud = int(n_samples * 0.18)
    n_genuine = n_samples - n_fraud

    # Genuine claims
    g_weather = rng.uniform(0.38, 0.96, n_genuine)
    g_damage = np.clip(g_weather * 85 + rng.normal(0, 10, n_genuine), 15, 95)
    g_amount_ratio = np.clip((g_damage / 100.0) * rng.uniform(0.85, 1.05, n_genuine), 0.15, 1.0)
    g_days = rng.integers(18, 145, n_genuine)
    g_prior = rng.choice([0, 1, 2], size=n_genuine, p=[0.68, 0.24, 0.08])
    g_dup = rng.choice([0, 1], size=n_genuine, p=[0.99, 0.01])
    g_dist = np.abs(rng.normal(0.6, 0.9, n_genuine))
    g_overlap = np.zeros(n_genuine, dtype=int)
    g_cluster = rng.uniform(0.05, 0.38, n_genuine)
    g_exif = rng.choice([0, 1], size=n_genuine, p=[0.96, 0.04])
    g_label = np.zeros(n_genuine, dtype=int)

    # Fraudulent / suspicious claims
    f_weather = rng.uniform(0.05, 0.55, n_fraud)
    f_damage = rng.uniform(55, 99, n_fraud)
    f_amount_ratio = rng.uniform(0.75, 1.15, n_fraud)
    f_days = rng.choice(
        np.concatenate([rng.integers(1, 14, 15), rng.integers(15, 90, 5)]),
        size=n_fraud,
    )
    f_prior = rng.choice([1, 2, 3, 4, 5], size=n_fraud, p=[0.15, 0.25, 0.30, 0.20, 0.10])
    f_dup = rng.choice([0, 1], size=n_fraud, p=[0.52, 0.48])
    f_dist = rng.uniform(4.5, 45.0, n_fraud)
    f_overlap = rng.choice([0, 1], size=n_fraud, p=[0.55, 0.45])
    f_cluster = rng.uniform(0.35, 0.92, n_fraud)
    f_exif = rng.choice([0, 1], size=n_fraud, p=[0.40, 0.60])
    f_label = np.ones(n_fraud, dtype=int)

    df = pd.DataFrame(
        {
            "claim_amount_ratio": np.concatenate([g_amount_ratio, f_amount_ratio]),
            "claimed_damage_pct": np.concatenate([g_damage, f_damage]),
            "weather_severity_score": np.concatenate([g_weather, f_weather]),
            "days_since_policy_start": np.concatenate([g_days, f_days]),
            "prior_claims_count": np.concatenate([g_prior, f_prior]),
            "duplicate_image_match": np.concatenate([g_dup, f_dup]),
            "location_distance_km": np.concatenate([g_dist, f_dist]),
            "multi_insurer_overlap": np.concatenate([g_overlap, f_overlap]),
            "village_cluster_claim_rate": np.concatenate([g_cluster, f_cluster]),
            "exif_mismatch": np.concatenate([g_exif, f_exif]),
            "is_fraud": np.concatenate([g_label, f_label]),
        }
    )

    return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def main() -> None:
    out_dir = Path(__file__).resolve().parents[1] / "app" / "ml" / "artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "synthetic_claims.csv"
    df = generate_dataset()
    df.to_csv(out_csv, index=False)
    print(f"Generated {len(df)} synthetic claims -> {out_csv} (fraud rate={df['is_fraud'].mean():.2%})")


if __name__ == "__main__":
    main()
