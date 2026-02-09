## 1. 项目骨架 + Docker 环境

- [x] 1.1 创建 monorepo 根目录结构: `backend/`, `frontend/`, `storage/`, `docker-compose.yml`, `.env.example`
- [x] 1.2 初始化 FastAPI 后端: `backend/app/main.py`, `config.py`, `requirements.txt`, `Dockerfile`
- [x] 1.3 初始化 Next.js 14+ 前端 (App Router): `npx create-next-app`, 配置 Tailwind + Shadcn/UI, `Dockerfile`
- [x] 1.4 编写 `docker-compose.yml`: postgres (pgvector), redis, backend, frontend, named volumes
- [x] 1.5 配置 Alembic 数据库迁移: `alembic init`, 连接 PostgreSQL, 启用 pgvector 扩展
- [x] 1.6 编写 `.env.example` 文档化所有环境变量 (DATABASE_URL, REDIS_URL, SECRET_KEY 等)
- [x] 1.7 验证 `docker compose up -d` 全部服务启动正常

## 2. 用户认证 (user-auth)

- [x] 2.1 创建 SQLAlchemy 模型: `users` 表 (id, email, password_hash, display_name, timezone, status)
- [x] 2.2 实现注册 API `POST /api/v1/auth/register`: bcrypt cost=12, email 唯一校验, 返回 JWT pair
- [x] 2.3 实现登录 API `POST /api/v1/auth/login`: 验证密码, 返回 access+refresh token
- [x] 2.4 实现 JWT 滑动刷新 `POST /api/v1/auth/refresh`: RT 旋转, Redis 黑名单 (`used_rt:{jti}` TTL=7d), 重放检测
- [x] 2.5 实现 FastAPI 依赖注入 `get_current_user`: 解析 JWT, 注入 user_id 到所有受保护端点
- [x] 2.6 编写认证中间件: 所有 `/api/v1/*` 端点 (除 auth) 强制 JWT 验证
- [x] 2.7 前端: 登录/注册页面 (`/auth/login`, `/auth/register`), token 存储 (httpOnly cookie 或 localStorage), axios 拦截器自动刷新

## 3. AI 人物管理 (ai-characters)

- [x] 3.1 创建 SQLAlchemy 模型: `ai_characters` 表 (含 embedding_model, embedding_dim, memory_recall_enabled, memory_write_enabled)
- [x] 3.2 实现人物 CRUD API: 创建/读取/更新/删除, CASCADE 删除关联数据
- [x] 3.3 实现 embedding 维度锁定逻辑: 首次 embedding 时设置 dim, 后续校验一致性
- [x] 3.4 前端: 人物选择器 (侧边栏), 人物创建/编辑对话框

## 4. 数据库 Schema 全量迁移

- [x] 4.1 Alembic 迁移: 6 张记忆表 (world_anchor, mental_state, characters, tasks, chat_summaries, events) + version 字段
- [x] 4.2 Alembic 迁移: memory_visibility_config, memory_audit_log
- [x] 4.3 Alembic 迁移: conversations, messages (含 parent_id, regen_group_id, is_active), message_media
- [x] 4.4 Alembic 迁移: media_assets, sticker_packs, stickers
- [x] 4.5 Alembic 迁移: ai_diary_entries, ai_moments, ai_moment_media, ai_moment_interactions
- [x] 4.6 Alembic 迁移: prompt_templates, prompt_blocks
- [x] 4.7 Alembic 迁移: token_usage_ledger, token_usage_daily, async_jobs
- [x] 4.8 Alembic 迁移: user_provider_credentials, user_model_profiles, external_data_sources
- [x] 4.9 Alembic 迁移: chat_memory_vectors (pgvector), 联合索引 idx_cmv_user_char
- [x] 4.10 验证所有迁移可正向/反向执行

## 5. 记忆表 CRUD + 冲突机制 (memory-tables, memory-conflict, memory-toggles)

- [x] 5.1 实现记忆表通用 CRUD API: `GET/PATCH/POST/DELETE /api/v1/memory/:table_name/:record_id`
- [x] 5.2 实现 CAS 版本锁: 用户编辑直接写入 version+1, AI 回写 CAS 检查
- [x] 5.3 实现 memory_audit_log 自动记录: 所有变更 (含 ai_auto_discarded)
- [x] 5.4 实现 memory_visibility_config API: 读取/更新显隐排序配置
- [x] 5.5 实现记忆开关 API: PATCH ai_characters 的 memory_recall_enabled / memory_write_enabled
- [x] 5.6 前端: MemoryHUD 组件 (常驻显示表1+2), MemoryDrawer (完整 6 表编辑)

## 6. LLM 网关 (llm-gateway)

