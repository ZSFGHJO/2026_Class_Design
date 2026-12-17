# 知识库管理模块设计计划书（knowledge）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 完成知识库管理模块在 V2 RBAC 下的设计：15 个接口声明 `knowledge:*` 权限码（上传文档接口由仅登录升级为 `knowledge:upload`）、知识库相关 6 条路由声明权限、列表/详情/文档/分段/检索测试页面的创建、上传、重试、删除、配置保存、分段编辑与检索测试入口按权限显隐。

**Architecture:** 后端 `src/modules/knowledge` 保持 `api → service → repository → model` 分层；`api.py` 为 15 条路由注入 `require_permission("knowledge:*")`；知识库、文档、分段三级一对多。前端 `/knowledge` 系列路由由 `RequirePermission` 按 `knowledge:*` 包裹，页面操作按钮通过 `useAuth().hasPermission` 控制；上传与文档处理失败需展示后端 `message`。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、Pydantic v2、`BackgroundTasks`（文档处理）、MinIO（可选）；前端 React 19 + TypeScript + shadcn/ui（页签、对话框、上传控件）。

**Spec:** `docs/prd/PROJECT_SPEC_V2.md`（FR-2.2、FR-3.2、FR-4.2~FR-4.4、§6.1、AC-B4、AC-C1、AC-C4、AC-C6、AC-C10）；实现计划 `docs/superpowers/plans/2026-12-17-rbac-permission-management.md`（Task 4、5、8）。

## 全局约束

- 知识库接口权限码：`knowledge:list`、`knowledge:create`、`knowledge:update`、`knowledge:delete`、`knowledge:upload`、`knowledge:retry`、`knowledge:test`。
- 只读接口（知识库列表/详情、文档列表、文档分段列表、分段列表）共用 `knowledge:list`。
- `POST /api/v1/knowledge-bases/{kb_id}/documents` 由 V1 仅校验登录升级为 `knowledge:upload`（仍需登录）。
- 路由权限：`/knowledge` → `knowledge:list`；`/knowledge/create` → `knowledge:create`；`/knowledge/:id`、`/knowledge/:id/documents`、`/knowledge/:id/segments` → `knowledge:list`；`/knowledge/:id/test` → `knowledge:test`。
- 统一响应 HTTP 200 + `{code, message, data}`；401/403 语义遵循 PRD FR-2.5。
- 前端无权限按钮不渲染；写操作（创建、上传、重试、删除、保存配置、编辑保存）失败展示可见错误提示。
- 不新增数据表、不改表结构；本计划书仅包含设计文档，不包含实现代码。

## Review Focus

1. **`operator` 上传文档返回 403**：`POST /knowledge-bases/{id}/documents` 需 `knowledge:upload`（PRD AC-B4 明确场景）→ Task 1。
2. **无 `knowledge:upload` 访问知识库详情**：不显示「上传文档」按钮；无 `knowledge:test` 时「检索测试」入口不可见，直接访问 `/knowledge/{id}/test` 进入 403 页面 → Task 2、AC-C4。
3. **检索测试接口与页面分离**：`POST /{kb_id}/retrieval-test` 需 `knowledge:test`；页面路由同样需 `knowledge:test`，页面内「执行测试」按钮由路由权限保证 → UI 设计。
4. **文档管理页与详情页按钮**：上传、重试、删除、查看分段在 `Detail.tsx` 与 `Documents.tsx` 中各有一套入口，必须分别包裹；隐藏上传按钮时对应隐藏的 `file input` 一并隐藏 → Task 2。
5. **分段编辑权限**：分段列表页行内「编辑」与「保存」均需 `knowledge:update`；当前分段管理页**无删除入口**（PRD FR-4.4 亦无该按钮条目），后端 `DELETE /api/v1/knowledge-bases/{kb_id}/segments/{seg_id}` 仍声明 `knowledge:delete`，如后续新增删除入口须按该权限控制 → Task 2。
6. **配置保存权限**：知识库详情「配置」页签的「保存配置」需 `knowledge:update`；`PUT /knowledge-bases/{kb_id}/config` 同权限 → Task 1/2。

---

## 一、模块定位与范围

