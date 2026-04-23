"""Publish human-readable activity events to Redis for dashboard live streaming."""
from datetime import datetime
from zoneinfo import ZoneInfo

ACTIVITY_CHANNEL = "system:activity"
_IST = ZoneInfo("Asia/Kolkata")

_ICONS = {
    "OK":    "✅",
    "BLOCK": "🚫",
    "SKIP":  "⏭",
    "WARN":  "⚠️",
    "ERROR": "❌",
    "INFO":  "ℹ️",
}


async def log_event(redis, level: str, message: str) -> None:
    """Publish one human-readable line. Never raises — logging must not kill main flow."""
    if redis is None:
        return
    try:
        ts = datetime.now(_IST).strftime("%H:%M:%S")
        icon = _ICONS.get(level.upper(), "•")
        text = f"{icon} {ts}  {message}"
        await redis.publish(ACTIVITY_CHANNEL, text)
        await redis.lpush("system:activity:history", text)
        await redis.ltrim("system:activity:history", 0, 299)
    except Exception:
        pass
