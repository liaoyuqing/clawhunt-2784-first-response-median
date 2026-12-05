# clawhunt-2784-first-response-median

会员空间平台 · 闭环三：需求首次响应时长中位数的统计核对（工单 2784 交付工程）。

工程提供两个接口：需求统计接口与驾驶舱指标接口。两者共用同一个统计实现，
返回一致的中位数、待响应数与「超过 24 小时才响应」数；配套可控时钟、构造数据脚本、
口径说明、pytest + httpx 用例与运行报告。

## 1. 交付内容

| 文件 | 说明 |
| --- | --- |
| `app/` | FastAPI 应用：模型、可控时钟、统计服务、两个接口路由 |
| `tests/` | pytest + httpx 用例，共 26 条，覆盖三条验收标准 |
| `scripts/seed_demo.py` | 构造数据脚本：6 条虚构需求 + 联系记录 + 统计输出 |
| `scripts/dump_api_evidence.py` | 落盘两个接口真实响应的证据脚本 |
| `scripts/hygiene_check.py` | 禁词、脱敏与目录卫生自检 |
| `METHODOLOGY.md` | 口径说明（有效联系、中位数、待响应、超阈值） |
| `RUN-REPORT.md` | 运行报告：真实命令、真实输出、逐条 AC 实测值 |
| `migrations/` | Alembic 迁移（生产 PostgreSQL 16 用） |
| `docs/evidence/` | 证据文件：pytest 日志、构造数据日志、两个接口响应 JSON |

## 2. 环境与安装

需要 Python 3.11 或更高版本（开发与验证使用 3.11.9）。

```bash
python -m pip install -r requirements.txt
```

`requirements.txt` 固定了实测通过的版本：fastapi 0.115.6、sqlalchemy 2.0.36、
alembic 1.14.0、uvicorn 0.34.0、psycopg 3.2.3、pydantic 2.10.4、pytest 8.4.2、httpx 0.27.2。

## 3. 跑测试（需要 PostgreSQL 16）

测试库同样是 PostgreSQL 16：`tests/conftest.py` 从 `TEST_DATABASE_URL`（缺省回退
`DATABASE_URL`）取连接串，**为空或不是 PostgreSQL 连接串时直接以退出码 3 终止，不回落
SQLite**。表结构只由 `alembic upgrade head` 创建，测试前会先清空 `public` schema。

```bash
# 1) 准备一个空的测试库（示例库名 clawhunt2784_test），只授权给应用账号
export TEST_DATABASE_URL='postgresql+psycopg://用户:口令@主机/库名'
# 2) 跑测试；conftest 会自动对测试库执行 alembic upgrade head
python -m pytest -q
```

预期末尾汇总行为（本次在 PostgreSQL 16.2 上实测）：

```text
..........................                                               [100%]
26 passed in 2.39s
```

（耗时会随机器浮动，`26 passed` 与退出码 0 是硬指标；日志首行打印的是
`select version()` 的服务端版本行，真实输出见 `RUN-REPORT.md` 与
`docs/evidence/pytest-run.log`。）

## 4. 构造数据

```bash
python scripts/seed_demo.py
```

脚本假定目标库已执行过 `alembic upgrade head`，会先清空两张业务表，再按可控时钟依次发布
6 条虚构需求并写入联系记录，最后把时钟停在 `2026-03-06T18:00:00Z`（统计时刻），
打印服务端版本行、数据表和统计结果。

可选参数：

* `--database-url`：PostgreSQL 16 连接串；默认取环境变量 `DATABASE_URL`，未设置或不是 PostgreSQL 时直接报错；
* `--json-out <路径>`：把构造数据与统计结果写成 JSON 文件。

构造的 6 条需求（全部虚构，无任何真实企业或个人信息）：

| 需求 | 发布时间(UTC) | 首次有效联系 | 响应时长 |
| --- | --- | --- | --- |
| req-1 | 2026-03-02 09:00 | 电话，10:00 | 1 小时 |
| req-2 | 2026-03-02 14:00 | 企业微信，17:00 | 3 小时 |
| req-3 | 2026-03-03 09:30 | 拜访，14:30 | 5 小时 |
| req-4 | 2026-03-03 15:00 | 电话，次日 17:00 | 26 小时 |
| req-5 | 2026-03-04 10:00 | 无 | 待响应 |
| req-6（对照） | 2026-03-05 11:00 | 仅系统自动消息，13:00 | 待响应（系统消息不算响应） |

预期统计：需求总数 6、已响应 4、待响应 2（从未联系 1 + 仅系统自动消息 1）、
中位数 4.0 小时、超 24 小时才响应 1 条。