| 项 | 内容 |
|----|------|
| 后端代码 | `src/modules/knowledge/{api,service,repository,model,schema}.py`；协作：`src/core/deps.py` |
| 前端代码 | `app/src/pages/knowledge/{List,Create,Detail,Documents,Segments,Test}.tsx`、`app/src/App.tsx`、`app/src/layouts/DashboardLayout.tsx` |
| 本版本范围 | 知识库 15 条接口权限声明、6 条路由守卫、页面按钮权限、错误提示补齐 |
| 不在范围 | 向量检索/文档解析算法调整、MinIO 存储改造、数据级权限（如仅本人创建的知识库） |

## 二、架构设计

### 2.1 组件职责

| 组件 | 职责 | V2 变化 |
|------|------|---------|
| `knowledge/api.py` | 15 条路由：知识库 CRUD、配置更新、文档上传/列表/删除/重试/分段列表、分段列表/编辑/删除、检索测试 | 逐条注入 `require_permission("knowledge:*")`；上传路由由 `get_current_user` 改为 `require_permission("knowledge:upload")` |
| `knowledge/service.py` | 知识库与文档处理（上传后后台任务解析分段）、分段编辑、检索测试 | 不变（权限仅在 API 层声明） |
| `knowledge/repository.py` | 知识库/文档/分段查询 | 不变 |
| `knowledge/model.py` | `KnowledgeBase`、`Document`、`Segment` | 不变 |
| `knowledge/schema.py` | 创建/更新/配置/详情、文档、分段、检索测试 Schema | 不变 |
| `pages/knowledge/List.tsx` | 知识库列表、创建入口、删除 | 按钮权限显隐 + 错误提示 |
| `pages/knowledge/Detail.tsx` | 知识库详情（概览/文档/配置页签）、上传、重试、删除、检索测试入口 | 按钮权限显隐 + 错误提示 |
| `pages/knowledge/Documents.tsx` | 文档管理：上传、重试、删除、查看分段 | 按钮权限显隐 + 错误提示 |
| `pages/knowledge/Segments.tsx` | 分段管理：编辑/保存、取消（当前无删除入口） | 按钮权限显隐 + 错误提示 |
| `pages/knowledge/Test.tsx` | 检索测试页面 | 由路由 `knowledge:test` 保护 |

### 2.2 知识库接口权限声明（15 条）

| 方法与路径 | 权限码 | 说明 |
|------------|--------|------|
| `GET /api/v1/knowledge-bases` | `knowledge:list` | 知识库分页列表 |
| `GET /api/v1/knowledge-bases/{kb_id}` | `knowledge:list` | 知识库详情 |
| `GET /api/v1/knowledge-bases/{kb_id}/documents` | `knowledge:list` | 文档分页列表 |
| `GET /api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/segments` | `knowledge:list` | 指定文档分段分页列表 |
| `GET /api/v1/knowledge-bases/{kb_id}/segments` | `knowledge:list` | 分段分页列表 |
| `POST /api/v1/knowledge-bases` | `knowledge:create` | 创建知识库 |
| `PUT /api/v1/knowledge-bases/{kb_id}` | `knowledge:update` | 更新知识库基本信息 |
| `PUT /api/v1/knowledge-bases/{kb_id}/config` | `knowledge:update` | 更新分段/检索配置 |
| `PUT /api/v1/knowledge-bases/{kb_id}/segments/{seg_id}` | `knowledge:update` | 编辑分段内容 |
| `DELETE /api/v1/knowledge-bases/{kb_id}` | `knowledge:delete` | 删除知识库（含文档/分段） |
| `DELETE /api/v1/knowledge-bases/{kb_id}/documents/{doc_id}` | `knowledge:delete` | 删除文档 |
| `DELETE /api/v1/knowledge-bases/{kb_id}/segments/{seg_id}` | `knowledge:delete` | 删除分段（后端接口；当前页面无入口） |
| `POST /api/v1/knowledge-bases/{kb_id}/documents` | `knowledge:upload` | 上传文档（V1 仅登录 → V2 权限码） |
| `POST /api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/retry` | `knowledge:retry` | 重试失败文档处理 |
| `POST /api/v1/knowledge-bases/{kb_id}/retrieval-test` | `knowledge:test` | 检索测试 |