- [x] 6.1 定义 LLMAdapter 抽象基类: generate(), stream(), embed(), vision(), normalizeUsage()
- [x] 6.2 实现 OpenAIAdapter (GPT/DeepSeek/兼容格式)
- [x] 6.3 实现 GeminiAdapter (Gemini 原生格式 + Nano Banana 生图)
- [x] 6.4 实现 ClaudeAdapter (Claude 原生格式)
- [x] 6.5 实现 NovelAIAdapter (生图专用: Base URL https://image.novelai.net, POST /ai/generate-image, 默认模型 nai-diffusion-4-5-full, v4_prompt+v4_negative_prompt+characterPrompts 结构, ZIP 响应解压)
- [x] 6.6 实现 Gateway 路由工厂: ModelPolicy.resolve(user_id, task_type) → Adapter 实例
- [x] 6.7 实现 Provider 凭证 API: 添加/删除/验证 API Key (AES-256-GCM 加密存储)
- [x] 6.8 实现模型配置 API: GET/PATCH /api/v1/settings/models/:task_type
- [x] 6.9 前端: 设置页模型配置 UI (按 task_type 分配 provider+model)

## 7. 聊天核心 + SSE 流式 (chat-streaming)

- [x] 7.1 实现对话 CRUD API: 创建/列表/归档会话
- [x] 7.2 实现消息发送 + SSE 流式响应: POST /api/v1/conversations/:id/messages → SSE stream
- [x] 7.3 实现 SSE 事件协议: message_start, content_chunk, memory_trigger, memory_update, token_usage, error, done
- [x] 7.4 实现对话分支: parent_id 树结构, regen_group_id, is_active 切换
- [x] 7.5 实现消息重新生成 API: POST /api/v1/messages/:id/regenerate
- [x] 7.6 实现消息编辑/删除 API: PATCH/DELETE /api/v1/messages/:id
- [x] 7.7 前端: MessageList (TanStack Virtual 虚拟滚动), MessageItem, ContentBlock 渲染工厂
- [x] 7.8 前端: SSE 客户端 (EventSource + 重连 + last_event_id), Zustand chatStore
- [x] 7.9 前端: BranchNavigator 分支切换 UI

## 8. RAG 记忆管线 (rag-pipeline)

- [ ] 8.1 实现 Embedding 服务: 调用配置的 embedding provider, 返回向量
- [ ] 8.2 实现文本分块器 (chunker): 按对话轮次分块, 含元数据 (date, time, topic, speakers)
- [ ] 8.3 实现 pgvector 检索器 (retriever): cosine similarity + user_id/character_id 过滤 + 动态 top-K
- [ ] 8.4 实现语义触发器 (trigger): 关键词匹配 → 加载表3/5/6, 常驻加载表1/2, 预算内加载表4
- [ ] 8.5 实现异步记忆回写 TaskIQ 任务: 分块 → embedding → 存储向量 → 更新结构化表
- [ ] 8.6 实现重要性评分器 (scorer): 情感强度 + 新颖度 + 用户参与度 → 0.0-1.0 分数
- [ ] 8.7 实现滚动压缩器 (compressor): recent_life_track ≤500字, recent_dynamics ≤300字
- [ ] 8.8 集成记忆开关检查: recall=false 跳过检索, write=false 跳过回写

## 9. Prompt 模板引擎 (prompt-engine)

- [ ] 9.1 实现模板 CRUD API: 创建/读取/更新/删除模板, 按 scope 过滤
- [ ] 9.2 实现块 CRUD + 排序 API: 添加/编辑/删除块, POST reorder
- [ ] 9.3 实现变量解析器: {{system.*}}, {{api.*}}, {{memory.*}}, {{rag.*}}, {{chat.*}}, {{user.*}}, {{custom.*}}
- [ ] 9.4 实现 Prompt 组装器: 按 order_no 拼接启用的块, 注入变量值
- [ ] 9.5 实现 Token 预算裁剪: 超出时从低优先级块开始丢弃
- [ ] 9.6 实现预览 API: POST /api/v1/prompts/render-preview
- [ ] 9.7 前端: PromptCanvas (@dnd-kit 拖拽画布), PromptBlock, VariableInjector, PromptPreview

## 10. 媒体存储 + 文件上传 (media-storage)

- [x] 10.1 实现文件上传 API: POST /api/v1/media/upload (multipart/form-data)
- [x] 10.2 实现本地存储: `storage/uploads/{user_id}/{year}/{month}/{filename}`, SHA-256 checksum
- [x] 10.3 实现文件类型验证: magic bytes 检测, 拒绝不允许的类型
- [x] 10.4 实现文件服务 API: GET /api/v1/media/:id → 返回文件 + Content-Type
- [x] 10.5 前端: FileUploader 组件 (拖拽上传), ImageLightbox 预览

## 11. 混合消息 (mixed-messages)

- [ ] 11.1 前端: ChatInput (TipTap 编辑器 + Markdown 快捷键)
- [ ] 11.2 前端: AttachmentPreview 区域 (图片/表情/文件预览 + 删除按钮)
- [ ] 11.3 前端: 发送逻辑 (提取 TipTap 纯文本 + 收集附件列表 → 组装 payload)
- [ ] 11.4 后端: 消息创建支持 attachments 数组, 写入 message_media 关联表
- [ ] 11.5 前端: 消息气泡渲染混合内容 (文字 + 图片网格 + 表情 + 文件卡片)

## 12. 表情包系统 (sticker-system)

- [x] 12.1 实现表情包 CRUD API: 创建包/添加贴纸/删除/搜索
- [x] 12.2 实现 AI 表情包匹配: 解析 [sticker:keyword] → trigger_keywords 匹配 → 返回最佳贴纸
- [x] 12.3 实现 AI 表情包识别: 用户发送贴纸 → 注入 label+emotion_tags 到上下文
- [x] 12.4 前端: StickerPicker (Popover 选择器), StickerGrid (管理页)

## 13. 生图功能 (image-generation)

- [ ] 13.1 实现 TagParser: 检测 `image###(...)###` 标签, 区分 NovelAI 结构化标签 vs Nano Banana 自然语言
- [ ] 13.2 实现标签模式管线: 解析 → 替换为 [generating_image:job_id] → 创建 async_job
- [ ] 13.3 实现 NovelAI 生图: 调用 Image API (https://image.novelai.net/ai/generate-image) → 构建 v4_prompt/v4_negative_prompt → 接收 ZIP → 解压 PNG → 存储图片
- [ ] 13.4 实现 Nano Banana 生图: 调用 Gemini image API → 存储图片
- [ ] 13.5 实现外置模式: LLM 生成 prompt → 异步生图 → 独立返回
- [ ] 13.6 实现 job 状态机: pending → running → completed|failed, max 3 retries
- [ ] 13.7 实现 SSE image_job 事件通知: 完成时推送 {job_id, status, url}
- [ ] 13.8 前端: ImageGenPlaceholder (加载占位 → 替换为真实图片)

## 14. AI 日记 (ai-diary)

- [ ] 14.1 实现日记生成 TaskIQ 定时任务: 凌晨 02:00 (用户时区), 检查前日互动
- [ ] 14.2 实现日记 LLM 生成: 读取记忆上下文 → diary scope 模板 → 生成内容
- [ ] 14.3 实现日记内容并入记忆: 向量化 + 存储到 chat_memory_vectors (source_type=diary)
- [ ] 14.4 实现日记 API: GET /api/v1/diary?date= , GET /api/v1/diary/list?from=&to=
- [ ] 14.5 前端: DiaryCalendar (日历导航 + 高亮有日记的日期), DiaryEntry (阅读页)

## 15. AI 朋友圈 (ai-moments)

- [ ] 15.1 实现朋友圈发布 TaskIQ 任务: 随机概率 + 事件触发, LLM 生成内容
- [ ] 15.2 实现朋友圈互动 API: 点赞/评论, AI 自动回复评论
- [ ] 15.3 实现朋友圈内容并入记忆: 向量化 + 存储 (source_type=moment)
- [ ] 15.4 实现 Feed API: GET /api/v1/moments/feed?cursor= (cursor-based 分页)
- [ ] 15.5 前端: MomentsFeed (TanStack Virtual 无限滚动), MomentCard (动态卡片 + 互动)

## 16. Token 追踪 (token-tracking)

- [ ] 16.1 实现 token_usage_ledger 自动记录: LLM Gateway 每次调用后写入
- [ ] 16.2 实现每日汇总 TaskIQ 任务: 聚合 ledger → token_usage_daily
- [ ] 16.3 实现用量 API: GET /api/v1/usage/tokens/history, GET /api/v1/usage/tokens/summary
- [ ] 16.4 前端: TokenDisplay (聊天页可开关), 用量历史图表 (设置页)

## 17. 用户备份 (user-backup)

- [ ] 17.1 实现每日自动备份 TaskIQ 任务: 导出用户数据 + 文件 → tar.gz
- [ ] 17.2 实现 7 天滚动清理: 新备份成功后删除超过 7 天的旧备份
- [ ] 17.3 实现备份列表 API: 返回可用备份 (日期 + 大小)
- [ ] 17.4 实现手动恢复 API: 选择备份 → 解包恢复 → 恢复期间只读
- [ ] 17.5 实现手动导出/导入 API: POST /api/v1/data/export, POST /api/v1/data/import
- [ ] 17.6 前端: 备份管理 UI (备份列表 + 恢复按钮 + 导出/导入)

## 18. 前端核心 UI + 响应式

- [ ] 18.1 实现 AppLayout: 侧边栏 (会话列表 + 人物选择 + 导航) + 主内容区 + 移动端底部导航
- [ ] 18.2 实现响应式适配: 移动端 breakpoint, dvh 视口, 触控优化
- [ ] 18.3 实现 PWA 配置: manifest.json, service worker, 离线 App Shell 缓存
- [ ] 18.4 实现 Framer Motion 动画: 消息滑入, 卡片展开, 点赞跳动, 页面切换
- [ ] 18.5 实现深色/浅色主题 (温暖亲密风格)

## 19. 集成测试 + 部署

- [ ] 19.1 端到端联调: 注册 → 创建人物 → 聊天 → 记忆生成 → RAG 检索 → 日记/朋友圈
- [ ] 19.2 性能测试: 检索延迟 < 200ms, SSE 首字节 < 500ms, 前端 LCP < 2s
- [ ] 19.3 Docker 生产配置: 健康检查, 自动重启, 日志收集
- [ ] 19.4 编写 README: 部署指南, 环境变量说明, 开发指南