## 5. 启动服务

```bash
python -m uvicorn app.main:app
```

配置全部来自环境变量，仓库中不含任何连接串、口令或密钥：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | 无默认，必填 | PostgreSQL 16 连接串（`postgresql+psycopg://` 前缀）；缺失或非 PostgreSQL 直接报错，不回落 SQLite |
| `FIRST_RESPONSE_OVER24_HOURS` | `24` | 「超过多少小时才响应」的阈值 |
| `AUTO_CREATE_SCHEMA` | 关闭 | 仅本地演示用；生产用 Alembic 迁移建表 |

迁移：

```bash
python -m alembic upgrade head
```

注意：不要让 `AUTO_CREATE_SCHEMA` 与 Alembic 同时作用于同一个库——
先建表再迁移会因表已存在而失败，生产环境始终只走 Alembic。

## 6. 接口与输入输出

### 6.1 需求统计接口

`GET /api/v1/requirements/response-stats`

### 6.2 驾驶舱指标接口

`GET /api/v1/dashboard/metrics/requirement-response`

两个接口的查询参数相同，均为可选：

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `org_id` | UUID | 按组织过滤 |
| `site_id` | UUID | 按站点过滤 |
| `published_from` | ISO 8601 时间 | 发布时间下界（含） |
| `published_to` | ISO 8601 时间 | 发布时间上界（含） |

输出字段（驾驶舱接口在同样字段之上追加 `generated_at`、`metric_key`、`card_title`）：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `as_of` | 时间 | 本次统计使用的时钟时刻 |
| `window` | 对象 | 过滤条件回显 |
| `requirement_total` | 整数 | 窗口内已发布需求数 |
| `responded_count` | 整数 | 已响应需求数（进入中位数样本） |
| `pending_count` | 整数 | 待响应需求数 |
| `first_response_median_hours` | 浮点或 null | 首次响应时长中位数（小时） |
| `over_24h_count` | 整数 | 响应时长严格超过阈值的需求数 |
| `response_samples_hours` | 浮点数组 | 全部响应样本，便于对拍 |
| `pending_breakdown` | 对象 | 待响应构成：`never_contacted`、`system_auto_only` |

构造数据下的真实响应（`docs/evidence/ac1-stats.json`）：

```json
{
  "as_of": "2026-03-06T18:00:00Z",
  "window": {
    "org_id": null,
    "site_id": null,
    "published_from": null,
    "published_to": null
  },
  "requirement_total": 6,
  "responded_count": 4,
  "pending_count": 2,
  "first_response_median_hours": 4.0,
  "over_24h_count": 1,
  "response_samples_hours": [1.0, 3.0, 5.0, 26.0],
  "pending_breakdown": {
    "never_contacted": 1,
    "system_auto_only": 1
  }
}
```

## 7. 统计口径

完整口径见 `METHODOLOGY.md`，要点：

* 首次有效联系只认电话记录、企业微信沟通记录、拜访记录；系统自动消息不算响应；
* 中位数只在已响应需求上计算（1、3、5、26 → 4.0 小时），待响应需求不进样本；
* 待响应单独计数，并区分「从未联系」与「仅系统自动消息」；
* 「超过 24 小时才响应」按严格大于阈值统计；
* 时间一律来自可注入时钟，业务代码不读系统时间（有静态检查用例把关）。

## 8. 验收标准覆盖

| AC（原文） | 实现位置 | 测试函数 | 证据文件 |
| --- | --- | --- | --- |
| 1. 中位数为 4.0 小时，两个接口返回一致 | `app/services/response_metrics.py::median_hours`、`::compute_response_metrics`；`app/schemas.py::_shared_payload`；`app/api/requirements.py::read_response_stats`；`app/api/dashboard.py::read_requirement_response_card` | `tests/test_ac1_median_and_consistency.py::test_first_response_median_is_four_hours`、`::test_two_endpoints_report_identical_metrics`、`::test_median_matches_reference_calculation` | `docs/evidence/ac1-stats.json`、`docs/evidence/ac1-dashboard.json`、`docs/evidence/ac1-consistency.json`、`docs/evidence/pytest-run.log` |
| 2. 待响应数为 2（含对照需求），超过 24 小时才响应的计 1 条 | `app/services/response_metrics.py::compute_response_metrics`、`::_count_system_auto_only`、`::count_slower_than` | `tests/test_ac2_pending_and_over24.py::test_pending_requirement_count_is_two`、`::test_over_24h_count_is_one`、`::test_pending_breakdown_splits_the_two_pending_requirements` | `docs/evidence/seed-run.log`、`docs/evidence/ac1-stats.json` |
| 3. 只有系统自动消息的对照需求被判为未响应 | `app/models.py::EFFECTIVE_CHANNELS`（不含 `system_auto`）；`app/services/response_metrics.py::_first_contacted_subquery` | `tests/test_ac3_system_auto_only.py::test_control_requirement_is_pending_not_responded`、`::test_control_requirement_has_only_the_system_auto_record` | `docs/evidence/seed-run.log`（req-6 行）、`docs/evidence/pytest-run.log` |