### 2.3 前端路由与权限

| 路由 | 页面 | 所需权限 |
|------|------|----------|
| `/knowledge` | 知识库列表 | `knowledge:list` |
| `/knowledge/create` | 创建知识库 | `knowledge:create` |
| `/knowledge/:id` | 知识库详情 | `knowledge:list` |
| `/knowledge/:id/documents` | 文档管理 | `knowledge:list` |
| `/knowledge/:id/segments` | 分段管理 | `knowledge:list` |
| `/knowledge/:id/test` | 检索测试 | `knowledge:test` |

### 2.4 文档上传权限链路

```mermaid
sequenceDiagram
    participant U as 用户（知识库详情/文档管理）
    participant FE as 前端 apiClient（multipart）
    participant API as POST /knowledge-bases/{id}/documents
    participant DEP as require_permission("knowledge:upload")
    participant SVC as KnowledgeService.upload_document
    participant DB as SQLite
    U->>FE: 选择文件并上传
    FE->>API: multipart/form-data + Bearer token
    API->>DEP: 认证 + 校验 knowledge:upload
    alt 无权限
        DEP-->>FE: code=403 "无权限执行该操作"
        FE->>FE: 展示错误提示，保持登录
    else 有权
        DEP->>SVC: 保存文档记录并投递后台处理任务
        SVC->>DB: INSERT documents（status=pending）
        SVC-->>FE: DocumentRead
        FE->>FE: 刷新文档列表
    end
```

## 三、数据库设计

### 3.1 概念模型（类图）

```mermaid
classDiagram
    class KnowledgeBase {
        +int id
        +str name
        +str description
        +str status
        +int document_count
        +int segment_count
        +str embedding_model
        +str chunk_method
        +int chunk_size
        +int chunk_overlap
        +str retrieval_strategy
        +int top_k
        +float similarity_threshold
        +str created_by
        +Document[] documents
    }
    class Document {
        +int id
        +int knowledge_base_id
        +str file_name
        +str file_type
        +str file_size
        +str minio_path
        +str status
        +int segment_count
        +int word_count
        +str error_message
        +str uploaded_by
        +datetime processed_at
        +Segment[] segments
    }
    class Segment {
        +int id
        +int knowledge_base_id
        +int document_id
        +int position
        +str content
        +int word_count
        +int token_count
        +int hit_count
    }
    KnowledgeBase "1" --> "0..*" Document : 包含
    Document "1" --> "0..*" Segment : 切分
    KnowledgeBase "1" --> "0..*" Segment : 冗余归属
```

### 3.2 物理模型（ER 模型）

```mermaid
erDiagram
    KNOWLEDGE_BASES ||--o{ DOCUMENTS : "knowledge_base_id"
    DOCUMENTS ||--o{ SEGMENTS : "document_id"
    KNOWLEDGE_BASES ||--o{ SEGMENTS : "knowledge_base_id"

    KNOWLEDGE_BASES {
        bigint id PK "自增"
        varchar name "200"
        varchar description "500, 可空"
        varchar status "50, empty/indexing/ready/error"
        integer document_count "默认 0"
        integer segment_count "默认 0"
        varchar embedding_model "100, 默认 text-embedding-ada-002"
        varchar chunk_method "20, fixed/sentence/paragraph"
        integer chunk_size "默认 500"
        integer chunk_overlap "默认 50"
        varchar retrieval_strategy "20, vector/fulltext/hybrid"
        integer top_k "默认 5"
        float similarity_threshold "默认 0.7"
        varchar created_by "100, 可空"
        datetime created_at
        datetime updated_at
    }
    DOCUMENTS {
        bigint id PK "自增"
        bigint knowledge_base_id FK "knowledge_bases.id CASCADE"
        varchar file_name "500"
        varchar file_type "50"
        varchar file_size "50, 可空"
        varchar minio_path "1000, 可空"
        varchar status "50, pending/processing/completed/failed"
        integer segment_count "默认 0"
        integer word_count "默认 0"
        text error_message "可空"
        varchar uploaded_by "100, 可空"
        datetime processed_at "可空"
        datetime created_at
        datetime updated_at
    }
    SEGMENTS {
        bigint id PK "自增"
        bigint knowledge_base_id FK "knowledge_bases.id CASCADE"
        bigint document_id FK "documents.id CASCADE"
        integer position "文档内序号"
        text content "分段内容"
        integer word_count "默认 0"
        integer token_count "默认 0"
        integer hit_count "默认 0"
        datetime created_at
        datetime updated_at
    }
```

