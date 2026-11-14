from datetime import datetime
from zoneinfo import ZoneInfo

BRAZIL_TZ = ZoneInfo("America/Sao_Paulo")


def now_brazil() -> datetime:
    return datetime.now(BRAZIL_TZ)
