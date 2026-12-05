# 运行报告

工单 2784 · 会员空间平台 · 闭环三：需求首次响应时长中位数的统计核对。
本报告中的命令与输出均为现场实跑结果（PostgreSQL 16.2 实例），未做任何修饰或估算；每条输出后的退出码来自同一次执行。

## 0. 结论速览

| 指标 | 实测值 | 验收要求 | 结论 |
| --- | --- | --- | --- |
| 运行数据库 | PostgreSQL 16.2（生产与测试同一版本） | PostgreSQL 16 | 通过 |
| 首次响应时长中位数 | 4.0 小时 | 4.0 小时 | 通过 |
| 两个接口一致性 | 9 个同名字段逐字段相等 | 一致 | 通过 |
| 待响应需求数 | 2（从未联系 1 + 仅系统自动消息 1） | 2（含对照需求） | 通过 |
| 超过 24 小时才响应的需求 | 1 条（26 小时那条） | 1 条 | 通过 |
| 只有系统自动消息的对照需求 | 判为待响应，不产生响应样本 | 判为未响应 | 通过 |
| pytest（真 PG） | 26 passed，退出码 0 | 全部通过 | 通过 |
| pytest（SQLite 回落） | 已移除：缺变量或非 PostgreSQL 连接串直接报错 | 不得回落 | 通过 |

## 1. 运行环境

| 项 | 值 |
| --- | --- |
| 操作系统 | Windows，PowerShell 7 |
| Python | 3.11.9 |
| PostgreSQL | **16.2**（`select version()` 见 `docs/evidence/pg-version.log`） |
| fastapi | 0.115.6 |
| pydantic | 2.10.4 |
| SQLAlchemy | 2.0.36 |
| Alembic | 1.14.0 |
| uvicorn | 0.34.0 |
| psycopg | 3.2.3 |
| pytest | 8.4.2 |
| httpx | 0.27.2 |
| 生产数据库 | PostgreSQL 16，连接串来自 `DATABASE_URL` |
| 测试数据库 | PostgreSQL 16，连接串来自 `TEST_DATABASE_URL`（缺省回退 `DATABASE_URL`） |

依赖安装：`python -m pip install -r requirements.txt`。

服务端版本行（`docs/evidence/pg-version.log`，退出码 0）：

```text
PostgreSQL 16.2 on x86_64-pc-mingw64, compiled by gcc.exe (x86_64-posix-seh-rev2, Built by MinGW-W64 project) 12.2.0, 64-bit
16.2
```

## 2. 测试运行（PostgreSQL 16）

```bash
export TEST_DATABASE_URL='postgresql+psycopg://用户:口令@主机/库名'
python -m pytest -q
```

`tests/conftest.py` 在收集阶段校验连接串，然后对测试库 `DROP SCHEMA public CASCADE` + `CREATE SCHEMA public`，
再执行 `alembic upgrade head` 建表；每个用例结束时清空两张业务表。真实输出（`docs/evidence/pytest-run.log`，退出码 0）：

```text
PostgreSQL 16.2 on x86_64-pc-mingw64, compiled by gcc.exe (x86_64-posix-seh-rev2, Built by MinGW-W64 project) 12.2.0, 64-bit
..........................                                               [100%]
26 passed in 2.39s
```

日志首行是测试库的 `select version()` 结果，用于证明本轮 26 条用例跑在真 PostgreSQL 16 上而非 SQLite。

26 条用例的分布：

| 用例文件 | 条数 | 覆盖内容 |
| --- | --- | --- |
| `tests/test_ac1_median_and_consistency.py` | 5 | 中位数 4.0、与 `statistics.median` 对拍、两个接口逐字段一致、驾驶舱卡片元数据 |
| `tests/test_ac2_pending_and_over24.py` | 5 | 待响应 2、超 24 小时 1、待响应构成拆分、阈值严格大于 |
| `tests/test_ac3_system_auto_only.py` | 3 | 系统自动消息落库、对照需求只有它、仍判未响应 |
| `tests/test_metrics_math.py` | 6 | 中位数奇偶与空样本、跨时区小时差、阈值计数 |
| `tests/test_clock_injection.py` | 3 | 拨回时钟后的中间态（中位数 2.0、3.0）、业务代码不读系统时间 |
| `tests/test_scope_filters.py` | 4 | 站点过滤、空窗口、软删除联系记录、健康检查 |

## 3. 构造数据与统计实测（PostgreSQL 16）

```bash
export DATABASE_URL='postgresql+psycopg://用户:口令@主机/库名'
python scripts/seed_demo.py --json-out docs/evidence/seed-result.json
```

真实输出（完整日志：`docs/evidence/seed-run.log`，退出码 0；首段即服务端版本行）：