- `segments` 同时保存 `knowledge_base_id` 与 `document_id`（冗余归属便于按库查询）；创建分段时须保证二者一致。
- 完整字段字典见 `database-plan.md` 4.10~4.12。

## 四、UI 设计（页面设计）

### 4.1 页面清单

| 路由 | 页面 | 原型 |
|------|------|------|
| `/knowledge` | 知识库列表 | `docs/ui/v5_kb.html`（列表区块） |
| `/knowledge/create` | 创建知识库 | `docs/ui/v5_kb.html`（创建表单） |
| `/knowledge/:id` | 知识库详情（概览/文档/配置页签） | `docs/ui/v5_kb.html`（详情区块） |
| `/knowledge/:id/documents` | 文档管理 | `docs/ui/v5_kb.html`（文档区块） |
| `/knowledge/:id/segments` | 分段管理 | `docs/ui/v5_kb.html`（分段区块） |
| `/knowledge/:id/test` | 检索测试 | `docs/ui/v5_kb.html`（检索测试区块） |

### 4.2 页面结构与组件

**知识库列表 `/knowledge`**

- 顶部工具栏：标题「知识库管理」；主按钮「创建知识库」；搜索框。
- 表格（现状）：列 `名称`、`嵌入模型`、`文档数`、`分段数`、`状态`（empty/indexing/ready/error 徽标）、`更新时间`、`操作`；行内「删除」二次确认。
- 空态提示创建入口。

**创建知识库页 `/knowledge/create`**

- 表单字段：名称、描述、嵌入模型；分段策略（`chunk_method`、`chunk_size`、`chunk_overlap`）；检索策略（`retrieval_strategy`、`top_k`、`similarity_threshold`）；按钮「取消」「创建」（提交中显示「创建中...」，由路由权限 `knowledge:create` 保证）。

**知识库详情 `/knowledge/:id`**

- 头部：名称、状态、计数；头部操作按钮：「检索测试」跳转（`knowledge:test`）、「上传文档」（`knowledge:upload`）。
- 页签（现状顺序）：`文档管理`（行内「查看分段」`knowledge:list`、「重试」`knowledge:retry`、「删除」`knowledge:delete`）/ `概览` / `配置`（表单 + 「保存配置」`knowledge:update`）。「文档管理」为页签而非头部按钮；「查看分段」为文档行内操作。

**文档管理 `/knowledge/:id/documents`**

- 工具栏：「上传文档」（含隐藏 `file input`）；表格列：文件名、类型、大小、状态、分段数、字数、上传者、操作；行内「重试」「删除」「查看分段」。

**分段管理 `/knowledge/:id/segments`**

- 分段列表/卡片：序号、内容摘要、字数、Token 数、命中次数、操作；支持按文档过滤；行内「编辑」进入编辑态，编辑态显示「保存」与「取消」。当前页面无删除分段入口（后端删除接口仍受 `knowledge:delete` 保护，如后续补充入口须按该权限控制）。
- 保存失败展示后端 `message`。

**检索测试 `/knowledge/:id/test`**

- 查询输入（query）、策略（vector/fulltext/hybrid）、`top_k`、相似度阈值；「开始检索」按钮（路由权限 `knowledge:test` 保证）；结果列表展示得分、来源文档、分段内容。

### 4.3 权限显隐规则

