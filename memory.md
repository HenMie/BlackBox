# BlackBox 记忆方案（情感陪伴版）

## 第一部分：通俗详解（给人看）

### 1. 一句话先说清

这套记忆不是为了“答题正确率”，而是为了让角色在长期陪伴里“记得你、懂关系、会在重要日子有温度地回应”。

---

### 2. 为什么情感陪伴场景的记忆不一样

普通 LLM 聊天更关注一次对话是否回答正确。

情感陪伴更关注这些长期指标：

- 关系连续性：今天的对话要和昨天、上周、上月连起来。
- 情绪稳定性：角色不能在核心关系事实上反复“失忆”或“人设漂移”。
- 纪念感：重要节点（节日、纪念日）要可被看见、被提醒、被表达。
- 可解释性：用户能看到记忆系统是否在工作（召回了什么、写入是否触发）。

所以本项目把记忆拆成两条并行链路：

1. **结构化记忆**：存稳定关系事实。
2. **向量记忆**：存语义相关片段，增强“想起细节”的能力。

---

### 3. 当前系统里“记了什么”

#### 3.1 结构化记忆（6 类）

- `memory_world_anchor`：世界观与长期生活轨迹。
- `memory_mental_state`：身心状态、阶段心境。
- `memory_characters`：人物关系。
- `memory_tasks`：待办与约定。
- `memory_chat_summaries`：对话摘要。
- `memory_events`：事件（现在也承载纪念日条目）。

这些表都按 `user_id + character_id` 隔离，避免串档。

#### 3.2 向量记忆

- `chat_memory_vectors`：聊天分块后的 embedding 和重要性分数。

它负责“相似语义召回”，比如你提到“上次我们看电影”，能找回相关片段。

#### 3.3 纪念日与节日

- 自定义纪念日：用 `memory_events` 中 `content.kind = "anniversary"` 管理。
- 节日偏好：用 `calendar_festival_preferences`（`FestivalPreference`）按角色维护显示开关。

---

### 4. 聊天时，记忆如何被召回

入口是 `stream_chat_response`。

先看角色级开关：

- `memory_recall_enabled`：是否启用召回。

如果开启，系统会并行准备两类内容：

1. **结构化触发加载（load_memory_context）**
   - `world_anchor`、`mental_state` 默认始终加载。
   - `characters/chat_summaries/events` 按关键词或 `trigger_mode=always` 加载。
   - `tasks` 在预算允许时加载。
2. **向量检索（retrieve）**
   - 对当前用户输入做 embedding。
   - 在 `chat_memory_vectors` 里做 Top-K 语义召回。

最后把这些上下文注入系统提示词，让回复具备“记忆感”。

---

### 5. 聊天后，记忆如何写回

角色开关：

- `memory_write_enabled`：是否启用写回。

若开启，回复完成后会异步入队 `memory_writeback_task`：

1. 拉取当前轮相关消息。
2. 分块（按轮次）避免超长。
3. 批量 embedding。
4. 计算重要性分数。
5. 写入 `chat_memory_vectors`。
6. 对长期字段做压缩，避免无限膨胀。

这使系统形成闭环：越聊越“懂你”。

---

### 6. 用户现在能看到哪些“记忆正在工作”的信号

这是情感陪伴很关键的一点：不仅要工作，还要“可被感知”。

#### 6.1 角色级可见开关（默认开启）

- `memory_recall_visible_in_chat`
- `memory_write_visible_in_chat`

不同角色可独立配置，适配不同互动风格。

#### 6.2 聊天页状态条

聊天 SSE 会发两类事件：

- `memory_trigger`：召回侧（加载了哪些表、向量命中数）。
- `memory_update`：写回侧（当前是 `enqueued` 已入队）。

前端 `MemoryStatusStrip` 会显示这些状态，用户能直观看到“记忆系统在运转”。

---

### 7. 纪念日历（情感场景核心能力）

社交页已经新增 `calendar` 标签，支持：

- 月历可视化查看节日和纪念日。
- 纪念日新增、编辑、删除。
- 节日开关（按角色）启用/禁用。

当前纪念日展示逻辑是“按月日复现”，即：

- 例如 2024-02-14 创建的纪念日，在 2026 年 2 月仍会出现。
- `2/29` 在非闰年映射到 `2/28`。

这比“必须同年才显示”更适合陪伴场景。

---

### 8. 对情感陪伴最关键的优化建议（按优先级）

#### P0：关系稳定优先

- 强化 `memory_characters` 的关系主事实，避免被短期语义噪声覆盖。
- 对“称呼偏好、边界、禁忌话题、安抚方式”等建立明确结构字段。

#### P1：纪念日语义升级

- 纪念日增加类型（相识、告白、约会、生日、自定义）。
- 在当天触发回复风格模板（更有仪式感）。

#### P1：情绪记忆闭环

- 从对话中抽取阶段情绪轨迹（而非单点情绪）。
- 召回时优先加载“最近低落/冲突后的修复线索”。

#### P2：记忆可解释性增强

- 在状态条增加“本次召回摘要”可展开视图（默认简洁）。
- 让用户可一键纠正错误记忆并即时生效。

---

### 9. 当前方案的边界与现实取舍

- 七夕/中秋目前是固定公历近似日期，不是农历动态换算。
- 写回是异步队列，展示的是“已入队”而非“已落库完成”。
- 记忆质量仍依赖上游抽取/评分策略，后续可继续精调。

