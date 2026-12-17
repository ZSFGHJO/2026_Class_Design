"""RBAC 权限码目录（以 docs/prd/PROJECT_SPEC_V2.md FR-3.2 为唯一定义，共 48 条）。"""

PERMISSION_DEFS: list[tuple[str, str, str]] = [
    # 用户管理
    ("user:list", "查看用户", ""),
    ("user:create", "创建用户", ""),
    ("user:update", "修改用户", ""),
    ("user:delete", "删除用户", ""),
    # 角色管理
    ("role:list", "查看角色", ""),
    ("role:create", "创建角色", ""),
    ("role:update", "修改角色", ""),
    ("role:delete", "删除角色", ""),
    ("role:assign", "分配角色权限", ""),
    # 权限管理
    ("permission:list", "查看权限", ""),
    ("permission:create", "创建权限", ""),
    ("permission:update", "修改权限", ""),
    ("permission:delete", "删除权限", ""),
    # 模型供应商
    ("provider:list", "查看供应商", ""),
    ("provider:create", "创建供应商", ""),
    ("provider:update", "修改供应商", ""),
    ("provider:delete", "删除供应商", ""),
    ("provider:test", "测试供应商连接", ""),
    # 模型管理
    ("model:list", "查看模型", ""),
    ("model:create", "创建模型", ""),
    ("model:update", "修改模型", ""),
    ("model:delete", "删除模型", ""),
    # Prompt 管理
    ("prompt:list", "查看 Prompt", ""),
    ("prompt:create", "创建 Prompt", ""),
    ("prompt:update", "修改 Prompt", ""),
    ("prompt:delete", "删除 Prompt", ""),
    ("prompt:publish", "发布 Prompt", ""),
    ("prompt:rollback", "回滚 Prompt 版本", ""),
    # Agent 管理
    ("agent:list", "查看 Agent", ""),
    ("agent:create", "创建 Agent", ""),
    ("agent:update", "修改 Agent", ""),
    ("agent:delete", "删除 Agent", ""),
    ("agent:status", "启停 Agent", ""),
    ("agent:publish", "发布 Agent 版本", ""),
    ("agent:rollback", "回滚 Agent 版本", ""),
    # 知识库管理
    ("knowledge:list", "查看知识库", ""),
    ("knowledge:create", "创建知识库", ""),
    ("knowledge:update", "修改知识库", ""),
    ("knowledge:delete", "删除知识库资源", ""),
    ("knowledge:upload", "上传文档", ""),
    ("knowledge:retry", "重试文档处理", ""),
    ("knowledge:test", "检索测试", ""),
    # 工具管理
    ("tool:list", "查看工具", ""),
    ("tool:create", "注册工具", ""),
    ("tool:update", "修改工具", ""),
    ("tool:delete", "删除工具", ""),
    ("tool:status", "启停工具", ""),
    ("tool:test", "测试工具", ""),
]

ALL_PERMISSION_CODES: list[str] = [code for code, _, _ in PERMISSION_DEFS]

READONLY_PERMISSION_CODES: list[str] = [
    "user:list",
    "role:list",
    "permission:list",
    "provider:list",
    "model:list",
    "prompt:list",
    "agent:list",
    "knowledge:list",
    "tool:list",
]

LEGACY_WILDCARD_CODES: list[str] = ["agent:*", "model:*", "prompt:*", "knowledge:*", "tool:*"]

ROLE_DEFAULT_PERMISSIONS: dict[str, list[str]] = {
    "admin": ALL_PERMISSION_CODES,
    "operator": READONLY_PERMISSION_CODES,
}