| 页面 / 操作 | 所需权限 | 无权限表现 |
|-------------|----------|------------|
| 侧边栏「知识库」 | `knowledge:list` | 不渲染菜单项 |
| 路由 `/knowledge`、`/knowledge/:id`、`/knowledge/:id/documents`、`/knowledge/:id/segments` | `knowledge:list` | 403 页面 |
| 路由 `/knowledge/create` | `knowledge:create` | 403 页面 |
| 路由 `/knowledge/:id/test` | `knowledge:test` | 403 页面 |
| 列表「创建知识库」 | `knowledge:create` | 不渲染 |
| 列表行内「删除知识库」 | `knowledge:delete` | 不渲染 |
| 详情「上传文档」 | `knowledge:upload` | 不渲染（含关联隐藏 file input） |
| 详情「检索测试」入口 | `knowledge:test` | 不渲染 |
| 详情行内「重试」 | `knowledge:retry` | 不渲染 |
| 详情行内「删除」 | `knowledge:delete` | 不渲染 |
| 详情「查看分段」 | `knowledge:list` | 页面已有，保持可见 |
| 详情配置页签「保存配置」 | `knowledge:update` | 不渲染 |
| 文档管理「上传文档」 | `knowledge:upload` | 不渲染（含关联隐藏 file input） |
| 文档管理行内「重试」 | `knowledge:retry` | 不渲染 |
| 文档管理行内「删除」 | `knowledge:delete` | 不渲染 |
| 文档管理「查看分段」 | `knowledge:list` | 页面已有，保持可见 |
| 分段管理行内「编辑 / 保存」 | `knowledge:update` | 不渲染 |
| 分段管理删除分段 | —（当前页面无删除入口；后端接口权限码 `knowledge:delete`） | 不新增交互 |
| 检索测试「开始检索」 | 路由权限 `knowledge:test` 保证 | 由路由保证 |

### 4.4 静态原型要求（`docs/ui/v5_kb.html`）

- 补充权限态演示：管理员全部可见；运营人员（只读）仅列表/详情/文档/分段/查看入口，无创建、上传、重试、删除、保存配置、编辑分段、检索测试入口（检索测试路由入口隐藏）；无 `knowledge:list` 时菜单隐藏并演示 `/403`。
- 无 `knowledge:test` 用户直接访问 `/knowledge/{id}/test` 的 403 页面演示。
- 交互演示：上传进度/loading、文档状态徽标、重试、删除确认、配置保存 loading、分段编辑保存、检索测试结果与错误提示。
- 技术形态：单文件 HTML + 内嵌 CSS + 原生 JavaScript，沿用既有设计变量。

## 五、接口与权限映射

见 2.2 表格（15 条）；接口数量核对：knowledge 资源 15 条 = 5 条 `knowledge:list` + 1 条 `knowledge:create` + 3 条 `knowledge:update` + 3 条 `knowledge:delete` + 1 条 `knowledge:upload` + 1 条 `knowledge:retry` + 1 条 `knowledge:test`。

## 六、任务拆分与实施步骤

### Task 1: 知识库 15 条路由声明权限码

**Files:**
- Modify: `src/modules/knowledge/api.py`
- Test: `test/test_rbac_routes.py`、`test/test_rbac_api.py`

- [ ] **Step 1:** 按 2.2 为 15 条路由注入 `Depends(require_permission("knowledge:*"))`；上传路由将原 `get_current_user` 依赖替换为 `require_permission("knowledge:upload")`（上传处理所需当前用户信息可通过依赖返回值获取）。
- [ ] **Step 2:** 路由覆盖测试确认 knowledge 资源 15 条映射完整；集成测试确认无 token 401、`operator` 调用上传文档与创建/删除返回 403（AC-B4）、管理员放行。
- [ ] **Step 3:** 运行 `pytest test/test_rbac_routes.py test/test_rbac_api.py -q`，预期通过。状态：**未完成**。

### Task 2: 知识库路由守卫与页面按钮权限

**Files:**
- Modify: `app/src/App.tsx`、`app/src/pages/knowledge/List.tsx`、`Detail.tsx`、`Documents.tsx`、`Segments.tsx`（`Create.tsx` 保存由路由保证；`Test.tsx` 仅路由保护）