```text
== 数据库 ==
PostgreSQL 16.2 on x86_64-pc-mingw64, compiled by gcc.exe (x86_64-posix-seh-rev2, Built by MinGW-W64 project) 12.2.0, 64-bit

== 构造数据（全部为虚构样例，没有任何真实企业或个人信息） ==
需求      发布时间(UTC)                 渠道           联系时间(UTC)                     响应小时
req-1   2026-03-02T09:00:00+00:00 phone        2026-03-02T10:00:00+00:00     1.00
req-2   2026-03-02T14:00:00+00:00 wecom        2026-03-02T17:00:00+00:00     3.00
req-3   2026-03-03T09:30:00+00:00 visit        2026-03-03T14:30:00+00:00     5.00
req-4   2026-03-03T15:00:00+00:00 phone        2026-03-04T17:00:00+00:00    26.00
req-5   2026-03-04T10:00:00+00:00 none         none                             -
req-6   2026-03-05T11:00:00+00:00 system_auto  2026-03-05T13:00:00+00:00        -

== 统计结果（口径见 METHODOLOGY.md） ==
统计时刻(UTC)       : 2026-03-06T18:00:00+00:00
需求总数            : 6
已响应              : 4
待响应              : 2（从未联系 1，仅系统自动消息 1）
首次响应中位数(小时) : 4.0
超过 24.0 小时才响应 : 1
响应样本(小时)      : [1.0, 3.0, 5.0, 26.0]
```

req-6 是对照需求：它只有一条 `system_auto` 记录，统计里既不产生响应样本，也不改变中位数，
只体现在「待响应 2」与 `pending_breakdown.system_auto_only = 1` 上。

## 4. 两个接口一致性实测（PostgreSQL 16）

```bash
python scripts/dump_api_evidence.py
```

该脚本连同一个 PostgreSQL 16 库、写入同一套构造数据后装配应用，经 httpx 在进程内分别请求两个接口并落盘响应
（`docs/evidence/ac1-stats.json`、`docs/evidence/ac1-dashboard.json`）。真实输出（退出码 0）：

```json
{
  "shared_keys": ["as_of", "window", "requirement_total", "responded_count", "pending_count", "first_response_median_hours", "over_24h_count", "response_samples_hours", "pending_breakdown"],
  "consistent": true,
  "median_hours_stats": 4.0,
  "median_hours_dashboard": 4.0,
  "pending_count_stats": 2,
  "pending_count_dashboard": 2,
  "over_24h_count_stats": 1,
  "over_24h_count_dashboard": 1
}
```

## 5. 数据库迁移实测（PostgreSQL 16）

```bash
export DATABASE_URL='postgresql+psycopg://用户:口令@主机/库名'
python -m alembic upgrade head
```

在全新空 schema 上执行的真实输出（`docs/evidence/alembic.log`，退出码 0）：

```text
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 0001_initial, 初始 schema：requirements 与 contact_records。
```

迁移后 `python -m alembic current` 输出 `0001_initial (head)`（同为 `Context impl PostgresqlImpl`）。

## 6. 三条验收标准实测

| AC（原文） | 实测值 | 证据 |
| --- | --- | --- |
| 1. 中位数为 4.0 小时，两个接口返回一致 | `first_response_median_hours = 4.0`；需求统计接口与驾驶舱指标接口 9 个同名字段逐字段相等 | `docs/evidence/ac1-stats.json`、`docs/evidence/ac1-dashboard.json`、`docs/evidence/ac1-consistency.json` |
| 2. 待响应数为 2（含对照需求）、超 24 小时响应数为 1 | `pending_count = 2`（`never_contacted 1` + `system_auto_only 1`）；`over_24h_count = 1`（样本 26.0 小时） | `docs/evidence/ac1-stats.json`、`docs/evidence/seed-run.log` |
| 3. 只有系统自动消息的对照需求被判为未响应 | 对照需求不在 `response_samples_hours` 内（若误计会多出 2.0 小时、中位数被拉低到 3.0），且计入 `pending_count` | `docs/evidence/pytest-run.log`、`docs/evidence/seed-run.log` |

## 7. 自检结果

```bash
python scripts/hygiene_check.py
```

真实输出（`docs/evidence/hygiene.log`，退出码 0）：

```text
扫描文件数            : 44
禁词命中              : 0
脱敏命中              : 0
替换字符命中          : 0
目录残留              : 0
RESULT: PASS
```

仓库根目录无下划线开头的临时脚本、无临时错误日志、无缓存目录；`__pycache__` 与 `.pytest_cache` 已被 `.gitignore` 排除且未入库。

## 8. 已知限制与未覆盖项

1. 上游依赖未真实合并：S3-MATCH 与 S3-DASH 目前是接口桩（自带等价 schema 与构造数据），契约写在 `README.md` 第 10 节。
2. 本单用例与迁移已在 PostgreSQL 16.2 上实跑通过；接生产库只需设置 `DATABASE_URL` 并执行一次 `alembic upgrade head`，
   代码里没有任何 SQLite 回落分支。
3. httpx 0.27 的 ASGI 传输只有异步实现，测试用 `tests/conftest.py::SyncASGITransport` 包一层同步适配器，
   被测应用与请求路径都是真实的，仅传输层做了桥接，不改变接口行为。
4. `over_24h_count` 是历史字段名，实际阈值由 `FIRST_RESPONSE_OVER24_HOURS` 决定，语义以 `METHODOLOGY.md` 第 6 节为准。
5. 未做并发压测与前端联调，不在本工单范围内。
