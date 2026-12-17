# 数据库设计计划书（database）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为辰光 Agent 平台 RBAC 权限管理（PRD V2）给出完整数据库设计：概念模型（类图）与物理模型（ER 模型），覆盖全部 15 张表的字段、主外键、唯一约束、索引、默认值以及权限种子数据同步语义。

**Architecture:** 延续 V1 的关系模型，不新增表、不修改表结构。RBAC 数据由 `users`、`roles`、`permissions` 及两张关联表 `user_roles`、`role_permissions` 构成多对多授权链；业务数据由供应商/模型、Prompt/版本、知识库/文档/分段、工具、Agent/版本组成。所有业务表继承统一 `BaseModel`（自增主键 + 创建/更新时间），默认数据库为 SQLite，SQLite 默认未开启外键约束；权限删除等关键关联清理由服务层显式完成，其余删除路径的关联一致性现状与建议见 6.3。

**Tech Stack:** SQLAlchemy 2.0 类型化 ORM、SQLite（`sqlite+aiosqlite:///./chenguang.db`）、Alembic（迁移基线，本版本无新迁移）、MySQL/Redis/MinIO 可选（`docker/docker-compose.yaml`）。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-2.1、FR-2.4、FR-3.2~FR-3.4、AC-D1~D6）；审查记录 `docs/prd/PROJECT_SPEC_V2_REVIEW.md`（R8）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`。

## 全局约束

- 不新增数据表、不修改现有表结构；V2 仅做数据初始化与关联清理逻辑。
- 权限码以 PRD FR-3.2 的 48 条为准，`permissions.code` 唯一；废弃并清理 5 条旧通配符码：`agent:*`、`model:*`、`prompt:*`、`knowledge:*`、`tool:*`。
- 主键统一 `BigInteger`（SQLite 使用 `with_variant(Integer, "sqlite")` 以支持自增）。
- 全局时间字段 `created_at`、`updated_at` 由数据库函数 `now()` 维护。
- 本版本不做数据级权限（行级/归属过滤）、字段级权限。
- 不依赖 SQLite 外键级联：权限删除、初始化旧权限清理已由服务层显式删除关联行；角色/用户/Prompt 等其余删除路径的关联一致性现状与建议见 6.3 与风险 D1，实现阶段需逐项验证。
- 本计划书仅包含设计文档与 Mermaid 图表，不包含实现代码。

## Review Focus

1. **SQLite 外键未启用**：删除权限码时若不显式删除 `role_permissions`，会残留孤儿关联行并导致角色权限判断继续读到已删权限 → `permission-plan.md`、`rbac-core-plan.md`、AC-D2/D6。
2. **重复执行 `init_data.py`**：必须无重复权限码、无重复关联；已存在权限仅更新名称/描述，不改 `code` 与关联 → `rbac-core-plan.md`、AC-D3/D4/D5。
3. **超管未绑定角色**：`users.is_superuser=true` 仍拥有全部权限，`/users/me` 的 `permissions` 取数据库全部权限码（含管理员自建码）→ `user-plan.md`、AC-B9。
4. **删除角色/用户时的关联残留**：现有 `delete_role` / `delete_user` 仅按主键删除，SQLite 外键未启用时 `user_roles`、`role_permissions` 可能残留 → 见本文件第八章风险项与 `role-plan.md`、`user-plan.md` 建议任务（不影响本版本 PRD 验收项，但应在实现阶段一并处理）。
5. **权限实时生效**：权限计算直接读取数据库关联（`selectin` 预加载），不缓存 → AC-B6。

---

## 一、数据库环境与约定

| 项目 | 约定 |
|------|------|
| 默认数据库 | SQLite，文件 `chenguang.db`（项目根目录，`.gitignore` 忽略） |
| 连接串 | `sqlite+aiosqlite:///./chenguang.db`（`src/core/config.py`） |
| 可选数据库 | MySQL（`docker/docker-compose.yaml`），ORM 字段使用通用类型 |
| 迁移工具 | Alembic；`bootstrap_db.py` 负责建库/升级/异常重建；本版本无表结构变更，无需新增迁移 |
| ORM 基类 | `src/core/base_model.py`：`Base`、`TimestampMixin`、`BaseModel` |
| 时区 | `created_at` / `updated_at` 由数据库 `now()` 生成；Docker 环境时区需与业务约定一致（PRD 风险 R2 不在本版本修改） |
| 字符集 | UTF-8（SQLite 默认） |
| 命名规范 | 表名复数小写（`users`、`role_permissions`）；关联表 `A_B`；字段 snake_case |

### 1.1 公共字段

所有业务表（除两张关联表）均继承 `BaseModel`，包含：

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | `BIGINT`（SQLite 为 `INTEGER`） | PK，自增 | 主键 |
| `created_at` | `DATETIME` | NOT NULL，`server_default=now()` | 创建时间 |
| `updated_at` | `DATETIME` | NOT NULL，`server_default=now()`，`onupdate=now()` | 更新时间 |