- [ ] **Step 1:** 在 `App.tsx` 按 2.3 为 6 条知识库路由包裹对应 `RequirePermission`。
- [ ] **Step 2:** `knowledge/List.tsx` 包裹「创建知识库」（`knowledge:create`）与行内「删除」（`knowledge:delete`）。
- [ ] **Step 3:** `knowledge/Detail.tsx` 按 4.3 包裹「上传文档」（含隐藏 file input）、「检索测试」入口、「重试」、「删除」、配置页签「保存配置」；「查看分段」保持可见。
- [ ] **Step 4:** `knowledge/Documents.tsx` 包裹「上传文档」（含隐藏 file input）、行内「重试」、「删除」；「查看分段」保持可见。
- [ ] **Step 5:** `knowledge/Segments.tsx` 行内「编辑」与编辑态「保存」按 `knowledge:update` 包裹；当前页面无删除分段入口，不新增删除交互（后端 `DELETE /{kb_id}/segments/{seg_id}` 仍声明 `knowledge:delete`）。
- [ ] **Step 6:** 创建、上传、重试、删除、保存配置、编辑保存失败时展示可见错误提示（403 优先后端 `message`），不得仅 `console.error`。状态：**未完成**。

### Task 3: 知识库验收

- [ ] **Step 1:** 手工验证 AC-B4（`operator` 上传文档 403）、AC-C4（无 `knowledge:upload` 不显示上传按钮；无 `knowledge:test` 入口隐藏且直接访问进入 403 页面）、AC-C6、AC-C10。状态：**未完成**。

## 七、验收标准

| 编号 | 场景 | 预期结果 |
|------|------|----------|
| AC-B2 | 超级管理员调用全部知识库接口 | 全部放行 |
| AC-B3 | `operator` 调用 `GET /api/v1/knowledge-bases` 及文档/分段只读接口 | 200 正常返回 |
| AC-B4 | `operator` 调用 `POST /api/v1/knowledge-bases/{id}/documents` | `code=403`，`message="无权限执行该操作"` |
| AC-C1 | `operator` 登录 | 知识库菜单与只读页面可见；无创建/上传/删除/重试等写按钮 |
| AC-C4 | 无 `knowledge:upload` 访问知识库详情；无 `knowledge:test` | 不显示「上传文档」；「检索测试」入口不可见，直接访问 `/knowledge/{id}/test` 进入 403 页面 |
| AC-C6 | 权限收回后页面仍停留旧界面，点击删除 | 后端 403，前端提示「无权限执行该操作」，不退出登录，操作不生效 |
| AC-C10 | 管理员登录 | 知识库页面、菜单、按钮与 V1 行为一致，上传与检索测试等流程回归通过 |

## 八、风险、假设与遗留

| 编号 | 内容 | 应对 |
|------|------|------|
| R1 | 上传接口原依赖 `get_current_user` 并读取 `user.id` 写入 `uploaded_by`；改为 `require_permission` 后需继续取得用户对象 | `require_permission` 依赖返回 `User`，路由参数继续使用该返回值；实现时不得丢失 `uploaded_by` |
| R2 | 删除知识库/文档时文档与分段依赖 ORM 会话级联（`KnowledgeBase.documents`、`Document.segments` 的 `cascade="all, delete-orphan"`）；SQLite 外键约束未启用不影响该级联 | 实现验证时直查 `documents`/`segments` 确认无残留；如需兜底可在服务层显式清理（与 `database-plan.md` 风险 D1 同源） |
| R3 | 隐藏 JSX 按钮时需同时隐藏关联的隐藏 `<input type="file">` | Task 2 明确要求一并包裹，避免无权限用户仍可触发文件选择 |
| R4 | 分段编辑提供「编辑」与「保存」两个交互步骤，均需受 `knowledge:update` 约束 | 入口隐藏即可阻断；保存接口独立校验 |
| R5 | 检索测试页路由权限 `knowledge:test` 与接口权限一致 | 页面内「执行测试」不再单独判断，由路由守卫保证 |
| R6 | 文档后台处理任务（`BackgroundTasks`）无权限上下文 | 后台任务由已授权上传请求触发，内部不进行用户权限判定；沿用 V1 逻辑 |
| R7 | 知识库列表与详情返回的计数（`document_count`/`segment_count`）可能为冗余字段 | 本版本不改业务逻辑 |
