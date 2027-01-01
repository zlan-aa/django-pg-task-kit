# django-pg-task-kit

> **English:** A fully reproducible evaluation kit for Django + DRF + PostgreSQL back-end bug-fix work — task spec with acceptance criteria, a seeded workspace containing 2 real defects (N+1 query, missing transaction), a reference solution, and an automated verifier (static + per-AC functional tests) with real execution logs. Dockerized, MIT licensed, all original work.

**评测题交付样例**（Django + DRF + Postgres · 后端缺陷修复类）：展示我们在 ClawHunt「出题」类任务中的标准交付结构——任务说明 + 初始 workspace（内置真实缺陷）+ 参考解 + verifier + 真实执行证据。

题目：「工单管理 API 双缺陷修复」——修复列表接口的 **N+1 查询** 与创建工单的 **缺事务** 缺陷（详见 `task.md`）。

## 目录结构

```
task.md                     任务说明 + 验收标准表（AC-01~AC-05）+ 两轮用户反馈素材
docker-compose.yml          Postgres 16（postgres:16-alpine，端口 5433，健康检查）
setup.sh                    等待 Postgres 就绪 -> migrate -> 灌种子数据
run.sh                      启动 Django 开发服务器
workspace/                  初始工程：完整的 Django 4.2 + DRF 项目，内置 2 处真实缺陷
  └─ tickets/views.py       缺陷所在：列表 N+1 查询、创建工单缺事务
solution/                   参考解：select_related/prefetch_related + transaction.atomic
                            （与 workspace 除修复点外完全一致，API 响应字节级兼容）
verifier/
  ├─ static_check.py        静态判分：python static_check.py --root workspace|solution
  ├─ conftest.py            pytest 引导：按 PROJECT_DIR 加载目标工程，建/销毁测试库
  └─ test_api.py            逻辑判分：功能回归 6 项 + N+1 查询数专项 + 事务脏数据专项
logs/                       真实执行证据（本仓库样例制作过程中产生，非摆拍）
LICENSE                     MIT，全部原创
```

## 如何复跑

依赖：Docker + Python 3.11+（样例制作环境 Python 3.13，Git Bash / Windows 兼容）。

```bash
# 0) 依赖环境
python -m venv .venv
source .venv/Scripts/activate        # Git Bash on Windows
pip install -r workspace/requirements.txt

# 1) 起 Postgres 16（端口 5433，与 workspace/solution 的默认连接配置一致）
docker compose up -d

# 2) 初始化 + 灌种子数据（约 200 张工单 + 关联流水）
./setup.sh workspace                 # 或 ./setup.sh solution

# 3) 起服务（可选冒烟）
./run.sh workspace                   # GET http://127.0.0.1:8000/api/tickets/

# 4) 判分 —— workspace 应 2 FAIL，solution 应全 PASS
python verifier/static_check.py --root workspace
python verifier/static_check.py --root solution

cd verifier
PROJECT_DIR=../workspace python -m pytest test_api.py -v   # 预期 2 FAIL
PROJECT_DIR=../solution  python -m pytest test_api.py -v   # 预期 8/8 PASS
```

种子数据（`seed_demo` management command）全部为虚构内容（8 名演示成员、200 张演示工单），不含任何真实数据。

## 缺陷与修复对照

| 缺陷 | 现象 | workspace | solution |
| --- | --- | --- | --- |
| N+1 查询 | 列表接口 SQL 条数 = 2N + 常数，数据量增长后秒级超时 | serializer 逐行访问 `submitter` 与 `status_events.count()`，viewset 无批处理 | `select_related('submitter').prefetch_related('status_events')` + serializer 改用预取缓存 |
| 缺事务 | 写入中途失败留下无流水的工单、计数不齐 | ticket/event/counter 三步裸写 | `with transaction.atomic():` 包裹三张表写入 |

## 设计说明

- verifier 只断言**行为与查询计数**，不绑定实现细节：不同正确实现均应 PASS；功能回归测试保证修复不破坏既有 API（过滤/分页/级联/计数字段值不变）。
- 两处缺陷均为真实生产场景缺陷（ORM 逐行取数 + 多表写入无事务），非人工构造的语法错误。
- 测试直接连真实 Postgres（compose 提供），事务专项测试不走包装事务，保证脏数据可观测。
- 全部代码原创，MIT 许可（见 LICENSE）；不含任何真实生产数据、凭证或隐私。
