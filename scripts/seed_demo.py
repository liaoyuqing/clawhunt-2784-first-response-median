"""构造数据脚本：建表、按可控时钟写入 6 条虚构需求与联系记录，并打印统计结果。

用法：
    python scripts/seed_demo.py
    python scripts/seed_demo.py --database-url sqlite+pysqlite:///./var/demo.sqlite3
    python scripts/seed_demo.py --json-out docs/evidence/seed-result.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.clock import ControllableClock  # noqa: E402
from app.config import Settings  # noqa: E402
from app.db import build_engine, build_session_factory, create_schema  # noqa: E402
from app.demo_data import (  # noqa: E402
    ANALYSIS_TIME,
    build_demo_dataset,
    describe_dataset,
    reset_demo_dataset,
)
from app.schemas import RequirementResponseStats  # noqa: E402
from app.services.response_metrics import compute_response_metrics  # noqa: E402

SQLITE_PREFIX = "sqlite+pysqlite:///"


def prepare_sqlite_directory(database_url: str) -> None:
    """本地 SQLite 文件库先把目录建好，避免首次运行报无法打开数据库。"""
    if not database_url.startswith(SQLITE_PREFIX):
        return
    target = database_url[len(SQLITE_PREFIX):]
    if not target or target.startswith(":memory:"):
        return
    path = Path(target)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)


def format_hours(value: float | None) -> str:
    return "-" if value is None else format(value, ".2f")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="构造 6 条虚构需求并输出响应时长统计")
    parser.add_argument(
        "--database-url",
        default=None,
        help="数据库连接串；默认取 DATABASE_URL，未设置时用本地 SQLite 文件",
    )
    parser.add_argument("--json-out", default=None, help="把构造与统计结果写成 JSON 文件")
    args = parser.parse_args(argv)

    settings = (
        Settings.from_env()
        if args.database_url is None
        else Settings(database_url=args.database_url)
    )
    prepare_sqlite_directory(settings.database_url)

    engine = build_engine(settings.database_url)
    create_schema(engine)
    session_factory = build_session_factory(engine)
    clock = ControllableClock(ANALYSIS_TIME)

    with session_factory() as session:
        reset_demo_dataset(session)
        build_demo_dataset(session, clock)
        metrics = compute_response_metrics(
            session,
            as_of=clock.now(),
            over24_threshold_hours=settings.over24_threshold_hours,
        )
        rows = describe_dataset(session)

    payload = RequirementResponseStats.from_metrics(metrics).model_dump(mode="json")

    print("== 构造数据（全部为虚构样例，没有任何真实企业或个人信息） ==")
    print("{:<8}{:<26}{:<13}{:<26}{:>8}".format("需求", "发布时间(UTC)", "渠道", "联系时间(UTC)", "响应小时"))
    for row in rows:
        print(
            "{:<8}{:<26}{:<13}{:<26}{:>8}".format(
                row["key"],
                row["published_at"],
                row["channel"],
                row["contacted_at"],
                format_hours(row["response_hours"]),
            )
        )

    print("")
    print("== 统计结果（口径见 METHODOLOGY.md） ==")
    print("统计时刻(UTC)       : {}".format(metrics.as_of.isoformat()))
    print("需求总数            : {}".format(metrics.requirement_total))
    print("已响应              : {}".format(metrics.responded_count))
    print(
        "待响应              : {}（从未联系 {}，仅系统自动消息 {}）".format(
            metrics.pending_count,
            metrics.pending_breakdown.never_contacted,
            metrics.pending_breakdown.system_auto_only,
        )
    )
    print("首次响应中位数(小时) : {}".format(metrics.first_response_median_hours))
    print(
        "超过 {} 小时才响应 : {}".format(
            settings.over24_threshold_hours, metrics.over_24h_count
        )
    )
    print("响应样本(小时)      : {}".format(list(metrics.response_samples_hours)))
    print("")
    print("== 需求统计接口响应体 ==")
    print(json.dumps(payload, ensure_ascii=False, indent=2))

    if args.json_out:
        out_path = Path(args.json_out)
        if not out_path.is_absolute():
            out_path = PROJECT_ROOT / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps({"dataset": rows, "metrics": payload}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print("")
        print("已写出 {}".format(out_path.relative_to(PROJECT_ROOT)))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
