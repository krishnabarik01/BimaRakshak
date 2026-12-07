from typing import Optional
from app.schemas.damage import PayoutCalculationResponse


def calculate_partial_damage_payout(
    sum_insured: float,
    assessed_damage_pct: float,
    min_damage_threshold_pct: float = 15.0,
    deductible_pct: float = 5.0,
    policy_factor: float = 1.0,
    remaining_sum_insured: Optional[float] = None,
    deductible_scope: str = "PER_POLICY",
    deductible_already_applied: bool = False,
    confidence: float = 0.80,
) -> PayoutCalculationResponse:
    """Compute proportional crop damage payout subject to threshold, deductible scope, and remaining cover."""
    sum_insured = max(0.0, float(sum_insured))
    cap_limit = (
        max(0.0, float(remaining_sum_insured))
        if remaining_sum_insured is not None
        else sum_insured
    )
    assessed_damage_pct = max(0.0, min(100.0, float(assessed_damage_pct)))
    min_damage_threshold_pct = max(0.0, min(100.0, float(min_damage_threshold_pct)))
    deductible_pct = max(0.0, min(100.0, float(deductible_pct)))
    policy_factor = max(0.1, float(policy_factor))

    apply_deductible = not (deductible_scope == "PER_POLICY" and deductible_already_applied)
    effective_deductible_pct = deductible_pct if apply_deductible else 0.0

    if assessed_damage_pct < min_damage_threshold_pct:
        return PayoutCalculationResponse(
            eligible=False,
            reason=(
                f"Assessed damage ({assessed_damage_pct:.1f}%) is below the policy minimum "
                f"threshold of {min_damage_threshold_pct:.1f}%."
            ),
            sum_insured=round(sum_insured, 2),
            assessed_damage_pct=round(assessed_damage_pct, 2),
            min_damage_threshold_pct=round(min_damage_threshold_pct, 2),
            deductible_pct=round(effective_deductible_pct, 2),
            policy_factor=round(policy_factor, 2),
            gross_payout=0.0,
            deductible_amount=0.0,
            net_payout=0.0,
            remaining_sum_insured=round(cap_limit, 2),
            deductible_applied=False,
            capped_by_remaining=False,
            indicative_min_payout=0.0,
            indicative_max_payout=0.0,
        )

    gross_payout = round(sum_insured * (assessed_damage_pct / 100.0) * policy_factor, 2)
    deductible_amount = round(sum_insured * (effective_deductible_pct / 100.0), 2)
    raw_net = max(0.0, gross_payout - deductible_amount)
    capped_by_remaining = raw_net > cap_limit
    net_payout = round(min(cap_limit, raw_net), 2)

    spread = max(0.10, min(0.35, 1.0 - max(0.3, min(0.95, float(confidence)))))
    indicative_min = round(max(0.0, net_payout * (1.0 - spread)), 2) if net_payout > 0 else 0.0
    indicative_max = round(min(cap_limit, net_payout * (1.0 + spread)), 2) if net_payout > 0 else 0.0

    reason = (
        f"Indicative only ({assessed_damage_pct:.1f}% assessed >= {min_damage_threshold_pct:.1f}% threshold). "
        "Final amount depends on policy terms and official assessment guidelines."
    )
    if not apply_deductible and deductible_pct > 0:
        reason += " Policy deductible already applied on an earlier claim."
    if capped_by_remaining:
        reason += f" Capped at remaining sum insured (INR {cap_limit:,.2f})."

    return PayoutCalculationResponse(
        eligible=True,
        reason=reason,
        sum_insured=round(sum_insured, 2),
        assessed_damage_pct=round(assessed_damage_pct, 2),
        min_damage_threshold_pct=round(min_damage_threshold_pct, 2),
        deductible_pct=round(effective_deductible_pct, 2),
        policy_factor=round(policy_factor, 2),
        gross_payout=gross_payout,
        deductible_amount=deductible_amount,
        net_payout=net_payout,
        remaining_sum_insured=round(cap_limit, 2),
        deductible_applied=apply_deductible and deductible_amount > 0,
        capped_by_remaining=capped_by_remaining,
        indicative_min_payout=indicative_min,
        indicative_max_payout=indicative_max,
    )
