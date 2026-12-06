from app.services.payout import calculate_partial_damage_payout


def test_partial_damage_30_percent_proportional_zero_deductible():
    res = calculate_partial_damage_payout(
        sum_insured=20000.0,
        assessed_damage_pct=30.0,
        min_damage_threshold_pct=10.0,
        deductible_pct=0.0,
        policy_factor=1.0,
    )
    assert res.eligible is True
    assert res.gross_payout == 6000.0
    assert res.net_payout == 6000.0


def test_partial_damage_below_threshold_is_ineligible():
    res = calculate_partial_damage_payout(
        sum_insured=40000.0,
        assessed_damage_pct=12.0,
        min_damage_threshold_pct=15.0,
        deductible_pct=5.0,
        policy_factor=1.0,
    )
    assert res.eligible is False
    assert res.net_payout == 0.0


def test_partial_damage_with_deductible_and_factor():
    res = calculate_partial_damage_payout(
        sum_insured=50000.0,
        assessed_damage_pct=40.0,
        min_damage_threshold_pct=15.0,
        deductible_pct=5.0,
        policy_factor=1.0,
    )
    assert res.eligible is True
    assert res.gross_payout == 20000.0
    assert res.deductible_amount == 2500.0
    assert res.net_payout == 17500.0
