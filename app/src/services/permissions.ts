// RBAC 权限码常量（与后端 src/core/permissions.py 及 PRD FR-3.2 保持一致，共 48 条）
export const PERMISSIONS = {
  user: { list: 'user:list', create: 'user:create', update: 'user:update', delete: 'user:delete' },
  role: { list: 'role:list', create: 'role:create', update: 'role:update', delete: 'role:delete', assign: 'role:assign' },
  permission: { list: 'permission:list', create: 'permission:create', update: 'permission:update', delete: 'permission:delete' },
  provider: { list: 'provider:list', create: 'provider:create', update: 'provider:update', delete: 'provider:delete', test: 'provider:test' },
  model: { list: 'model:list', create: 'model:create', update: 'model:update', delete: 'model:delete' },
  prompt: { list: 'prompt:list', create: 'prompt:create', update: 'prompt:update', delete: 'prompt:delete', publish: 'prompt:publish', rollback: 'prompt:rollback' },
  agent: { list: 'agent:list', create: 'agent:create', update: 'agent:update', delete: 'agent:delete', status: 'agent:status', publish: 'agent:publish', rollback: 'agent:rollback' },
  knowledge: { list: 'knowledge:list', create: 'knowledge:create', update: 'knowledge:update', delete: 'knowledge:delete', upload: 'knowledge:upload', retry: 'knowledge:retry', test: 'knowledge:test' },
  tool: { list: 'tool:list', create: 'tool:create', update: 'tool:update', delete: 'tool:delete', status: 'tool:status', test: 'tool:test' },
} as const;

export const ALL_PERMISSION_CODES: string[] = Object.values(PERMISSIONS).flatMap((g) => Object.values(g));
