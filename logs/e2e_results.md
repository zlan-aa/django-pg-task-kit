# 判分实测结果（2026-12-31，Windows 11 / Docker 29 / Python 3.13 / Postgres 16.16）

所有命令均在真实环境执行，原始输出见同目录各日志文件，无任何伪造。

## 环境

- Docker: client/server 29.10.2，`docker compose up -d` 起 `postgres:16-alpine`（容器 django-pg-task-kit-db，端口 5433，健康检查通过）
- Python: 3.13.12（仓库根 `.venv`），依赖固定版本：Django 4.2.30 / djangorestframework 3.16.1 / psycopg2-binary 2.9.10 / pytest 8.3.5（见 `00_env_install.log`）

## 判分结果

| 通道 | workspace（缺陷工程） | solution（参考解） | 区分力 |
| --- | --- | --- | --- |
| `static_check.py` | **3 PASS / 2 FAIL**（S1 无批处理、S2 无事务包裹），exit 1 | **5 PASS / 0 FAIL**，exit 0 | OK |
| `test_api.py`（pytest，真实连 Postgres） | **6/8**（2 FAIL），exit 1 | **8/8 PASS**，exit 0 | OK |

### workspace 缺陷复现细节（`11_workspace_pytest.log`）

- **T7 N+1**：`AssertionError: list endpoint issued 22 queries for 10 serialized rows (threshold 8): N+1 defect present` —— 20 张工单分页 10 行实测 22 条 SQL（1 count + 1 page + 10 submitter + 10 status_events COUNT，正是 1+2N 模式）。
- **T8 缺事务**：`AssertionError: mid-write failure left a dirty ticket row` —— note 超出 DB varchar(50) 触发 `DataError: value too long for type character varying(50)`，ticket 主表已提交但 status_event 流水与计数缺失，脏数据可查。
- 功能回归 T1–T6 全过：缺陷不影响既有行为，与题面「修复不得破坏既有 API」一致。

### solution 修复验证（`21_solution_pytest.log`）

- 8/8 全过：`select_related('submitter').prefetch_related('status_events')` 后列表查询数降至常数级（≤4 条），`transaction.atomic` 包裹三表写入后中途失败零残留。

## 一键复现链路（AC-02）

- `./setup.sh workspace|solution`：等待 Postgres 就绪 → migrate → `seed_demo` 灌 8 成员 / 200 工单 / 493 状态流水（`10_workspace_setup.log` / `20_solution_setup.log`，exit 0）
- `./run.sh solution` 起服务 + curl 冒烟（`30_smoke_api.log`）：`GET /api/tickets/` 返回 count=200 分页数据、`?status=open` 过滤 count=56、`POST` 创建返回 201 且 `event_count=1`

## 制作过程中的问题与修复（真实记录）

1. 首版 `setup.sh` 用系统 PATH 的 python（无 psycopg2）做就绪探测，等待 60s 超时退出 → 改为自动探测仓库根 `.venv`（Windows `Scripts/` 与 Unix `bin/` 兼容）。
2. 首版 settings 未装 `django.contrib.auth`，DRF 无认证器时回退 `django.contrib.auth.models.AnonymousUser` 触发 `RuntimeError` → INSTALLED_APPS 增加 `django.contrib.auth`（两棵树同步）。
3. 首版 `static_check.py` S2 用 `ast.dump` 文本匹配 `.save(`（AST dump 不含源码文本）导致 solution 误判 FAIL → 改为 AST 节点级 `contains_write_call` 检查。
4. 冒烟 POST 首次用了重复灌种子前的过期成员 pk 得 400 → 改从 ORM 取有效 id 后 201。
