# Agent Swarm 🐝

主 Agent + 3 子 Agent 的开发迭代群，GitHub Issues 作为任务队列，7×24 持续运行。

## 架构

```
你（在 GitHub Issues 定目标）
  ↓
┌─────────────────────────────────────┐
│  Orchestrator（主 Agent）            │
│  拉取 Issues → 拆解 → 分发 → 验收   │
└──────┬──────────┬──────────┬────────┘
       ↓          ↓          ↓
  Worker-1    Worker-2    Worker-3
  开发+提交   开发+提交   开发+提交
       ↓          ↓          ↓
       └──── PR → main ─────┘
```

## 快速开始

```bash
# 1. 配置
编辑 config.json，设置 repo 和 workspace

# 2. 启动
python scheduler.py

# 3. 定目标
在 GitHub Issues 创建 issue，加上 agent-task 标签
```

## 任务流程

1. 你在 GitHub Issues 创建 issue，打上 `agent-task` 标签
2. Orchestrator 每 60 秒轮询，拉取新 issue
3. 拆解为子任务（issue body 中用 `## subtask` 分割多个子任务）
4. 分配给空闲 Worker
5. Worker 创建分支、开发、提交、推送
6. Orchestrator 运行测试、创建 PR
7. 测试通过则关闭 issue

## 文件

| 文件 | 行数 | 职责 |
|------|------|------|
| scheduler.py | ~59 | 主循环，7×24 运行 |
| orchestrator.py | ~123 | 拉取/拆解/分发/验收 |
| worker.py | ~66 | 执行开发、提交代码 |
| tasks.py | ~87 | 任务模型、状态持久化 |
| github_tasks.py | ~57 | GitHub Issues/PR 集成 |
| config.json | 配置 | 仓库、Worker、轮询间隔 |