## 二、概念模型（类图）

### 2.1 领域概念模型

```mermaid
classDiagram
    direction LR
    class User {
        +id
        +username
        +email
        +hashed_password
        +is_active
        +is_superuser
        +last_login
        +roles
        +拥有角色()
        +有效权限并集()
    }
    class Role {
        +id
        +code
        +name
        +description
        +permissions
    }
    class Permission {
        +id
        +code
        +name
        +description
    }
    class ModelProvider {
        +id
        +name
        +type
        +status
        +endpoint
        +api_key
        +description
    }
    class LLMModel {
        +id
        +name
        +model_id
        +provider_id
        +capabilities
        +context_length
        +status
        +input_price
        +output_price
        +currency
        +is_default
        +description
    }
    class Prompt {
        +id
        +name
        +description
        +category
        +tags
        +content
        +variables
        +version
        +status
        +created_by
    }
    class PromptVersion {
        +id
        +prompt_id
        +version
        +content
        +changelog
        +is_current
        +published_by
        +published_at
    }
    class KnowledgeBase {
        +id
        +name
        +description
        +status
        +document_count
        +segment_count
        +embedding_model
        +chunk_method
        +chunk_size
        +chunk_overlap
        +retrieval_strategy
        +top_k
        +similarity_threshold
        +created_by
    }
    class Document {
        +id
        +knowledge_base_id
        +file_name
        +file_type
        +file_size
        +minio_path
        +status
        +segment_count
        +word_count
        +error_message
        +uploaded_by
        +processed_at
    }
    class Segment {
        +id
        +knowledge_base_id
        +document_id
        +position
        +content
        +word_count
        +token_count
        +hit_count
    }
    class Tool {
        +id
        +name
        +description
        +type
        +status
        +config
        +function_definition
        +call_count_7d
        +success_rate
        +avg_latency
        +created_by
    }
    class Agent {
        +id
        +name
        +description
        +type
        +status
        +model_id
        +config
        +success_rate
        +call_count_7d
        +version
        +created_by
    }
    class AgentVersion {
        +id
        +agent_id
        +version
        +config
        +changelog
        +is_current
        +published_by
        +published_at
    }

    User "1" --> "0..*" Role : 通过 user_roles 多对多
    Role "1" --> "0..*" Permission : 通过 role_permissions 多对多
    ModelProvider "1" --> "0..*" LLMModel : 提供
    LLMModel "0..1" --> "0..*" Agent : 被引用（可为空）
    Prompt "1" --> "0..*" PromptVersion : 拥有版本
    KnowledgeBase "1" --> "0..*" Document : 包含文档
    Document "1" --> "0..*" Segment : 切分为分段
    KnowledgeBase "1" --> "0..*" Segment : 冗余归属
    Agent "1" --> "0..*" AgentVersion : 拥有版本
```

### 2.2 概念规则说明

| 规则 | 说明 |
|------|------|
| 用户—角色 | 多对多；一个用户可绑定多个角色，权限取并集；`is_superuser=true` 不受角色限制 |
| 角色—权限 | 多对多；角色权限可随时调整，下一次请求立即生效 |
| 权限码 | 业务操作标识（`资源:操作`），唯一；一个权限码可由多个角色持有 |
| 供应商—模型 | 一对多；模型必须归属一个供应商；外键声明 `ON DELETE CASCADE`，但 SQLite 默认未开启外键约束，删除供应商不会自动删除模型（见风险 D1） |
| 模型—Agent | 一对多可选；Agent 可暂不绑定模型；外键声明 `ON DELETE SET NULL`，SQLite 下不会自动置空（见风险 D1） |
| Prompt—版本 | 一对多；发布时写入版本快照，回滚切换 `is_current` 与当前版本号 |
| 知识库—文档—分段 | 一对多；分段同时冗余 `knowledge_base_id` 便于按库分页查询 |
| Agent—版本 | 一对多；发布写入配置快照，回滚切换当前版本与 `is_current` |

### 2.3 权限码与数据模型关系（不是外键）

- 权限码（如 `agent:create`）是接口声明与 `permissions.code` 的字符串约定，不存储在各业务表中。
- 业务表的 `created_by` / `uploaded_by` / `published_by` 为字符串（当前用户标识），非外键，不参与 V2 授权判定（V2 不做数据级权限）。

## 三、物理模型（ER 模型）

