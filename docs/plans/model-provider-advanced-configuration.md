# 模型服务商与高级模型配置开发规划

## 目标

建立从 models.dev 元数据导入、Provider 请求适配、管理员配置到会话级参数覆盖的完整链路。模型能力必须可追溯，运行时只发送当前模型和服务商支持的参数，并对不兼容配置给出明确错误。

## 设计原则

- models.dev 负责模型事实元数据；管理员覆盖必须显式记录。
- Provider adapter 负责把统一产品参数转换为服务商请求格式。
- 管理员默认值、会话覆盖值和单次请求覆盖值分层保存。
- capability gating 在请求发送前执行，不静默发送或丢弃不支持的参数。
- 高级字段保留原始 JSON，同时只把产品真正支持的字段做成表单。

## 阶段一：完整接入 models.dev 元数据

### 范围

- 保存 `capabilities`、`modalities`、`limit`、`cost`、`reasoning_options`、`interleaved`。
- 支持上下文窗口、输入限制、输出限制及缓存/推理 token 价格。
- 保留原始目录数据和 schema 版本，支持重复导入去重。
- 明确价格单位为 USD / million tokens。

### 交付物

- 数据库字段或版本化 JSON 契约。
- 目录导入归一化器。
- 重复导入、价格映射、能力映射测试。

### 验收

- 导入后元数据与 models.dev 一致且可追溯。
- 手工覆盖不会被普通同步覆盖。
- 导入失败返回具体字段错误。

## 阶段二：Provider Adapter 与统一请求参数

### 统一参数

`temperature`、`top_p`、`top_k`、`max_output_tokens`、`reasoning_effort`、`reasoning_budget`、`reasoning_enabled`、`response_format`、`parallel_tool_calls`。

### 范围

- OpenAI Responses、OpenAI Chat Completions、Anthropic、Gemini、OpenAI-compatible adapter。
- 支持 effort、budget、toggle 三类 reasoning 选项。
- 支持 `interleaved.field`。
- 根据模型与 Provider 能力过滤请求参数。

### 验收

- 每类 Provider 使用正确参数路径。
- 不支持 temperature 的 reasoning 模型不会收到 temperature/top_p。
- 不兼容参数在请求前返回明确错误。
- 每个 adapter 有请求快照测试。

## 阶段三：管理员模型配置界面

### 界面分区

1. 基础信息：模型 ID、显示名、类型、上下文和输出限制。
2. 能力：推理、工具、结构化输出、视觉、音频、图片生成。
3. 推理设置：开关、effort、token budget 或组合配置。
4. 生成参数：temperature、Top P、Top K、惩罚项、seed、最大输出。
5. Provider 扩展参数：结构化表单和 JSON 编辑。
6. 价格与限制：输入、输出、缓存、推理 token 价格。

### 验收

- 仅显示当前模型支持的配置项。
- 保存并重新打开后配置完整保留。
- 中英文消息、键盘操作和错误状态完整。
- 组件测试与管理员浏览器测试通过。

## 阶段四：会话级覆盖与运行时校验

### 范围

- 管理员默认参数、会话临时覆盖、单次请求覆盖。
- 请求前 capability gating、上下文窗口和输出限制校验。
- 记录最终生效模型、Provider 和参数到日志/token ledger。
- 聊天界面显示当前生效模型、Provider、推理级别和 token 限制。

### 验收

- 会话覆盖不修改管理员默认值。
- 参数冲突在请求前暴露为可读错误。
- 日志可还原一次请求的最终配置。
- Rust 单测、前端测试、E2E 和 clippy 全部通过。

## 依赖与顺序

阶段一是数据契约基础；阶段二依赖阶段一的能力和请求元数据；阶段三依赖前两阶段稳定的字段和 adapter 能力；阶段四最后接入用户交互和运行时持久化。

每阶段完成后先通过对应验收，再进入下一阶段。未支持的 Provider-specific 参数保留在原始元数据中，但不得在运行时自动发送。