---

### 10. 小结

当前系统已经具备情感陪伴应用最关键的三件事：

- 记得住（结构化 + 向量双链路）。
- 看得见（聊天页召回/写入状态可见，角色级开关）。
- 有纪念感（可视化纪念日历 + 节日偏好 + 纪念日 CRUD）。

后续重点是“关系语义的精细化”，让角色从“能记住”进一步进化到“更懂你”。


## 第二部分：技术文档（给 AI 读取）

### A. Goals

```yaml
product_type: emotional_companion
core_objectives:
  - relationship_continuity
  - emotion_stability
  - anniversary_awareness
  - transparent_memory_runtime
non_goals:
  - generic_qa_only_optimization
```

### B. Runtime Toggles (Character-level)

```yaml
model: AICharacter
fields:
  memory_recall_enabled: bool(default=true)
  memory_write_enabled: bool(default=true)
  memory_recall_visible_in_chat: bool(default=true)
  memory_write_visible_in_chat: bool(default=true)

api:
  patch: /api/v1/characters/{character_id}/memory-toggles
  schema: MemoryToggleUpdate
```

### C. Memory Data Contract

```yaml
structured_memory_tables:
  - memory_world_anchor
  - memory_mental_state
  - memory_characters
  - memory_tasks
  - memory_chat_summaries
  - memory_events

vector_memory_table:
  - chat_memory_vectors

calendar_tables:
  - memory_events (content.kind == "anniversary")
  - calendar_festival_preferences

isolation:
  key: [user_id, character_id]
```

### D. Calendar API Contract

```yaml
base: /api/v1/calendar
endpoints:
  - GET /{character_id}?year=&month=
  - GET /{character_id}/festivals/preferences
  - PATCH /{character_id}/festivals/preferences/{festival_code}
  - POST /{character_id}/anniversaries
  - PATCH /{character_id}/anniversaries/{event_id}
  - DELETE /{character_id}/anniversaries/{event_id}

anniversary_display_rule:
  match: month/day recurrence
  leap_day_fallback: 02-29 -> 02-28 in non-leap year
```

### E. Retrieval Pipeline

```yaml
entrypoint: stream_chat_response

if memory_recall_enabled:
  structured_path:
    function: load_memory_context
    always_load: [world_anchor, mental_state]
    semantic_or_always: [characters, chat_summaries, events]
    budget_dependent: [tasks]
    visibility_source: memory_visibility_config
  vector_path:
    embed: embed_text
    retrieve: retrieve(top_k=5)
    source: chat_memory_vectors
  prompt_injection:
    append_to_system_prompt: true

chat_visible_event:
  name: memory_trigger
  emitted_when: memory_recall_visible_in_chat == true
  payload:
    - message_id
    - tables_loaded
    - loaded_tables
    - vector_hit_count
```

### F. Writeback Pipeline

```yaml
trigger:
  condition:
    - memory_write_enabled == true
    - assistant_msg.content is not empty
  task: memory_writeback_task

pipeline:
  - load_messages
  - chunk_by_turns
  - embed_texts
  - score_importance
  - insert chat_memory_vectors
  - run_compression

chat_visible_event:
  name: memory_update
  emitted_when: memory_write_visible_in_chat == true
  payload:
    - message_id
    - status (current: enqueued)
```

### G. Frontend Visibility Contract

```yaml
chat_store:
  state: memoryStatus
  sse_handlers:
    memory_trigger:
      map: [loaded_tables, vector_hit_count, tables_loaded]
    memory_update:
      map: [status]

ui:
  component: MemoryStatusStrip
  controls:
    recallVisible <- character.memory_recall_visible_in_chat
    writeVisible <- character.memory_write_visible_in_chat
```

### H. Backup/Restore Coverage

```yaml
backup_service:
  must_include:
    - calendar_festival_preferences
  checkpoints:
    - _USER_TABLES
    - _DIRECT_USER_ID_TABLES
    - _IMPORT_ORDER
    - direct_delete_order
```

### I. Emotional Companion Optimization Roadmap

```yaml
phase_p0:
  - stabilize_relationship_facts_in_memory_characters
  - add preference/boundary fields for emotional safety

phase_p1:
  - anniversary_type taxonomy (meet/birthday/confession/custom)
  - anniversary_day response style templates
  - emotional_trajectory extraction into mental_state timeline

phase_p2:
  - explainable memory panel (recall reason + source)
  - one-click user correction loop with high-priority merge
```

### J. File Anchors

- `backend/app/models/ai_character.py:27`
- `backend/app/routers/characters.py:157`
- `backend/app/services/chat.py:183`
- `backend/app/services/chat.py:226`
- `backend/app/services/chat.py:326`
- `backend/app/services/rag/trigger.py:100`
- `backend/app/services/rag/retriever.py:1`
- `backend/app/services/rag/writeback.py:19`
- `backend/app/routers/calendar.py:30`
- `backend/app/routers/calendar.py:100`
- `backend/app/routers/calendar.py:138`
- `backend/app/services/backup.py:56`
- `backend/app/services/backup.py:129`
- `frontend/src/stores/chat-store.ts:339`
- `frontend/src/components/memory-status-strip.tsx:27`
- `frontend/src/components/anniversary-calendar.tsx:291`