### 3.1 全局 ER 图

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : "拥有"
    ROLES ||--o{ USER_ROLES : "被授予"
    ROLES ||--o{ ROLE_PERMISSIONS : "拥有"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "被授予"
    MODEL_PROVIDERS ||--o{ MODELS : "provider_id"
    MODELS |o--o{ AGENTS : "model_id"
    PROMPTS ||--o{ PROMPT_VERSIONS : "prompt_id"
    KNOWLEDGE_BASES ||--o{ DOCUMENTS : "knowledge_base_id"
    DOCUMENTS ||--o{ SEGMENTS : "document_id"
    KNOWLEDGE_BASES ||--o{ SEGMENTS : "knowledge_base_id"
    AGENTS ||--o{ AGENT_VERSIONS : "agent_id"

    USERS {
        bigint id PK
        varchar username UK "50, index"
        varchar email UK "100, index"
        varchar hashed_password "255"
        boolean is_active "default true"
        boolean is_superuser "default false"
        datetime last_login "nullable"
        datetime created_at
        datetime updated_at
    }
    ROLES {
        bigint id PK
        varchar code UK "100"
        varchar name "100"
        varchar description "200, nullable"
        datetime created_at
        datetime updated_at
    }
    PERMISSIONS {
        bigint id PK
        varchar code UK "100"
        varchar name "100"
        varchar description "200, nullable"
        datetime created_at
        datetime updated_at
    }
    USER_ROLES {
        bigint user_id PK,FK "users.id"
        bigint role_id PK,FK "roles.id"
    }
    ROLE_PERMISSIONS {
        bigint role_id PK,FK "roles.id"
        bigint permission_id PK,FK "permissions.id"
    }
    MODEL_PROVIDERS {
        bigint id PK
        varchar name "100"
        varchar type "50"
        varchar status "50"
        varchar endpoint "500"
        text api_key "nullable"
        varchar description "500, nullable"
        datetime created_at
        datetime updated_at
    }
    MODELS {
        bigint id PK
        varchar name "100"
        varchar model_id UK "100"
        bigint provider_id FK "model_providers.id"
        varchar capabilities "500, nullable"
        integer context_length "default 4096"
        varchar status "50"
        decimal input_price "10,6"
        decimal output_price "10,6"
        varchar currency "10"
        boolean is_default "default false"
        text description "nullable"
        datetime created_at
        datetime updated_at
    }
    PROMPTS {
        bigint id PK
        varchar name "200"
        varchar description "500, nullable"
        varchar category "50"
        json tags "nullable"
        text content
        json variables "nullable"
        varchar version "50"
        varchar status "50"
        varchar created_by "100, nullable"
        datetime created_at
        datetime updated_at
    }
    PROMPT_VERSIONS {
        bigint id PK
        bigint prompt_id FK "prompts.id"
        varchar version "50"
        text content
        varchar changelog "500, nullable"
        boolean is_current "default false"
        varchar published_by "100, nullable"
        datetime published_at "nullable"
        datetime created_at
        datetime updated_at
    }
    KNOWLEDGE_BASES {
        bigint id PK
        varchar name "200"
        varchar description "500, nullable"
        varchar status "50"
        integer document_count "default 0"
        integer segment_count "default 0"
        varchar embedding_model "100"
        varchar chunk_method "20"
        integer chunk_size "default 500"
        integer chunk_overlap "default 50"
        varchar retrieval_strategy "20"
        integer top_k "default 5"
        float similarity_threshold "default 0.7"
        varchar created_by "100, nullable"
        datetime created_at
        datetime updated_at
    }
    DOCUMENTS {
        bigint id PK
        bigint knowledge_base_id FK "knowledge_bases.id"
        varchar file_name "500"
        varchar file_type "50"
        varchar file_size "50, nullable"
        varchar minio_path "1000, nullable"
        varchar status "50"
        integer segment_count "default 0"
        integer word_count "default 0"
        text error_message "nullable"
        varchar uploaded_by "100, nullable"
        datetime processed_at "nullable"
        datetime created_at
        datetime updated_at
    }
    SEGMENTS {
        bigint id PK
        bigint knowledge_base_id FK "knowledge_bases.id"
        bigint document_id FK "documents.id"
        integer position
        text content
        integer word_count "default 0"
        integer token_count "default 0"
        integer hit_count "default 0"
        datetime created_at
        datetime updated_at
    }
    TOOLS {
        bigint id PK
        varchar name UK "200"
        text description "nullable"
        varchar type "50"
        varchar status "50"
        json config "nullable"
        json function_definition "nullable"
        integer call_count_7d "default 0"
        decimal success_rate "5,2"
        integer avg_latency "default 0"
        varchar created_by "100, nullable"
        datetime created_at
        datetime updated_at
    }
    AGENTS {
        bigint id PK
        varchar name "200"
        text description "nullable"
        varchar type "50"
        varchar status "50"
        bigint model_id FK "models.id, nullable"
        json config "nullable"
        decimal success_rate "5,2"
        integer call_count_7d "default 0"
        varchar version "50"
        varchar created_by "100, nullable"
        datetime created_at
        datetime updated_at
    }
    AGENT_VERSIONS {
        bigint id PK
        bigint agent_id FK "agents.id"
        varchar version "50"
        json config "nullable"
        varchar changelog "500, nullable"
        boolean is_current "default false"
        varchar published_by "100, nullable"
        datetime published_at "nullable"
        datetime created_at
        datetime updated_at
    }
```

### 3.2 表清单与模块归属

| # | 表名 | ORM 类 | 模块 | 说明 |
|---|------|--------|------|------|
| 1 | `users` | `User` | user | 用户账号、启用状态、超管标识 |
| 2 | `roles` | `Role` | role | 角色 |
| 3 | `permissions` | `Permission` | permission | 权限码 |
| 4 | `user_roles` | Table `user_roles` | role | 用户—角色关联（复合主键） |
| 5 | `role_permissions` | Table `role_permissions` | role | 角色—权限关联（复合主键） |
| 6 | `model_providers` | `ModelProvider` | provider | 模型供应商 |
| 7 | `models` | `LLMModel` | model | 大语言模型 |
| 8 | `prompts` | `Prompt` | prompt | Prompt 模板 |
| 9 | `prompt_versions` | `PromptVersion` | prompt | Prompt 版本快照 |
| 10 | `knowledge_bases` | `KnowledgeBase` | knowledge | 知识库 |
| 11 | `documents` | `Document` | knowledge | 知识库文档 |
| 12 | `segments` | `Segment` | knowledge | 文档分段 |
| 13 | `tools` | `Tool` | tool | 工具注册 |
| 14 | `agents` | `Agent` | agent | Agent |
| 15 | `agent_versions` | `AgentVersion` | agent | Agent 版本快照 |

## 四、数据字典

> 以下字段均来自现有 ORM 模型（`src/modules/*/model.py`），V2 不做结构变更。所有业务表另有公共字段 `id`、`created_at`、`updated_at`，下表不再重复。

### 4.1 `users` 用户表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `username` | VARCHAR(50) | 否 | - | UNIQUE，INDEX | 用户名 |
| `email` | VARCHAR(100) | 否 | - | UNIQUE，INDEX | 邮箱 |
| `hashed_password` | VARCHAR(255) | 否 | - | - | bcrypt 密码哈希 |
| `is_active` | BOOLEAN | 否 | `true` | - | 是否启用；禁用后已签发 token 也返回 401 |
| `is_superuser` | BOOLEAN | 否 | `false` | - | 超级管理员，接口授权直接放行 |
| `last_login` | DATETIME | 是 | - | - | 最后登录时间（登录成功更新） |

### 4.2 `roles` 角色表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `code` | VARCHAR(100) | 否 | - | UNIQUE | 角色编码（`admin`、`operator` 或自定义） |
| `name` | VARCHAR(100) | 否 | - | - | 角色名称 |
| `description` | VARCHAR(200) | 是 | - | - | 角色描述 |

### 4.3 `permissions` 权限表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `code` | VARCHAR(100) | 否 | - | UNIQUE | 权限编码 `资源:操作`，48 条标准码见 PRD FR-3.2 |
| `name` | VARCHAR(100) | 否 | - | - | 权限名称 |
| `description` | VARCHAR(200) | 是 | - | - | 权限描述 |

### 4.4 `user_roles` 用户角色关联表

| 字段 | 类型 | 空 | 约束 | 说明 |
|------|------|----|------|------|
| `user_id` | BIGINT | 否 | PK，FK → `users.id`（`ON DELETE CASCADE`，SQLite 不生效） | 用户 ID |
| `role_id` | BIGINT | 否 | PK，FK → `roles.id`（`ON DELETE CASCADE`，SQLite 不生效） | 角色 ID |

### 4.5 `role_permissions` 角色权限关联表

| 字段 | 类型 | 空 | 约束 | 说明 |
|------|------|----|------|------|
| `role_id` | BIGINT | 否 | PK，FK → `roles.id`（`ON DELETE CASCADE`，SQLite 不生效） | 角色 ID |
| `permission_id` | BIGINT | 否 | PK，FK → `permissions.id`（`ON DELETE CASCADE`，SQLite 不生效） | 权限 ID |

### 4.6 `model_providers` 模型供应商表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `name` | VARCHAR(100) | 否 | - | - | 供应商名称 |
| `type` | VARCHAR(50) | 否 | - | - | `openai`/`anthropic`/`aliyun`/`azure`/`local`/`custom` |
| `status` | VARCHAR(50) | 否 | `disconnected` | - | `connected`/`disconnected`/`error` |
| `endpoint` | VARCHAR(500) | 否 | - | - | API 端点地址 |
| `api_key` | TEXT | 是 | - | - | API 密钥（当前明文存储，见风险表） |
| `description` | VARCHAR(500) | 是 | - | - | 供应商描述 |

### 4.7 `models` 模型表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `name` | VARCHAR(100) | 否 | - | - | 模型显示名称 |
| `model_id` | VARCHAR(100) | 否 | - | UNIQUE | 模型标识符（如 `gpt-4`） |
| `provider_id` | BIGINT | 否 | - | FK → `model_providers.id`（`ON DELETE CASCADE`） | 所属供应商 |
| `capabilities` | VARCHAR(500) | 是 | - | - | 能力标签，逗号分隔（`function_call,vision,streaming`） |
| `context_length` | INTEGER | 否 | `4096` | - | 上下文窗口大小 |
| `status` | VARCHAR(50) | 否 | `available` | - | `available`/`unavailable`/`rate_limited` |
| `input_price` | NUMERIC(10,6) | 否 | `0` | - | 输入价格（每 1K tokens） |
| `output_price` | NUMERIC(10,6) | 否 | `0` | - | 输出价格（每 1K tokens） |
| `currency` | VARCHAR(10) | 否 | `USD` | - | 货币单位 |
| `is_default` | BOOLEAN | 否 | `false` | - | 是否默认模型 |
| `description` | TEXT | 是 | - | - | 模型描述 |

> ORM 关系：`LLMModel.provider` 以 `lazy="selectin"` 自动加载供应商信息。

### 4.8 `prompts` Prompt 表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `name` | VARCHAR(200) | 否 | - | - | Prompt 名称 |
| `description` | VARCHAR(500) | 是 | - | - | 描述 |
| `category` | VARCHAR(50) | 否 | `general` | - | 分类 |
| `tags` | JSON | 是 | - | - | 标签数组（JSON） |
| `content` | TEXT | 否 | - | - | Prompt 正文 |
| `variables` | JSON | 是 | - | - | 变量定义数组（JSON） |
| `version` | VARCHAR(50) | 否 | `v0.1` | - | 当前版本号 |
| `status` | VARCHAR(50) | 否 | `draft` | - | `draft`/`published` |
| `created_by` | VARCHAR(100) | 是 | - | - | 创建者 |

### 4.9 `prompt_versions` Prompt 版本表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `prompt_id` | BIGINT | 否 | - | FK → `prompts.id`（`ON DELETE CASCADE`） | 所属 Prompt |
| `version` | VARCHAR(50) | 否 | - | - | 版本号 |
| `content` | TEXT | 否 | - | - | 该版本内容快照 |
| `changelog` | VARCHAR(500) | 是 | - | - | 变更说明 |
| `is_current` | BOOLEAN | 否 | `false` | - | 是否当前版本 |
| `published_by` | VARCHAR(100) | 是 | - | - | 发布者 |
| `published_at` | DATETIME | 是 | - | - | 发布时间 |

### 4.10 `knowledge_bases` 知识库表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `name` | VARCHAR(200) | 否 | - | - | 知识库名称 |
| `description` | VARCHAR(500) | 是 | - | - | 描述 |
| `status` | VARCHAR(50) | 否 | `empty` | - | `ready`/`indexing`/`error`/`empty` |
| `document_count` | INTEGER | 否 | `0` | - | 文档数量 |
| `segment_count` | INTEGER | 否 | `0` | - | 分段数量 |
| `embedding_model` | VARCHAR(100) | 否 | `text-embedding-ada-002` | - | 向量化模型 |
| `chunk_method` | VARCHAR(20) | 否 | `fixed` | - | `fixed`/`sentence`/`paragraph` |
| `chunk_size` | INTEGER | 否 | `500` | - | 分段大小（tokens） |
| `chunk_overlap` | INTEGER | 否 | `50` | - | 重叠大小（tokens） |
| `retrieval_strategy` | VARCHAR(20) | 否 | `hybrid` | - | `vector`/`fulltext`/`hybrid` |
| `top_k` | INTEGER | 否 | `5` | - | 返回结果数 |
| `similarity_threshold` | FLOAT | 否 | `0.7` | - | 相似度阈值 |
| `created_by` | VARCHAR(100) | 是 | - | - | 创建者 |

### 4.11 `documents` 文档表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `knowledge_base_id` | BIGINT | 否 | - | FK → `knowledge_bases.id`（`ON DELETE CASCADE`） | 所属知识库 |
| `file_name` | VARCHAR(500) | 否 | - | - | 文件名 |
| `file_type` | VARCHAR(50) | 否 | - | - | `pdf`/`docx`/`md`/`txt`/`html`/`csv` |
| `file_size` | VARCHAR(50) | 是 | - | - | 文件大小 |
| `minio_path` | VARCHAR(1000) | 是 | - | - | MinIO 存储路径 |
| `status` | VARCHAR(50) | 否 | `pending` | - | `pending`/`processing`/`completed`/`failed` |
| `segment_count` | INTEGER | 否 | `0` | - | 分段数量 |
| `word_count` | INTEGER | 否 | `0` | - | 字数 |
| `error_message` | TEXT | 是 | - | - | 处理失败信息 |
| `uploaded_by` | VARCHAR(100) | 是 | - | - | 上传者 |
| `processed_at` | DATETIME | 是 | - | - | 处理完成时间 |

### 4.12 `segments` 分段表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `knowledge_base_id` | BIGINT | 否 | - | FK → `knowledge_bases.id`（`ON DELETE CASCADE`） | 所属知识库（冗余，便于按库查询） |
| `document_id` | BIGINT | 否 | - | FK → `documents.id`（`ON DELETE CASCADE`） | 所属文档 |
| `position` | INTEGER | 否 | - | - | 文档内位置序号 |
| `content` | TEXT | 否 | - | - | 分段内容 |
| `word_count` | INTEGER | 否 | `0` | - | 字数 |
| `token_count` | INTEGER | 否 | `0` | - | Token 数 |
| `hit_count` | INTEGER | 否 | `0` | - | 检索命中次数 |

### 4.13 `tools` 工具表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `name` | VARCHAR(200) | 否 | - | UNIQUE | 工具名称 |
| `description` | TEXT | 是 | - | - | 工具描述 |
| `type` | VARCHAR(50) | 否 | - | - | `builtin`/`http_api`/`custom_function` |
| `status` | VARCHAR(50) | 否 | `disabled` | - | `enabled`/`disabled`/`error` |
| `config` | JSON | 是 | - | - | 工具配置 |
| `function_definition` | JSON | 是 | - | - | Function Calling 定义（OpenAI 格式） |
| `call_count_7d` | INTEGER | 否 | `0` | - | 近 7 天调用次数 |
| `success_rate` | NUMERIC(5,2) | 否 | `0` | - | 成功率（%） |
| `avg_latency` | INTEGER | 否 | `0` | - | 平均延迟（ms） |
| `created_by` | VARCHAR(100) | 是 | - | - | 创建者 |

### 4.14 `agents` Agent 表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `name` | VARCHAR(200) | 否 | - | - | Agent 名称 |
| `description` | TEXT | 是 | - | - | 描述 |
| `type` | VARCHAR(50) | 否 | - | - | `conversation`/`tool`/`analysis`/`creative`/`workflow` |
| `status` | VARCHAR(50) | 否 | `draft` | - | `active`/`inactive`/`error`/`draft` |
| `model_id` | BIGINT | 是 | - | FK → `models.id`（`ON DELETE SET NULL`） | 关联模型 |
| `config` | JSON | 是 | - | - | Agent 完整配置 |
| `success_rate` | NUMERIC(5,2) | 否 | `0` | - | 成功率（%） |
| `call_count_7d` | INTEGER | 否 | `0` | - | 近 7 天调用次数 |
| `version` | VARCHAR(50) | 否 | `v0.1` | - | 当前版本号（语义化字符串） |
| `created_by` | VARCHAR(100) | 是 | - | - | 创建者 |

### 4.15 `agent_versions` Agent 版本表

| 字段 | 类型 | 空 | 默认 | 约束/索引 | 说明 |
|------|------|----|------|-----------|------|
| `agent_id` | BIGINT | 否 | - | FK → `agents.id`（`ON DELETE CASCADE`） | 所属 Agent |
| `version` | VARCHAR(50) | 否 | - | - | 版本号 |
| `config` | JSON | 是 | - | - | 配置快照 |
| `changelog` | VARCHAR(500) | 是 | - | - | 变更说明 |
| `is_current` | BOOLEAN | 否 | `false` | - | 是否当前版本 |
| `published_by` | VARCHAR(100) | 是 | - | - | 发布者 |
| `published_at` | DATETIME | 是 | - | - | 发布时间 |

## 五、关系、外键与索引汇总

### 5.1 外键关系

| 从表.字段 | 主表.字段 | ORM `ondelete` | 说明 |
|-----------|-----------|----------------|------|
| `user_roles.user_id` | `users.id` | `CASCADE` | 用户删除时关联清理（仅 ORM 声明，SQLite 下不生效，见 6.3） |
| `user_roles.role_id` | `roles.id` | `CASCADE` | 角色删除时关联清理（仅 ORM 声明，SQLite 下不生效，见 6.3） |
| `role_permissions.role_id` | `roles.id` | `CASCADE` | 角色删除时关联清理（仅 ORM 声明，SQLite 下不生效，见 6.3） |
| `role_permissions.permission_id` | `permissions.id` | `CASCADE` | 权限删除时关联清理（仅 ORM 声明，SQLite 下不生效，必须服务层显式清理，见 6.3） |
| `models.provider_id` | `model_providers.id` | `CASCADE` | 供应商删除时模型级联（仅 ORM 声明，SQLite 下不生效，见 6.3） |
| `prompt_versions.prompt_id` | `prompts.id` | `CASCADE` | Prompt 删除时版本级联（仅 ORM 声明，SQLite 下不生效且无 ORM 级联，见 6.3） |
| `documents.knowledge_base_id` | `knowledge_bases.id` | `CASCADE` | 知识库删除时文档级联（ORM 会话级联 `cascade="all, delete-orphan"` 生效） |
| `segments.knowledge_base_id` | `knowledge_bases.id` | `CASCADE` | 知识库删除时分段级联（ORM 会话级联生效） |
| `segments.document_id` | `documents.id` | `CASCADE` | 文档删除时分段级联（ORM 会话级联生效） |
| `agents.model_id` | `models.id` | `SET NULL` | 模型删除时 Agent 置空（仅 ORM 声明，SQLite 下不生效，见 6.3） |
| `agent_versions.agent_id` | `agents.id` | `CASCADE` | Agent 删除时版本级联 |

### 5.2 唯一约束与索引

| 表 | 约束/索引 | 说明 |
|----|-----------|------|
| `users` | `username` UNIQUE + INDEX | 用户名唯一，登录查询 |
| `users` | `email` UNIQUE + INDEX | 邮箱唯一 |
| `roles` | `code` UNIQUE | 角色编码唯一 |
| `permissions` | `code` UNIQUE | 权限码唯一，种子同步与 `/users/me` 去重依赖 |
| `models` | `model_id` UNIQUE | 模型标识唯一 |
| `tools` | `name` UNIQUE | 工具名称唯一 |
| `user_roles` | 复合主键 (`user_id`, `role_id`) | 防重复绑定 |
| `role_permissions` | 复合主键 (`role_id`, `permission_id`) | 防重复授权 |

> 其余外键列当前未建显式索引；数据规模小，本版本不新增索引（不改表结构）。

## 六、数据初始化与升级（V2）

### 6.1 种子数据语义（`init_data.py`）

| 对象 | 同步策略 |
|------|----------|
| 权限码 48 条 | 不存在则新增；已存在则按 PRD FR-3.2 更新 `name`、`description`（当前 `PERMISSION_DEFS` 的 description 均为空字符串，落库为 `NULL`）；不改 `code` 与既有角色关联 |
| 旧通配符权限 5 条 | 按 `code` 精确匹配 `agent:*`、`model:*`、`prompt:*`、`knowledge:*`、`tool:*`；先显式删除 `role_permissions` 关联行，再删除 `permissions` 记录；不影响管理员自建权限码 |
| 内置角色 `admin` | 补齐全部 48 条权限码（只增不减，不回收手工追加权限） |
| 内置角色 `operator` | 补齐 9 条只读权限（`user:list`、`role:list`、`permission:list`、`provider:list`、`model:list`、`prompt:list`、`agent:list`、`knowledge:list`、`tool:list`）；只增不减 |
| 用户 `admin` | 不存在则创建（`is_superuser=true`，绑定 `admin` 角色）；已存在不重置 |
| 用户 `operator` | 不存在则创建（密码 `123456`，邮箱 `operator@example.com`，`is_superuser=false`，绑定 `operator` 角色）；已存在则跳过，不重置密码与角色 |
| 业务演示数据 | 供应商/模型/Prompt/知识库/工具/Agent 仅在对应表为空时初始化；V2 不在已有业务数据上做改动 |

### 6.2 升级方式

- 全新库：`python init_data.py` 建表并写入全部种子数据。
- V1 已有库：手动执行 `python init_data.py`，按 6.1 幂等补齐与清理；`bootstrap_db.py` 在已有库路径仅执行 `alembic upgrade head`，不自动调用 `init_data.py`（可作为便利项追加，不作为验收前提）。
- 连续执行两次结果一致：无重复权限码、无重复关联行。
- 本版本无表结构变更，无需新增 Alembic 迁移。

### 6.3 删除路径的数据一致性

| 删除对象 | 需要清理的关联 | 当前实现 | 设计要求 |
|----------|----------------|----------|----------|
| 权限 `DELETE /permissions/{id}` | `role_permissions` | `PermissionService.delete_permission` 先调用 `PermissionRepository.delete_role_links` 再删除权限 | 已完成（提交 `bf2d34f`），AC-D6 验证 |
| 旧通配符权限（初始化） | `role_permissions` | `init_data.sync_permissions` 显式删除后删除权限 | 已完成，AC-D2 验证 |
| 角色 `DELETE /roles/{id}` | `role_permissions`、`user_roles` | 当前仅 `delete_by_id` 批量删除，不触发 ORM 级联；SQLite 未开启外键约束，关联行不会自动清理 | **建议**在 `RoleService.delete_role` 中显式删除两张关联表（见 `role-plan.md` 风险 R2） |
| 用户 `DELETE /users/{id}` | `user_roles` | 当前仅 `delete_by_id` 批量删除，不触发 ORM 级联 | **建议**在 `UserService.delete_user` 中显式删除 `user_roles`（见 `user-plan.md` 风险 R2） |
| Prompt `DELETE /prompts/{id}` | `prompt_versions` | `Prompt.versions` 未配置 `cascade`，`delete_prompt` 调用 `delete_by_id` 批量删除；SQLite 未开启外键约束，`prompt_versions` 行会确定残留 | **建议**在 `PromptService.delete_prompt` 中显式删除版本行或为关系配置级联（见 `prompt-plan.md` 风险 R5） |
| 供应商 `DELETE /providers/{id}` / 模型 `DELETE /models/{id}` | `models.provider_id`、`agents.model_id` | `ModelProvider` 无子对象关系，`delete_provider`/`delete_model` 均调用 `delete_by_id` 批量删除；SQLite 未开启外键约束，不会触发 `CASCADE`/`SET NULL` | 实现验证时检查残留；如需严格一致，服务层显式清理或置空（见 `provider-plan.md` R2、`model-plan.md` R3） |
| 知识库 `DELETE /knowledge-bases/{id}`、文档/分段删除 | `documents`、`segments` | `KnowledgeBase.documents`、`Document.segments` 配置 `cascade="all, delete-orphan"`，`delete_kb` 与 `delete_document` 均通过 ORM 对象 `delete()` 删除（`retry_document` 另行调用 `delete_by_document` 清理旧分段） | 会话级联在当前实现下生效；实现验证时直查子表确认无残留 |
| Agent `DELETE /agents/{id}` | `agent_versions` | `Agent.versions` 配置 `cascade="all, delete-orphan"`，`delete_agent` 通过 ORM 对象 `delete()` 删除 | 会话级联在当前实现下生效；实现验证时直查 `agent_versions` 确认无残留 |
| 工具 `DELETE /tools/{id}` | 无子表 | `delete_by_id` 批量删除 | 无关联清理问题 |

## 七、数据模型与权限码的对应关系

权限码不落库到业务表，按资源与表/接口对应：

| 资源 | 主要数据表 | 权限码前缀 | 说明 |
|------|------------|------------|------|
| user | `users`、`user_roles` | `user:` | 用户管理 |
| role | `roles`、`role_permissions`、`user_roles` | `role:` | 角色管理与分配权限 |
| permission | `permissions`、`role_permissions` | `permission:` | 权限码管理 |
| provider | `model_providers` | `provider:` | 模型供应商 |
| model | `models`、`model_providers` | `model:` | 模型管理 |
| prompt | `prompts`、`prompt_versions` | `prompt:` | Prompt 管理 |
| agent | `agents`、`agent_versions`、`models` | `agent:` | Agent 管理 |
| knowledge | `knowledge_bases`、`documents`、`segments` | `knowledge:` | 知识库管理 |
| tool | `tools` | `tool:` | 工具管理 |

## 八、验证与风险

### 8.1 验证清单

| 对应验收 | 验证内容 |
|----------|----------|
| AC-D1 | 全新库执行初始化后：`permissions` 48 条；`admin` 角色 48 条关联；`operator` 角色 9 条关联；`admin` 用户 `is_superuser=true`；`operator` 用户存在且 `is_superuser=false`、绑定 `operator` 角色 |
| AC-D2 | V1 存量库执行初始化：5 条通配符权限及其 `role_permissions` 关联行消失；48 条权限补齐且名称/描述一致；现有用户、角色、业务数据数量与内容不变 |
| AC-D3 | 连续执行两次初始化结果一致，无重复权限码/关联 |
| AC-D4 | 管理员给 `operator` 角色追加 `tool:create` 后重新初始化：追加权限保留，缺失默认只读权限补齐 |
| AC-D5 | 管理员自建 `report:export` 权限码并分配角色：重新初始化不删除 |
| AC-D6 | 删除被角色绑定的自定义权限码：权限及 `role_permissions` 关联行一并删除，无残留 |
| AC-B9 | 超管 `/users/me` 的 `permissions` 为数据库全部权限码（含自建码） |
| AC-B10 | 普通用户 `/users/me` 的 `permissions` 为其角色权限并集（去重） |

### 8.2 风险

| 编号 | 内容 | 应对 |
|------|------|------|
| D1 | SQLite 未开启 `PRAGMA foreign_keys`，多张关联表的 `ondelete` 不生效 | 权限删除已显式清理；角色/用户删除建议同步显式清理；Prompt 删除后需显式清理 `prompt_versions`（当前确定残留）；验收以 SQL 直查关联行数为 0 为准 |
| D2 | `provider.api_key` 以明文存储（ORM 注释称加密存储，实际未加密） | V1 遗留，本版本不改表与加密方案；后续版本引入密钥加密/脱敏 |
| D3 | `segments` 同时存 `knowledge_base_id` 与 `document_id`，存在冗余一致性风险 | 写入分段时由同一知识库下文档生成；本版本不调整结构 |
| D4 | `created_by`/`uploaded_by`/`published_by` 为字符串，非用户外键 | 仅作展示与审计线索，不参与授权；V2 不做数据级权限 |
| D5 | SQLite `BIGINT` 自增需使用 `with_variant(Integer, "sqlite")` | `BaseModel` 已处理，新增表不得直接使用 `BigInteger` 主键 |
