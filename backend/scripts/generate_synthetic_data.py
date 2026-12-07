"""
Generate a realistic, overlapping synthetic crop insurance claims dataset for training
BimaRakshak AI's calibrated XGBoost fraud classifier and Isolation Forest anomaly detector.
Includes 12 signals (with weather-adjusted cluster rate, graded EXIF mismatch, and shared identity),
correlated features, hard negatives, hard positives, and 4% label noise.
"""
from pathlib import Path
import numpy as np
import pandas as pd


def generate_dataset(n_samples: int = 4500, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    n_fraud = int(n_samples * 0.18)
    n_genuine = n_samples - n_fraud

    # --- GENUINE CLAIMS ---
    g_weather = np.clip(rng.beta(3.2, 2.0, n_genuine), 0.12, 0.98)
    g_damage = np.clip(18.0 + g_weather * 62.0 + rng.normal(0, 14.0, n_genuine), 10.0, 96.0)
    g_amount_ratio = np.clip((g_damage / 100.0) * rng.normal(0.92, 0.12, n_genuine), 0.10, 1.05)
    g_days = rng.integers(15, 155, n_genuine)
    g_prior = rng.choice([0, 1, 2, 3], size=n_genuine, p=[0.64, 0.24, 0.09, 0.03])
    g_dup = rng.choice([0, 1], size=n_genuine, p=[0.985, 0.015])
    g_dist = np.abs(rng.normal(0.7, 1.2, n_genuine))
    g_overlap = rng.choice([0, 1], size=n_genuine, p=[0.98, 0.02])
    g_cluster = np.clip(0.08 + 0.45 * g_weather + rng.normal(0, 0.10, n_genuine), 0.03, 0.88)
    g_exif = np.clip(rng.choice([0.0, 0.15, 0.45], size=n_genuine, p=[0.74, 0.21, 0.05]), 0.0, 1.0)
    g_shared = rng.choice([0, 1, 2], size=n_genuine, p=[0.93, 0.06, 0.01])
    g_label = np.zeros(n_genuine, dtype=int)

    # Hard negatives (~15% of genuine): legitimate edge cases
    hn_n = int(n_genuine * 0.15)
    hn_idx = rng.choice(n_genuine, size=hn_n, replace=False)
    for i in hn_idx[: hn_n // 3]:
        g_dist[i] = float(rng.uniform(7.0, 32.0))
    for i in hn_idx[hn_n // 3 : (2 * hn_n) // 3]:
        g_days[i] = int(rng.integers(3, 14))
        g_weather[i] = float(rng.uniform(0.65, 0.95))
    for i in hn_idx[(2 * hn_n) // 3 :]:
        # Real severe storm -> legitimate village cluster + gallery photo
        g_cluster[i] = float(rng.uniform(0.55, 0.90))
        g_weather[i] = float(rng.uniform(0.72, 0.96))
        g_exif[i] = float(rng.choice([0.15, 0.30]))

    g_wx_adj_cluster = np.clip(g_cluster * (1.0 - g_weather), 0.0, 1.0)

    # --- FRAUDULENT CLAIMS ---
    f_weather = np.clip(rng.beta(1.8, 3.2, n_fraud), 0.05, 0.85)
    f_damage = np.clip(52.0 + rng.normal(20.0, 16.0, n_fraud), 22.0, 99.0)
    f_amount_ratio = np.clip((f_damage / 100.0) * rng.normal(1.04, 0.14, n_fraud), 0.35, 1.35)
    f_days = rng.choice(
        np.concatenate([rng.integers(1, 15, 12), rng.integers(15, 120, 8)]),
        size=n_fraud,
    )
    f_prior = rng.choice([0, 1, 2, 3, 4, 5], size=n_fraud, p=[0.10, 0.22, 0.28, 0.22, 0.12, 0.06])
    f_dup = rng.choice([0, 1], size=n_fraud, p=[0.58, 0.42])
    f_dist = np.abs(rng.normal(13.5, 10.5, n_fraud))
    f_overlap = rng.choice([0, 1], size=n_fraud, p=[0.62, 0.38])
    f_cluster = np.clip(rng.uniform(0.28, 0.92, n_fraud), 0.08, 0.96)
    f_exif = np.clip(rng.choice([0.15, 0.45, 0.75, 0.95], size=n_fraud, p=[0.25, 0.28, 0.27, 0.20]), 0.0, 1.0)
    f_shared = rng.choice([0, 1, 2, 3], size=n_fraud, p=[0.52, 0.26, 0.14, 0.08])
    f_label = np.ones(n_fraud, dtype=int)

    # Hard positives (~18% of fraud): stealth fraud clean on most signals
    hp_n = int(n_fraud * 0.18)
    hp_idx = rng.choice(n_fraud, size=hp_n, replace=False)
    for i in hp_idx:
        f_weather[i] = float(rng.uniform(0.35, 0.72))
        f_days[i] = int(rng.integers(25, 110))
        f_dist[i] = float(rng.uniform(0.2, 3.2))
        f_dup[i] = 0
        f_overlap[i] = 0
        f_shared[i] = 0
        f_prior[i] = int(rng.choice([1, 2]))
        f_amount_ratio[i] = float(rng.uniform(0.68, 0.95))

    f_wx_adj_cluster = np.clip(f_cluster * (1.0 - f_weather), 0.0, 1.0)

    y = np.concatenate([g_label, f_label])
    flip_mask = rng.random(len(y)) < 0.04
    y = np.where(flip_mask, 1 - y, y)

    df = pd.DataFrame(
        {
            "claim_amount_ratio": np.round(np.concatenate([g_amount_ratio, f_amount_ratio]), 4),
            "claimed_damage_pct": np.round(np.concatenate([g_damage, f_damage]), 2),
            "weather_severity_score": np.round(np.concatenate([g_weather, f_weather]), 4),
            "days_since_policy_start": np.concatenate([g_days, f_days]).astype(int),
            "prior_claims_count": np.concatenate([g_prior, f_prior]).astype(int),
            "duplicate_image_match": np.concatenate([g_dup, f_dup]).astype(int),
            "location_distance_km": np.round(np.concatenate([g_dist, f_dist]), 2),
            "multi_insurer_overlap": np.concatenate([g_overlap, f_overlap]).astype(int),
            "village_cluster_claim_rate": np.round(np.concatenate([g_cluster, f_cluster]), 4),
            "weather_adjusted_cluster_rate": np.round(np.concatenate([g_wx_adj_cluster, f_wx_adj_cluster]), 4),
            "exif_mismatch": np.round(np.concatenate([g_exif, f_exif]), 3),
            "shared_identity_count": np.concatenate([g_shared, f_shared]).astype(int),
            "is_fraud": y.astype(int),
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
