"""Missed entry guard — skip GTT placement when the move is already done."""
import redis.asyncio as aioredis
import structlog
from ..signal.types import AdjustedSignal

log = structlog.get_logger()


def _entry_zone_touched(adj: AdjustedSignal, ltp: float) -> bool:
    """Entry-zone gate used by missed-entry checks.

    For ranged entries, price must be inside [entry_low_adj, entry_high_adj].
    For non-ranged entries, keep the existing BUY_ABOVE-style proximity gate
    used elsewhere in the system (entry_low_adj + 5 points).
    """
    if adj.entry_high_adj is not None:
        return adj.entry_low_adj <= ltp <= adj.entry_high_adj

    synthetic_high = adj.entry_low_adj + 5
    return ltp <= synthetic_high


async def check_missed_entry(
    adj: AdjustedSignal, redis: aioredis.Redis
) -> tuple[bool, str]:
    """
    Returns (can_place, reason).
        Blocks if:
        - BUY: entry zone already touched AND LTP already >= targets_adj[0]
            (trade already hit target after entry-zone condition)
    - BUY: LTP already <= stoploss_adj    (would enter into a loss immediately)
    If LTP not available, allows (can't verify, don't block).
    """
    if not adj.instrument_key:
        return True, ""

    raw_ltp = await redis.get(f"ltp:{adj.instrument_key}")
    if raw_ltp is None:
        return True, ""

    ltp = float(raw_ltp)
    action = adj.raw.action
    entry_touched = _entry_zone_touched(adj, ltp)

    if action == "BUY":
        if entry_touched and adj.targets_adj and ltp >= adj.targets_adj[0]:
            reason = f"ltp={ltp} already_above_target={adj.targets_adj[0]}"
            log.warning("missed_entry_target_already_hit", reason=reason)
            return False, reason
        if ltp <= adj.stoploss_adj:
            reason = f"ltp={ltp} already_below_stoploss={adj.stoploss_adj}"
            log.warning("missed_entry_below_stoploss", reason=reason)
            return False, reason
    elif action == "SELL":
        if entry_touched and adj.targets_adj and ltp <= adj.targets_adj[0]:
            reason = f"ltp={ltp} already_below_target={adj.targets_adj[0]}"
            log.warning("missed_entry_target_already_hit", reason=reason)
            return False, reason
        if ltp >= adj.stoploss_adj:
            reason = f"ltp={ltp} already_above_stoploss={adj.stoploss_adj}"
            return False, reason

    return True, ""
