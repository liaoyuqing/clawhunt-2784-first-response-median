"""可注入时钟。

业务代码只通过 ``Clock`` 读取当前时间；测试与构造数据脚本使用 ``ControllableClock``
拨动时间，避免任何裸调系统时钟导致统计口径漂移。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Protocol, runtime_checkable

UTC = timezone.utc


def as_utc(moment: datetime) -> datetime:
    """把任意时间归一为带时区的 UTC 时间；无时区的时间按 UTC 解释。"""
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


@runtime_checkable
class Clock(Protocol):
    """读取当前时间的唯一入口。"""

    def now(self) -> datetime:
        ...


class SystemClock:
    """生产时钟：返回带时区的 UTC 时间。"""

    __slots__ = ()

    def now(self) -> datetime:
        return as_utc(datetime.now(UTC))


class ControllableClock:
    """可控时钟夹具：测试与构造数据脚本用它拨动时间。

    ``set`` 跳到指定时刻，``advance`` 按增量前进，两者都返回当前时刻。
    """

    __slots__ = ("_moment",)

    def __init__(self, start: datetime) -> None:
        self._moment = as_utc(start)

    def now(self) -> datetime:
        return self._moment

    def set(self, moment: datetime) -> datetime:
        self._moment = as_utc(moment)
        return self._moment

    def advance(self, *, hours: float = 0.0, minutes: float = 0.0) -> datetime:
        self._moment = self._moment + timedelta(hours=hours, minutes=minutes)
        return self._moment
