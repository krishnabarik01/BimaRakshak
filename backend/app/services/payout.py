from app.schemas.damage import PayoutCalculationResponse


def calculate_partial_damage_payout(
    sum_insured: float,
    assessed_damage_pct: float,
    min_damage_threshold_pct: float = 15.0,
    deductible_pct: float = 5.0,
    policy_factor: float = 1.0,
) -> PayoutCalculationResponse:
    """Compute proportional crop damage payout subject to threshold and deductible."""
    sum_insured = max(0.0, float(sum_insured))
    assessed_damage_pct = max(0.0, min(100.0, float(assessed_damage_pct)))
    min_damage_threshold_pct = max(0.0, min(100.0, float(min_damage_threshold_pct)))
    deductible_pct = max(0.0, min(100.0, float(deductible_pct)))
    policy_factor = max(0.1, float(policy_factor))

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
            deductible_pct=round(deductible_pct, 2),
            policy_factor=round(policy_factor, 2),
            gross_payout=0.0,
            deductible_amount=0.0,
            net_payout=0.0,
        )

    gross_payout = round(sum_insured * (assessed_damage_pct / 100.0) * policy_factor, 2)
    deductible_amount = round(sum_insured * (deductible_pct / 100.0), 2)
    net_payout = round(max(0.0, min(sum_insured, gross_payout - deductible_amount)), 2)

    return PayoutCalculationResponse(
        eligible=True,
        reason=(
            f"Eligible for partial damage compensation ({assessed_damage_pct:.1f}% assessed >= "
            f"{min_damage_threshold_pct:.1f}% threshold)."
        ),
        sum_insured=round(sum_insured, 2),
        assessed_damage_pct=round(assessed_damage_pct, 2),
        min_damage_threshold_pct=round(min_damage_threshold_pct, 2),
        deductible_pct=round(deductible_pct, 2),
        policy_factor=round(policy_factor, 2),
        gross_payout=gross_payout,
        deductible_amount=deductible_amount,
        net_payout=net_payout,
    )
