def calculate_marketplace_fee(amount_idr: int, fee_rate_bps: int) -> int:
    """Calculate a rounded-to-rupiah fee using basis points (100 bps = 1%)."""
    if amount_idr < 0:
        raise ValueError("amount_idr cannot be negative")
    if not 0 <= fee_rate_bps <= 1000:
        raise ValueError("fee_rate_bps must be between 0 and 1000")
    return (amount_idr * fee_rate_bps + 5_000) // 10_000
