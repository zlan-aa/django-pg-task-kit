# 评测题：工单管理 API 双缺陷修复（Django + DRF + Postgres）

> 本题是一道「后端缺陷修复」类评测题的**完整样例**，正文即任务说明，配合 `workspace/`（初始工程）、`solution/`（参考解）、`verifier/`（判分脚本）构成四件套。

## 背景

工单管理系统 `tickets-service`（Django 4.2 + DRF + Postgres 16）已完成核心功能：工单 CRUD、按状态过滤、分页，创建工单时联动写入状态流水与提交者计数。上线一段时间后，用户与运维分别报了两个问题，需要定位并修复，且**不得破坏既有 API 行为**。

## 任务

初始工程 `workspace/` 已内置 **2 处真实后端缺陷**：

1. **N+1 查询**：工单列表接口的 serializer 逐行访问外键关联对象（`submitter`、`status_events` 计数），未做批量预取。分页 10 行即触发 20+ 条 SQL，数据量增长后接口从约 50ms 劣化到秒级超时。
2. **缺事务**：创建工单需要写三张表（ticket 主表 → status_event 流水 → 提交者计数），写入代码没有包裹在 `transaction.atomic` 中。中途失败（例如 `note` 超出 DB 层 varchar(50) 触发 DataError）会留下半写入的脏数据。

请修复两处缺陷，达到下列验收标准。

## 验收标准

| 编号 | 操作/检查 | 通过标准 |
| --- | --- | --- |
| AC-01 | 四件套齐全 | task.md / workspace / solution / verifier + README + LICENSE 齐备，全部为原创虚构内容 |
| AC-02 | 一键复现 | 仓库根目录 `docker compose up -d` 起 Postgres 16（端口 5433）→ `./setup.sh <project>` 完成 migrate + 灌种子（200 张工单 + 关联流水）→ `./run.sh <project>` 起服务，`GET /api/tickets/` 可访问 |
| AC-03 | verifier 覆盖功能回归 + 缺陷专项 | `verifier/static_check.py --root <dir>`：workspace FAIL / solution PASS；`verifier/test_api.py`（pytest，真实连 Postgres）：功能回归 6 项两棵树全过，缺陷专项 2 项 workspace FAIL / solution PASS |
| AC-04 | 反规避 | 判分断言**行为与查询计数**而非实现字符串：静态检查剥离注释防止注释欺骗；功能回归覆盖过滤/分页/级联删除，硬编码响应或删掉写入路径都会被抓出 |
| AC-05 | 来源授权 | 全部代码与数据为原创虚构，MIT LICENSE，不含任何真实生产数据、凭证或隐私 |

## 两轮用户反馈（题面素材，参考解需对应覆盖）

- **反馈 1**：工单涨到几万条后，列表页经常 10 秒以上才返回。抓包看日志，一次列表请求打出了几百条 `SELECT ... FROM tickets_member` 和 `SELECT COUNT(*) ... FROM tickets_statusevent`。
- **反馈 2**：有人提交工单时接口 500，但工单列表里出现了一条**没有状态流水**的工单，提交者的计数也没加上——留下了对不上的脏数据。

## 判分说明

- **静态判分**：`python verifier/static_check.py --root <工程目录>`，检查查询批处理模式与事务包裹（AST 级），退出码非 0 即 FAIL。
- **逻辑判分**：`cd verifier && PROJECT_DIR=<工程目录> python -m pytest test_api.py -v`，真实连 Postgres（先 `docker compose up -d`）：
  - T1–T6 功能回归：CRUD / 过滤 / 分页 / 级联删除 / 计数联动，**任何正确实现都应全过**；
  - T7 N+1 专项：20 张工单分页 10 行，列表接口 SQL 条数必须 ≤ 8（常数级阈值，1+2N 模式为 22 条）；
  - T8 事务专项：构造 note 超长触发 DB 层 DataError，断言三张表零残留。
- 规避测试会 FAIL：删断言、在注释里写 select_related（静态判分剥离注释）、把列表改成硬编码响应（分页/过滤回归抓出）、去掉计数写入（T1 回归抓出）。

## 实测记录（2026-12-31，Windows 11 / Docker + Postgres 16 真实环境）

判分两通道均已在真实环境跑通并具备区分力（完整日志见 `logs/`）：

- **静态判分** `static_check.py`：workspace 2 FAIL（S1/S2）/ solution 5 PASS。
- **逻辑判分** `test_api.py`：workspace 6/8（T7 实测 22 条 SQL 超阈值、T8 中断后残留脏工单） / solution 8/8 PASS。
