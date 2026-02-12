# BlackBox 后端框架组织优化方案

> 基于对 11,500 行后端代码、16 个路由、24 个模型、17 个 Schema、29 个 Service 的逐文件分析。

---

## 目录

1. [现状诊断](#1-现状诊断)
2. [优化一：Model 层 — 消除列定义重复](#2-优化一model-层--消除列定义重复)
3. [优化二：常量治理 — 消灭 Magic Strings](#3-优化二常量治理--消灭-magic-strings)
4. [优化三：Router 层 — 通用资源获取与错误处理](#4-优化三router-层--通用资源获取与错误处理)
5. [优化四：Router 层 — Generic CRUD Mixin](#5-优化四router-层--generic-crud-mixin)
6. [优化五：Schema 层 — Base Schema 与字段复用](#6-优化五schema-层--base-schema-与字段复用)
7. [优化六：Service 层 — 消除跨文件重复](#7-优化六service-层--消除跨文件重复)
8. [优化七：异常体系 — 统一业务异常](#8-优化七异常体系--统一业务异常)
9. [优化八：配置外部化 — Prompt Template 与 Catalog](#9-优化八配置外部化--prompt-template-与-catalog)
10. [优化九：目录结构调整](#10-优化九目录结构调整)
11. [实施路线图](#11-实施路线图)
12. [不做什么](#12-不做什么)

---

## 1. 现状诊断

### 1.1 量化指标

| 维度 | 现状 | 问题 |
|------|------|------|
| `_get_user_*` 资源获取函数 | 18 个，分散在各 router 文件 | 每个都是 select→scalar→if not→404 的复制粘贴 |
| `setattr` 循环更新模式 | 20+ 处 | 同样的 `model_dump(exclude_unset=True)` + for loop |
| `id/created_at/updated_at` 列定义 | 24 个 model 各写一遍 | 完全相同的 3 行 × 24 = 72 行重复 |
| Magic string 枚举值 | 12 类，散布 30+ 文件 | 无 Python Enum，靠字符串字面量匹配 |
| `Depends(get_current_user)` + `Depends(get_db)` | 115 个路由中 112 个都写 | 无法省略，但可以通过 Annotated 简化 |
| 重复工具函数 | `_make_key_hint` × 2, `_VALIDATION_ENDPOINTS` × 2 | providers.py 和 model_presets.py 各有一份 |
| Inline prompt template | 50+ 行字符串字面量 | 写死在 table_fill.py 中 |
| HTTP status code 风格 | 混用 `404` 和 `status.HTTP_404_NOT_FOUND` | 无统一约定 |

### 1.2 影响评估

- **开发效率**：新增 CRUD 路由需复制 ~80 行样板代码
- **一致性**：错误消息、状态码风格、分页方式在各 router 间不一致
- **可维护性**：修改通用逻辑（如资源获取的 404 行为）需要改 18 处
- **类型安全**：字符串枚举值打错字只能运行时发现

### 1.3 做得好的地方（不需要改动）

- Service 层与 FastAPI 零耦合，100% 框架无关
- LLM Adapter 抽象基类设计良好
- RAG pipeline 模块拆分清晰（7 个独立职责模块）
- Alembic 迁移编号有序、有 downgrade
- 数据隔离（user_id scoping）一致性高

---

## 2. 优化一：Model 层 — 消除列定义重复

### 2.1 问题

24 个 model 中每个都手写：

```python
id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
```

部分 model 还重复 `user_id` FK 定义。

### 2.2 方案

在 `app/db.py` 中新增 Mixin：

```python
# app/db.py

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class IDMixin:
    """提供 UUID 主键。"""
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class TimestampMixin:
    """提供 created_at + updated_at。"""
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CreatedAtMixin:
    """仅提供 created_at（用于 append-only 表）。"""
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class UserScopedMixin:
    """提供 user_id FK（CASCADE）。"""
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
```

### 2.3 使用示例

**改前** (`app/models/user.py`)：
```python
class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # ... 6 more columns
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
```

**改后**：
```python
class User(IDMixin, TimestampMixin, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # ... 6 more columns (无需写 id, created_at, updated_at)
```

**Append-only 表**（如 `TokenUsageLedger`、`Message`、`MemoryAuditLog`）：
```python
class TokenUsageLedger(IDMixin, CreatedAtMixin, UserScopedMixin, Base):
    __tablename__ = "token_usage_ledger"
    # 仅写业务字段
```

### 2.4 影响范围

- 修改文件：`app/db.py` + 15 个 model 文件
- 删除代码量：~72 行重复列定义
- Alembic 迁移：**不需要新迁移**（Mixin 不改变数据库 schema）
- 风险：低（纯代码组织变更，ORM 行为不变）

---

## 3. 优化二：常量治理 — 消灭 Magic Strings

### 3.1 问题清单

当前散布在代码中的字符串字面量：

| 类别 | 值 | 出现位置 |
|------|-----|---------|
| 用户状态 | `"active"`, `"restoring"` | deps.py, backup.py, models/user.py |
| 会话状态 | `"active"`, `"archived"` | conversations.py, models/conversation.py |
| 任务状态 | `"pending"` | models/memory.py |
| 消息角色 | `"user"`, `"assistant"`, `"system"` | conversations.py, chat.py, prompts.py |
| Prompt scope | `"chat"`, `"diary"`, `"moment"` | prompts.py, prompt_schemes.py, characters.py |
| 任务类型 | `"main_chat"`, `"embedding"`, `"memory_analysis"`, `"image_generation"`, `"vision"` | model_config.py, gateway.py |
| 提供商名称 | `"openai"`, `"gemini"`, `"claude"`, `"deepseek"`, `"novelai"` | providers.py, model_presets.py, gateway.py |
| 交互类型 | `"like"`, `"comment"` | moments.py |
| 触发模式 | `"always"`, `"semantic"`, `"manual"` | memory.py schema |
| Job 状态 | `"pending"`, `"running"`, `"completed"`, `"failed"` | backup.py, models/async_job.py |
| 记忆表名 | `"world_anchor"`, `"mental_state"`, `"characters"`, ... | memory.py service/router |
| 节日代码 | `"new_year"`, `"valentines_day"`, `"qixi"`, ... | calendar.py |

### 3.2 方案

新建 `app/constants.py`，用 `StrEnum` 统一管理：

```python
# app/constants.py
from enum import StrEnum


class UserStatus(StrEnum):
    ACTIVE = "active"
    RESTORING = "restoring"


class ConversationStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class PromptScope(StrEnum):
    CHAT = "chat"
    DIARY = "diary"
    MOMENT = "moment"


class TaskType(StrEnum):
    MAIN_CHAT = "main_chat"
    EMBEDDING = "embedding"
    MEMORY_ANALYSIS = "memory_analysis"
    IMAGE_GENERATION = "image_generation"
    VISION = "vision"


class LLMProvider(StrEnum):
    OPENAI = "openai"
    DEEPSEEK = "deepseek"
    GEMINI = "gemini"
    CLAUDE = "claude"
    NOVELAI = "novelai"


class InteractionType(StrEnum):
    LIKE = "like"
    COMMENT = "comment"


class TriggerMode(StrEnum):
    ALWAYS = "always"
    SEMANTIC = "semantic"
    MANUAL = "manual"


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class MemoryTable(StrEnum):
    WORLD_ANCHOR = "world_anchor"
    MENTAL_STATE = "mental_state"
    CHARACTERS = "characters"
    TASKS = "tasks"
    CHAT_SUMMARIES = "chat_summaries"
    EVENTS = "events"
```

### 3.3 迁移方式

以 `deps.py` 为例：

```python
# 改前
if user.status not in ("active", "restoring"):

# 改后
from app.constants import UserStatus
if user.status not in (UserStatus.ACTIVE, UserStatus.RESTORING):
```

以 `memory.py` service 为例：

```python
# 改前
MEMORY_TABLE_MAP = {
    "world_anchor": MemoryWorldAnchor,
    ...
}

# 改后
from app.constants import MemoryTable
MEMORY_TABLE_MAP = {
    MemoryTable.WORLD_ANCHOR: MemoryWorldAnchor,
    ...
}
```

### 3.4 注意事项

- `StrEnum` 继承 `str`，所以 `MemoryTable.WORLD_ANCHOR == "world_anchor"` 为 `True`
- 数据库中存储的仍然是字符串，**无需迁移**
- SQLAlchemy model 的 `default=` 可直接用枚举值：`default=JobStatus.PENDING`
- Pydantic schema 中 `Literal["chat", "diary", "moment"]` 可改为 `PromptScope` 类型

### 3.5 影响范围

- 新建文件：`app/constants.py`（1 个）
- 修改文件：~30 个（所有使用字符串字面量的文件）
- 风险：低（StrEnum 向后兼容 str 比较）

---

## 4. 优化三：Router 层 — 通用资源获取与错误处理

### 4.1 问题

18 个 `_get_user_*` 函数遍布各 router，每个都是同一个模式：

```python
async def _get_user_character(db, user_id, character_id):
    result = await db.execute(
        select(AICharacter).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    character = result.scalar_one_or_none()
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")
    return character
```

唯一不同的是：Model 类名、参数名、错误消息。

### 4.2 方案

新建 `app/shortcuts.py`，提供泛型资源获取：

```python
# app/shortcuts.py
import uuid
from typing import TypeVar

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base

T = TypeVar("T", bound=Base)


async def get_or_404(
    db: AsyncSession,
    model: type[T],
    *,
    id: uuid.UUID,
    user_id: uuid.UUID,
    detail: str | None = None,
) -> T:
    """按 id + user_id 获取资源，不存在则抛 404。"""
    stmt = select(model).where(model.id == id, model.user_id == user_id)
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if not obj:
        name = model.__tablename__.rstrip("s").replace("_", " ").title()
        raise HTTPException(status_code=404, detail=detail or f"{name} not found")
    return obj


async def get_or_404_by(
    db: AsyncSession,
    model: type[T],
    *,
    detail: str | None = None,
    **filters,
) -> T:
    """按任意条件获取资源，不存在则抛 404。适用于非标准查询。"""
    stmt = select(model)
    for attr, value in filters.items():
        stmt = stmt.where(getattr(model, attr) == value)
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if not obj:
        name = model.__tablename__.rstrip("s").replace("_", " ").title()
        raise HTTPException(status_code=404, detail=detail or f"{name} not found")
    return obj
```

### 4.3 使用示例

```python
# 改前 (characters.py)
async def _get_user_character(db, user_id, character_id):
    result = await db.execute(
        select(AICharacter).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    character = result.scalar_one_or_none()
    if not character:
        raise HTTPException(status_code=404, detail="Character not found")
    return character

# 在路由中使用
character = await _get_user_character(db, user.id, character_id)


# 改后 (characters.py)
from app.shortcuts import get_or_404

# 在路由中直接使用
character = await get_or_404(db, AICharacter, id=character_id, user_id=user.id)
```

### 4.4 影响范围

- 新建文件：`app/shortcuts.py`
- 修改文件：~12 个 router 文件（删除各自的 `_get_user_*` 函数）
- 删除代码量：~120 行（18 个函数 × ~7 行）
- 风险：低

---

## 5. 优化四：Router 层 — Generic CRUD Mixin

### 5.1 问题

标准 CRUD 路由（list / get / create / patch / delete）在以下 router 中重复度极高：

- characters.py (6 routes)
- stickers.py — packs 部分 (5 routes)
- prompts.py — templates 部分 (5 routes)
- model_presets.py (5 routes)
- prompt_schemes.py (5 routes)
- calendar.py — anniversaries 部分 (4 routes)

每个都遵循同一模式：

```
POST   ""              → create (model_dump → Model() → db.add → commit → refresh)
GET    ""              → list   (select → where user_id → order_by → scalars.all)
GET    "/{id}"         → get    (get_or_404)
PATCH  "/{id}"         → update (get_or_404 → model_dump(exclude_unset) → setattr loop → commit)
DELETE "/{id}"         → delete (get_or_404 → db.delete → commit)
```

### 5.2 方案

创建 CRUD 路由工厂函数。不使用类继承（保持 FastAPI 原生风格），而是用函数生成路由：

```python
# app/crud_factory.py
import uuid
from typing import TypeVar

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base, get_db
from app.deps import get_current_user
from app.models.user import User
from app.shortcuts import get_or_404

M = TypeVar("M", bound=Base)


def generate_crud_routes(
    router: APIRouter,
    *,
    model: type[M],
    create_schema: type[BaseModel],
    update_schema: type[BaseModel],
    response_schema: type[BaseModel],
    path_id_name: str = "id",
    user_fk: str = "user_id",
    order_by: str = "created_at",
    extra_create_fields: dict | None = None,
):
    """
    为 router 注册标准 CRUD 五件套。

    适用于符合以下条件的资源：
    - 有 id 主键 + user_id 外键
    - Create/Update 是 Pydantic BaseModel
    - 无需额外的 create 前/后钩子

    对于需要自定义逻辑的路由（如 conversations 的 SSE），不使用此工厂。
    """

    @router.post("", response_model=response_schema, status_code=status.HTTP_201_CREATED)
    async def create(
        body: create_schema,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        data = body.model_dump()
        if extra_create_fields:
            data.update(extra_create_fields)
        data[user_fk] = user.id
        obj = model(**data)
        db.add(obj)
        await db.commit()
        await db.refresh(obj)
        return obj

    @router.get("", response_model=list[response_schema])
    async def list_all(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        stmt = (
            select(model)
            .where(getattr(model, user_fk) == user.id)
            .order_by(getattr(model, order_by))
        )
        result = await db.execute(stmt)
        return result.scalars().all()

    @router.get("/{item_id}", response_model=response_schema)
    async def get_one(
        item_id: uuid.UUID,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        return await get_or_404(db, model, id=item_id, user_id=user.id)

    @router.patch("/{item_id}", response_model=response_schema)
    async def update(
        item_id: uuid.UUID,
        body: update_schema,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        obj = await get_or_404(db, model, id=item_id, user_id=user.id)
        for key, value in body.model_dump(exclude_unset=True).items():
            setattr(obj, key, value)
        await db.commit()
        await db.refresh(obj)
        return obj

    @router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete(
        item_id: uuid.UUID,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        obj = await get_or_404(db, model, id=item_id, user_id=user.id)
        await db.delete(obj)
        await db.commit()
```

### 5.3 使用示例

```python
# app/routers/model_presets.py (改后)

router = APIRouter(prefix="/api/v1/model-presets", tags=["model-presets"])

# 标准 CRUD 一行注册
generate_crud_routes(
    router,
    model=ModelPreset,
    create_schema=ModelPresetCreate,
    update_schema=ModelPresetUpdate,
    response_schema=ModelPresetResponse,
)

# 非标准路由仍然手写
@router.post("/validate")
async def validate_preset(...):
    ...
```

### 5.4 适用范围与限制

| Router | 能否使用工厂 | 原因 |
|--------|-------------|------|
| model_presets.py | 完全适用 | 标准 CRUD + 额外 validate 路由 |
| prompt_schemes.py | 完全适用 | 标准 CRUD + 额外 bound-characters 路由 |
| characters.py | 部分适用 | create 需要 validate template bindings（需钩子） |
| prompts.py (templates) | 部分适用 | update 需要 scope 验证 |
| stickers.py (packs) | 完全适用 | 标准 CRUD |
| conversations.py | 不适用 | SSE streaming、分支逻辑、消息子资源 |
| memory.py | 不适用 | CAS 版本控制、多表类型路由 |
| calendar.py | 不适用 | 节日目录、日期计算逻辑复杂 |

**原则：工厂只覆盖纯 CRUD 路由。有自定义逻辑的路由手写。**

### 5.5 影响范围

- 新建文件：`app/crud_factory.py`
- 简化 router：~5 个文件（每个删除 ~60 行样板代码）
- 删除代码量：~300 行
- 风险：中（需测试每个生成的路由行为与原实现一致）

---

## 6. 优化五：Schema 层 — Base Schema 与字段复用

### 6.1 问题

Response schema 中 `id`, `created_at`, `updated_at`, `model_config = {"from_attributes": True}` 在 17 个 schema 文件中重复：

```python
class CharacterResponse(BaseModel):
    id: uuid.UUID
    # ... 业务字段
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}

class StickerPackResponse(BaseModel):
    id: uuid.UUID
    # ... 业务字段
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}
```

### 6.2 方案

新建 `app/schemas/base.py`：

```python
# app/schemas/base.py
import uuid
from datetime import datetime

from pydantic import BaseModel


class OrmBase(BaseModel):
    """所有 Response schema 的基类，自动支持 from_attributes。"""
    model_config = {"from_attributes": True}


class TimestampedResponse(OrmBase):
    """带 id + timestamps 的标准 Response 基类。"""
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class CreatedOnlyResponse(OrmBase):
    """带 id + created_at 的 Response 基类（用于 append-only 数据）。"""
    id: uuid.UUID
    created_at: datetime
```

### 6.3 使用示例

```python
# 改前
class CharacterResponse(BaseModel):
    id: uuid.UUID
    name: str
    avatar_url: str | None
    # ... 10 more fields
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}

# 改后
from app.schemas.base import TimestampedResponse

class CharacterResponse(TimestampedResponse):
    name: str
    avatar_url: str | None
    # ... 10 more fields (无需写 id, created_at, updated_at, model_config)
```

### 6.4 影响范围

- 新建文件：`app/schemas/base.py`
- 修改文件：~15 个 schema 文件
- 删除代码量：~60 行（每文件 ~4 行 × 15）
- 风险：低

---

## 7. 优化六：Service 层 — 消除跨文件重复

### 7.1 重复一：`_make_key_hint`

`providers.py` 和 `model_presets.py` 各有一份完全相同的函数：

```python
def _make_key_hint(api_key: str) -> str:
    if len(api_key) <= 8:
        return "****"
    return f"{api_key[:4]}...{api_key[-4:]}"
```

**移到** `app/services/crypto.py`，与已有的加解密函数放在一起。

### 7.2 重复二：`_VALIDATION_ENDPOINTS`

`providers.py` 和 `model_presets.py` 各维护一份 API 验证端点配置：

```python
_VALIDATION_ENDPOINTS: dict[str, dict] = {
    "openai": {"url": "https://api.openai.com/v1/models", ...},
    "claude": {"url": "https://api.anthropic.com/v1/messages", ...},
    ...
}
```

**移到** `app/services/provider_validation.py`，提供统一的 `validate_api_key(provider, key, base_url)` 函数。

### 7.3 重复三：Template/Scheme binding 验证

`characters.py` 中的 `_validate_template_bindings` 和 `_validate_scheme_bindings` 是业务逻辑，不应在 router 层：

```python
async def _validate_template_bindings(db, user_id, data):
    for field, expected_scope in _TEMPLATE_SCOPE_MAP.items():
        tid = data.get(field)
        if tid is not None:
            result = await db.execute(
                select(PromptTemplate).where(
                    PromptTemplate.id == tid,
                    PromptTemplate.user_id == user_id,
                    PromptTemplate.scope == expected_scope,
                )
            )
            if not result.scalar_one_or_none():
                raise HTTPException(400, f"Invalid {expected_scope} prompt template")
```

**移到** `app/services/character.py`（新建），抛自定义业务异常而非 HTTPException。

### 7.4 重复四：`_count_template_bindings`

`prompts.py` 和 `prompt_schemes.py` 中都有计算模板绑定数的逻辑。

**移到** `app/services/prompt.py`（如已存在则合并）。

### 7.5 影响范围

- 修改/新建文件：~6 个
- 删除代码量：~80 行重复
- 风险：低

---

## 8. 优化七：异常体系 — 统一业务异常

### 8.1 问题

当前 router 层直接抛 `HTTPException`，导致：
1. Service 层无法复用错误逻辑（Service 不应导入 `fastapi`）
2. 错误消息格式不一致（有的 router 带枚举列表，有的不带）
3. HTTP status code 风格混用（`404` vs `status.HTTP_404_NOT_FOUND`）

### 8.2 方案

新建 `app/exceptions.py`，定义业务异常层次：

```python
# app/exceptions.py


class AppError(Exception):
    """所有业务异常的基类。"""
    status_code: int = 500
    detail: str = "Internal server error"

    def __init__(self, detail: str | None = None, **context):
        self.detail = detail or self.__class__.detail
        self.context = context
        super().__init__(self.detail)


class NotFoundError(AppError):
    status_code = 404
    detail = "Resource not found"


class ConflictError(AppError):
    status_code = 409
    detail = "Resource conflict"


class ValidationError(AppError):
    status_code = 400
    detail = "Validation error"


class ForbiddenError(AppError):
    status_code = 403
    detail = "Forbidden"
```

在 `app/main.py` 注册全局异常处理器：

```python
# app/main.py
from app.exceptions import AppError

@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )
```

### 8.3 使用示例

```python
# Service 层（无 FastAPI 依赖）
from app.exceptions import NotFoundError, ConflictError

async def update_memory_record(db, record_id, user_id, expected_version, data):
    record = await get_record(db, model_cls, record_id, user_id)
    if not record:
        raise NotFoundError("Memory record not found")
    if record.version != expected_version:
        raise ConflictError("Version mismatch (CAS conflict)")
    ...


# Router 层不再需要 try/except 或手动 HTTPException
@router.patch("/{record_id}")
async def update_record(...):
    return await update_memory_record(db, record_id, user.id, body.expected_version, body.data)
    # NotFoundError 自动转为 404 JSON response
```

### 8.4 影响范围

- 新建文件：`app/exceptions.py`
- 修改文件：`app/main.py` + 逐步迁移各 router/service
- 可渐进式迁移（新旧异常并存）
- 风险：低

---

## 9. 优化八：配置外部化 — Prompt Template 与 Catalog

### 9.1 问题

两类配置数据硬编码在 Python 源码中：

**A. Prompt Template**（`table_fill.py` 第 42-90 行）

50+ 行的中文 prompt 字符串字面量：

```python
DEFAULT_TABLE_FILL_PROMPT_TEMPLATE = """你是一个记忆管理助手。你的任务是根据角色设定和对话记录...
## 角色信息
- 名称: {character_name}
- 人设: {character_persona}
...
"""
```

**B. Festival Catalog**（`calendar.py`）

节日目录硬编码为 Python dict：

```python
_FESTIVAL_CATALOG = {
    "new_year": {"title": "元旦", "month": 1, "day": 1},
    "valentines_day": {"title": "情人节", "month": 2, "day": 14},
    ...
}
```

### 9.2 方案

**A. Prompt Template → TOML 文件**

```
backend/
  app/
    prompts/
      table_fill_default.toml
```

```toml
# app/prompts/table_fill_default.toml
[meta]
name = "默认记忆填充方案"
version = 1

[template]
text = """
你是一个记忆管理助手。你的任务是根据角色设定和对话记录...
"""
```

加载：

```python
# app/services/table_fill.py
import tomllib
from pathlib import Path

_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"

def load_default_prompt() -> str:
    with open(_PROMPTS_DIR / "table_fill_default.toml", "rb") as f:
        data = tomllib.load(f)
    return data["template"]["text"]
```

**B. Festival Catalog → TOML 文件**

```toml
# app/data/festivals.toml

[new_year]
title = "元旦"
month = 1
day = 1

[valentines_day]
title = "情人节"
month = 2
day = 14
```

### 9.3 影响范围

- 新建目录/文件：`app/prompts/`、`app/data/`
- 修改文件：`table_fill.py`、`calendar.py`
- 删除代码量：~80 行内联字符串/dict
- 风险：低

---

## 10. 优化九：目录结构调整

### 10.1 当前结构

```
backend/app/
├── main.py
├── config.py
├── db.py
├── deps.py
├── auth.py
├── taskiq_broker.py
├── models/          (15 files)
├── schemas/         (17 files)
├── routers/         (16 files)
└── services/
    ├── llm/         (5 files)
    ├── rag/         (7 files)
    └── *.py         (17 files)
```

### 10.2 优化后结构

```
backend/app/
├── main.py                  # 入口（不变）
├── config.py                # 配置（不变）
├── db.py                    # 数据库 + Mixin（新增 Mixin）
├── deps.py                  # FastAPI 依赖（不变）
├── auth.py                  # JWT 工具（不变）
├── constants.py             # [新] StrEnum 常量集中管理
├── exceptions.py            # [新] 业务异常层次
├── shortcuts.py             # [新] get_or_404 等通用快捷函数
├── crud_factory.py          # [新] 标准 CRUD 路由工厂
├── taskiq_broker.py         # TaskIQ broker（不变）
│
├── models/                  # ORM 模型（不变，内部使用 Mixin）
├── schemas/
│   ├── base.py              # [新] OrmBase / TimestampedResponse
│   └── ...                  # 各 schema（内部继承 base）
├── routers/                 # 路由（简化后，使用 shortcuts + 工厂）
│
├── services/
│   ├── llm/                 # LLM 适配器（不变）
│   ├── rag/                 # RAG pipeline（不变）
│   ├── crypto.py            # 加解密 + make_key_hint（合并）
│   ├── provider_validation.py  # [新] API key 验证端点配置
│   └── ...                  # 其他 service（不变）
│
├── prompts/                 # [新] Prompt template TOML 文件
│   └── table_fill_default.toml
└── data/                    # [新] 静态数据配置
    └── festivals.toml
```

### 10.3 新增文件清单

| 文件 | 职责 | 行数估计 |
|------|------|---------|
| `app/constants.py` | StrEnum 常量 | ~80 行 |
| `app/exceptions.py` | 业务异常类 | ~40 行 |
| `app/shortcuts.py` | get_or_404 通用函数 | ~40 行 |
| `app/crud_factory.py` | CRUD 路由工厂 | ~80 行 |
| `app/schemas/base.py` | Schema 基类 | ~25 行 |
| `app/services/provider_validation.py` | API key 验证 | ~50 行 |
| `app/prompts/table_fill_default.toml` | 默认 prompt | ~50 行 |
| `app/data/festivals.toml` | 节日目录 | ~30 行 |

**新增总计：~395 行代码/配置**
**预计删除：~700+ 行重复代码**
**净效果：减少 ~300 行，同时提升一致性和可维护性**

---

## 11. 实施路线图

按依赖关系和风险分为 4 个阶段，每个阶段可独立提交和验证。

### Phase 1：基础设施（零风险，无行为变更）

| 步骤 | 内容 | 改动范围 |
|------|------|---------|
| 1.1 | 新建 `app/constants.py`，定义所有 StrEnum | 1 个新文件 |
| 1.2 | 新建 `app/exceptions.py`，定义异常层次 | 1 个新文件 |
| 1.3 | 新建 `app/schemas/base.py`，定义 Schema 基类 | 1 个新文件 |
| 1.4 | 在 `app/db.py` 中新增 Mixin（IDMixin 等） | 修改 1 个文件 |
| 1.5 | 新建 `app/shortcuts.py`，实现 get_or_404 | 1 个新文件 |
| 1.6 | 在 `app/main.py` 注册 AppError 异常处理器 | 修改 1 个文件 |

**验证**：运行现有测试，确保全部通过（新增代码未被引用，不影响现有行为）。

### Phase 2：Model + Schema 层迁移（低风险）

| 步骤 | 内容 | 改动范围 |
|------|------|---------|
| 2.1 | 所有 model 继承 Mixin，删除重复列定义 | 15 个 model 文件 |
| 2.2 | 所有 Response schema 继承 base，删除重复字段 | ~15 个 schema 文件 |
| 2.3 | Model 中的 `default=` 改用 StrEnum 常量 | ~10 个 model 文件 |

**验证**：
- 运行 `alembic check` 确认无 schema 变更（Mixin 不改变数据库）
- 运行全量测试
- 手动测试 2-3 个 CRUD 端点

### Phase 3：Router 层迁移（中风险）

| 步骤 | 内容 | 改动范围 |
|------|------|---------|
| 3.1 | 替换所有 `_get_user_*` 为 `get_or_404` | ~12 个 router 文件 |
| 3.2 | 替换所有 magic string 为 StrEnum | ~15 个 router/service 文件 |
| 3.3 | 合并 `_make_key_hint` / `_VALIDATION_ENDPOINTS` | 2 个 router + 2 个新 service |
| 3.4 | 移动 template binding 验证到 service 层 | 2 个 router + 1 个新 service |
| 3.5 | 统一 HTTP status code 风格为 `status.HTTP_*` | 全部 router |

**验证**：逐 router 替换并运行对应 API 测试。

### Phase 4：可选优化（按需实施）

| 步骤 | 内容 | 改动范围 |
|------|------|---------|
| 4.1 | 对适合的 router 使用 CRUD 工厂 | ~5 个 router |
| 4.2 | Prompt template 外部化到 TOML | table_fill.py |
| 4.3 | Festival catalog 外部化到 TOML | calendar.py |
| 4.4 | 渐进迁移 service 层 HTTPException → AppError | 全部 service |

---

## 12. 不做什么

以下是**明确不在本次优化范围内**的事项：

| 不做 | 原因 |
|------|------|
| 更换 FastAPI 框架 | 70% 代码框架无关，更换 ROI 不高 |
| 更换 SQLAlchemy ORM | 当前 async ORM 使用正确，19 个迁移无需重写 |
| 引入 ORM relationship 全覆盖 | 当前 FK-only 模式满足需求，relationship 增加 N+1 风险 |
| 重构 RAG pipeline | 7 模块拆分合理，职责清晰 |
| 重构 LLM adapter 体系 | 抽象基类设计良好，4 个实现完整 |
| 添加 ORM event hooks | 增加隐式行为，降低可读性 |
| 引入 Repository Pattern | 当前 service 直接操作 db 足够，多一层抽象无实际收益 |
| 统一分页方式 | cursor-based（moments）和 offset/limit（其他）各有适用场景 |
| 添加 API versioning 中间件 | 当前只有 v1，过早设计 |
| 重写测试 | 现有 6,400 行测试可用，优化后验证即可 |
