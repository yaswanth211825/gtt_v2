"""Unit tests for shared.rules.buffer."""

import shared.rules.buffer as buffer_rules
from shared.rules.buffer import adjust_stoploss, adjust_target, apply_buffer, get_buffer
from shared.signal.types import RawSignal


def _reset_buffer_table_cache() -> None:
    buffer_rules._BUFFER_TABLE_CACHE = None


def test_get_buffer_tiers_default_table() -> None:
    _reset_buffer_table_cache()
    assert get_buffer(100) == 3.0
    assert get_buffer(199.99) == 3.0
    assert get_buffer(200) == 4.0
    assert get_buffer(299.99) == 4.0
    assert get_buffer(300) == 5.0
    assert get_buffer(399.99) == 5.0
    assert get_buffer(400) == 5.0
    assert get_buffer(999) == 5.0


def test_adjust_stoploss_always_uses_fixed_3_points() -> None:
    assert adjust_stoploss(185, "BUY", 120) == 182.0
    assert adjust_stoploss(185, "BUY", 520) == 182.0
    assert adjust_stoploss(215, "SELL", 120) == 218.0
    assert adjust_stoploss(215, "SELL", 520) == 218.0


def test_adjust_target_uses_tier_buffer() -> None:
    _reset_buffer_table_cache()
    assert adjust_target(250, "BUY", 150) == 247.0  # 3-pt tier
    assert adjust_target(250, "BUY", 250) == 246.0  # 4-pt tier
    assert adjust_target(250, "BUY", 350) == 245.0  # 5-pt tier
    assert adjust_target(250, "SELL", 250) == 254.0


def _make_signal(**kwargs) -> RawSignal:
    defaults = {
        "action": "BUY",
        "underlying": "NIFTY",
        "strike": 24000,
        "option_type": "CE",
        "entry_low": 200.0,
        "stoploss": 185.0,
        "targets": [250.0, 300.0],
        "quantity_lots": 1,
        "redis_message_id": "test-1",
    }
    defaults.update(kwargs)
    return RawSignal(**defaults)


def test_apply_buffer_buy_above() -> None:
    _reset_buffer_table_cache()
    sig = _make_signal()
    adj = apply_buffer(sig)
    assert adj.trade_type == "BUY_ABOVE"
    assert adj.entry_low_adj == 200.0
    assert adj.entry_price == 200.0
    assert adj.stoploss_adj == 182.0
    assert adj.targets_adj == [246.0, 296.0]


def test_apply_buffer_ranging_uses_midpoint_entry_price() -> None:
    _reset_buffer_table_cache()
    sig = _make_signal(entry_low=200.0, entry_high=210.0)
    adj = apply_buffer(sig)
    assert adj.trade_type == "RANGING"
    assert adj.entry_low_adj == 200.0
    assert adj.entry_high_adj == 210.0
    assert adj.entry_price == 205.0


def test_apply_buffer_does_not_mutate_raw() -> None:
    _reset_buffer_table_cache()
    sig = _make_signal()
    adj = apply_buffer(sig)
    assert adj.raw.entry_low == 200.0
    assert adj.entry_low_adj == 200.0