用例分布（共 26 条）：

| 文件 | 条数 | 关注点 |
| --- | --- | --- |
| `tests/test_ac1_median_and_consistency.py` | 5 | 中位数 4.0、与 `statistics.median` 对拍、两接口逐字段一致 |
| `tests/test_ac2_pending_and_over24.py` | 5 | 待响应 2、超 24 小时 1、阈值严格大于、待响应不进样本 |
| `tests/test_ac3_system_auto_only.py` | 3 | 系统自动消息落库、对照需求只有它、仍判未响应 |
| `tests/test_metrics_math.py` | 6 | 中位数奇偶与空样本、跨时区小时差 |
| `tests/test_clock_injection.py` | 3 | 拨回时钟后中位数 2.0/3.0 的中间态、业务代码不读系统时间 |
| `tests/test_scope_filters.py` | 4 | 站点过滤、空窗口、软删除联系记录、健康检查 |

## 9. 数据库：生产与测试都走 PostgreSQL 16

* 生产：PostgreSQL 16（可用 pgvector 扩展，本工单不涉及向量列），表结构由
  `migrations/versions/0001_initial_schema.py` 创建，连接串从 `DATABASE_URL` 读取；
  UUID 列使用 SQLAlchemy 通用 `Uuid` 类型，在 PG 上落为原生 `uuid`。
* 测试：同样是 PostgreSQL 16 实例上的独立测试库（`TEST_DATABASE_URL`），表结构由同一条
  Alembic 迁移链创建；每个用例执行前清空 `public` schema 并重跑 `alembic upgrade head`，
  用例之间互不影响。
* 不再保留 SQLite 回落路径：`app/config.py::require_postgres_url` 对空值与
  `sqlite`/`mysql` 等非 PostgreSQL scheme 一律抛 `DatabaseUrlError`，
  `tests/conftest.py` 在测试启动阶段同样直接以退出码 3 终止。
* 迁移与用例都在真 PostgreSQL 16 上实测通过：服务端版本行见 `docs/evidence/pg-version.log`，
  迁移日志（`Context impl PostgresqlImpl`）见 `docs/evidence/alembic.log`，
  `26 passed` 的原始输出见 `docs/evidence/pytest-run.log`。

## 10. 对接点与接口桩（S3-MATCH / S3-DASH）

本工单依赖 S3-MATCH（供需、匹配与商机）与 S3-DASH（管理驾驶舱）。当前仓库自带等价 schema 与构造数据，
上下游均按下列契约对接，尚未合并到真实服务，属于接口桩：

| 对接方 | 契约 | 现状 |
| --- | --- | --- |
| S3-MATCH（上游数据） | 提供 `requirements(id, org_id, site_id, title, published_at, status, created_at, created_by, updated_at, deleted_at)` 与 `contact_records(id, org_id, site_id, requirement_id, channel, contacted_at, contact_by, summary, created_at, created_by, updated_at, deleted_at)`；`channel` 取值 `phone`/`wecom`/`visit`/`system_auto` | 接口桩：本仓库按同一契约建表并写入虚构数据，切换真实库时只需改 `DATABASE_URL` |
| S3-DASH（下游消费） | 驾驶舱卡片读取 `GET /api/v1/dashboard/metrics/requirement-response`，取 `first_response_median_hours`、`pending_count`、`over_24h_count` 三个数值字段与 `as_of` | 接口桩：路由与响应体已按契约提供，S3-DASH 侧尚未接入 |

接入真实服务时不需要改统计逻辑：两个路由都只调用 `compute_response_metrics`，替换数据源即可。

## 11. 自检

```bash
python scripts/hygiene_check.py
```

检查项：文本禁词、本机回环地址与主机名、四段数字地址、带端口的主机串、四十位提交号、
U+FFFD 替换字符、仓库根残留（下划线开头的临时脚本、临时错误日志、缓存目录）。
脚本的模式由片段拼接而成，自身不含被禁字面串；命中时只打印文件与行号，不回显内容。

本次实测结果见 `RUN-REPORT.md` 第 7 节。
