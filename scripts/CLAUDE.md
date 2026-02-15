[Root](../CLAUDE.md) > **scripts**

# Scripts Module

BlackBox 开发环境编排脚本模块，提供 Windows 下一键启动/停止/状态查询。

## 模块职责

- 一键启动完整开发栈（Docker 基础设施 + 数据库迁移 + 后端 + TaskIQ Worker + 前端）
- 一键停止所有服务
- 查询各服务运行状态

## 文件清单

| 文件 | 职责 |
|------|------|
| `dev-orchestrator.ps1` | PowerShell 开发环境编排器 |

## 使用方式

```powershell
# 启动所有服务
pwsh scripts/dev-orchestrator.ps1 Start

# 停止所有服务
pwsh scripts/dev-orchestrator.ps1 Stop

# 查询状态
pwsh scripts/dev-orchestrator.ps1 Status
```

## 启动流程

1. `Start` 命令执行顺序：
   - 启动 Docker Compose 基础设施（PostgreSQL + Redis）
   - 等待数据库就绪
   - 运行 Alembic 数据库迁移
   - 启动后端 uvicorn 服务（端口 8000）
   - 启动 TaskIQ Worker（异步任务：记忆写回、图像生成、备份恢复）
   - 启动前端 Next.js 开发服务器（端口 3000）

2. `Stop` 命令：逆序停止所有服务进程和 Docker 容器

3. `Status` 命令：检查各服务的运行状态并输出摘要

## 依赖

- PowerShell 7+ (`pwsh`)
- Docker & Docker Compose
- Python 3.12+ with venv
- Node.js 20+ with npm

## Changelog

| Date | Action | Details |
|------|--------|---------|
| 2026-02-15 | Created | 初始创建：记录 dev-orchestrator.ps1 编排器的使用方式和启动流程 |
