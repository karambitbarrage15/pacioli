from app.services.generator import generate_trade_feeds


def test_generator_is_deterministic():
    ds1 = generate_trade_feeds(fund_code="FT-USCORE", trade_count=200, seed=123, break_rate=0.10, malformed_count=4)
    ds2 = generate_trade_feeds(fund_code="FT-USCORE", trade_count=200, seed=123, break_rate=0.10, malformed_count=4)
    assert ds1.internal_trades == ds2.internal_trades
    assert ds1.custodian_trades == ds2.custodian_trades
    assert ds1.ground_truth_breaks == ds2.ground_truth_breaks
    assert ds1.summary["malformed_injected"] == 4
    assert ds1.summary["total_labeled_breaks"] > 0
