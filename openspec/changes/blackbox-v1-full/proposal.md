## Why

BlackBox 旨在解决 AI 伴侣聊天中的核心痛点：**长期记忆缺失**。现有 AI 聊天应用无法跨会话保持记忆，导致每次对话从零开始。通过 RAG 技术 + 6 张结构化记忆表，BlackBox 让 AI 永不遗忘，同时提供日记、朋友圈、表情包、生图、提示词编排等社交与创作功能，打造有温度的 AI 伴侣体验。

## What Changes

- 全新独立 Web 应用（FastAPI + Next.js 14+ + PostgreSQL/pgvector + Redis）
- 多用户认证系统（JWT 滑动刷新，Access=15min, Refresh=7d 旋转）
- 6 张结构化记忆表（世界锚点、身心状态、重要人物、任务计划、聊天总结、既定事件），按 user_id + character_id 隔离
- 记忆开关：用户可独立控制每个人物的记忆召回/写入
- 记忆冲突策略：用户优先 + 版本锁（user_manual > ai_auto）
- RAG 管线：Embedding API（默认 4096 维/Qwen3-Embedding-8B，每人物可独立维度）→ pgvector 检索 → 语义触发 → 异步回写
- 多 LLM 网关：OpenAI/Gemini/Claude 适配器 + 按任务分配模型 + NovelAI/Nano Banana 生图
- Prompt 模板引擎：可视化拖拽块编辑器（@dnd-kit）、变量注入（{{memory.*}}, {{rag.*}}, {{api.*}}）、Token 预算裁剪
- SSE 流式聊天 + 对话分支（重新生成保留多分支）
- 混合消息输入：TipTap 编辑器 + 文件/图片/表情包附件
- 表情包系统：用户管理表情包库，AI 可发送（LLM 输出标记匹配）和识别（视觉模型）
- 生图功能：标签模式（正文内嵌标签 → 异步生图 → 前端替换）+ 外置模式
- AI 日记（凌晨自动生成，日历视图）+ AI 朋友圈（随机+事件触发，Feed 滚动，点赞评论）
- 用户级自动备份：每日一档，7 天滚动，手动恢复
- Token 消耗追踪 + 用量历史
- Docker Compose 部署（只映射端口，nginx 反向代理由服务器另配）
- PWA 支持 + 响应式移动端

## Capabilities

### New Capabilities
- `user-auth`: 用户注册/登录/JWT 滑动刷新/数据隔离
- `ai-characters`: AI 人物 CRUD + 独立人设/记忆/对话 + 每人物 embedding 维度绑定
- `memory-tables`: 6 张结构化记忆表 CRUD + 显隐排序配置 + 审计日志
- `memory-toggles`: 记忆召回/写入独立开关（per character）
- `memory-conflict`: 用户优先 + 版本锁冲突解决机制
- `rag-pipeline`: Embedding → pgvector 检索 → 语义触发 → 异步回写 → 重要性评分 → 滚动压缩
- `llm-gateway`: 多 LLM 适配器（OpenAI/Gemini/Claude）+ 按任务路由 + Provider 凭证管理
- `chat-streaming`: SSE 流式对话 + 对话分支 + 消息编辑/撤回/重新生成
- `prompt-engine`: 可视化 Prompt 块编辑器 + 拖拽排序 + 变量注入 + Token 预算
- `mixed-messages`: TipTap 混合消息输入（文字 + 图片/文件/表情包附件）
- `sticker-system`: 表情包管理 + AI 发送匹配 + AI 识别
- `image-generation`: NovelAI 标签模式 + Nano Banana 自然语言模式 + 外置模式 + 异步 job
- `ai-diary`: 定时生成日记 + 日历视图 + 内容并入记忆
- `ai-moments`: 随机/事件触发朋友圈 + 点赞评论 + AI 回复 + 内容并入记忆
- `media-storage`: 本地文件存储 + 上传/下载 + 媒体资产管理
- `token-tracking`: Token 消耗明细 + 每日汇总 + 用量历史 + 聊天页可开关显示
- `user-backup`: 每日自动备份（7 天滚动）+ 手动恢复 + 数据导出/导入
- `docker-deploy`: Docker Compose 编排（PostgreSQL+pgvector + Redis + FastAPI + Next.js）+ 端口映射

### Modified Capabilities
<!-- 全新项目，无已有 capabilities -->

## Impact

- **代码**: 全新 FastAPI 后端 + Next.js 前端，约 18 个 capability 模块
- **数据库**: PostgreSQL 20+ 张表 + pgvector 扩展 + Alembic 迁移
- **API**: 40+ REST 端点 + SSE 流式端点
- **依赖**: Python (FastAPI, SQLAlchemy, TaskIQ, pgvector), Node (Next.js, TanStack Query, Zustand, TipTap, @dnd-kit, Shadcn/UI, Framer Motion)
- **基础设施**: Docker Compose (PostgreSQL, Redis, 2 app containers) + 本地文件存储卷
- **外部服务**: OpenAI/Gemini/Claude API + NovelAI API（用户自带 Key）
