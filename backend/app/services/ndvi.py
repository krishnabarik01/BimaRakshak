from abc import ABC, abstractmethod
import hashlib
from typing import Any, Dict


class NDVIProvider(ABC):
    @abstractmethod
    def get_ndvi_analysis(
        self,
        latitude: float,
        longitude: float,
        crop_type: str,
        claimed_damage_pct: float = 0.0,
    ) -> Dict[str, Any]:
        """Return NDVI score and vegetation anomaly metrics for a farm coordinate."""


class MockSentinelNDVIProvider(NDVIProvider):
    """Pluggable Sentinel-2 / MODIS NDVI provider (mocked deterministically for demo)."""

    def get_ndvi_analysis(
        self,
        latitude: float,
        longitude: float,
        crop_type: str,
        claimed_damage_pct: float = 0.0,
    ) -> Dict[str, Any]:
        digest = hashlib.sha256(f"{latitude:.4f}:{longitude:.4f}:{crop_type}".encode()).digest()
        baseline_ndvi = round(0.68 + (digest[0] % 16) / 100.0, 3)

        # Blend location signature with stress hint so genuine claims show matching NDVI dip
        stress_ratio = min(0.75, max(0.05, (claimed_damage_pct / 100.0) * 0.65 + (digest[1] % 20) / 100.0))
        observed_ndvi = round(max(0.12, baseline_ndvi * (1.0 - stress_ratio)), 3)
        ndvi_drop_pct = round(max(0.0, ((baseline_ndvi - observed_ndvi) / baseline_ndvi) * 100.0), 2)

        return {
            "provider": "Sentinel-2 L2A (Pluggable Mock Provider)",
            "baseline_ndvi": baseline_ndvi,
            "observed_ndvi": observed_ndvi,
            "ndvi_drop_pct": ndvi_drop_pct,
            "cloud_cover_pct": int(digest[2] % 18),
        }


def get_ndvi_provider() -> NDVIProvider:
    return MockSentinelNDVIProvider()
