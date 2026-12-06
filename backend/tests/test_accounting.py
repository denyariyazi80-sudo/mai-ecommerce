from app.fee_policy_helpers import calculate_marketplace_fee


def test_marketplace_fee_calculation_uses_basis_points_and_rupiah_rounding():
    assert calculate_marketplace_fee(100_000, 100) == 1_000
    assert calculate_marketplace_fee(100_000, 250) == 2_500
    assert calculate_marketplace_fee(99_999, 100) == 1_000


def test_marketplace_fee_rejects_invalid_values():
    import pytest

    with pytest.raises(ValueError):
        calculate_marketplace_fee(-1, 100)
    with pytest.raises(ValueError):
        calculate_marketplace_fee(100_000, 1001)
