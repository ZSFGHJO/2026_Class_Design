-- ============================================================================
-- 辰光 Agent 平台（Chenguang Agent Platform）— 初始化数据脚本
-- ============================================================================
-- 文件：docs/design/db/init_data.sql
-- 目标数据库：MySQL 8.0+（先执行 docs/design/db/script.sql 建库建表）
-- 用法：mysql -u root -p chenguang < docs/design/db/init_data.sql
-- 特性：幂等（可重复执行）；权限码以 PRD V3 FR-3.2 的 48 条清单为准；
--       种子语义与 src/core/permissions.py、init_data.py 保持一致。
-- 内容：
--   1. RBAC：48 条权限码、2 个内置角色（admin / operator）、
--      内置角色默认权限关联、演示账号 admin / operator（密码均为 123456）。
--   2. 业务演示数据：5 个供应商、10 个模型、4 个 Prompt 及版本、
--      3 个知识库、4 个文档、8 个分段、4 个工具、4 个 Agent 及版本。
--   3. 密码哈希为 bcrypt（$2b$12$...），与 init_data.py 生成的演示账号一致。
--   4. 种子表采用显式主键 + 主键冲突跳过（重复执行不重复插入、不覆盖既有演示数据）；
--      仅 permissions 按权限码同步 name / description（PRD FR-3.4）。
--      演示账号角色绑定仅对本次新建的账号执行，不修改已存在账号的角色。
--   5. 本脚本面向空库初始化；存量 SQLite 库升级请执行 python init_data.py；
--      存量 MySQL 库需先切换 src/core/config.py 的 DATABASE_URL 并安装异步驱动
--      （如 aiomysql / asyncmy）后执行 init_data.py；本脚本不迁移既有业务数据。
--   6. 无需在 Redis 中预置数据；验证码为运行时临时键（见 script.sql 附注）。
-- ============================================================================

USE `chenguang`;
SET NAMES utf8mb4;

-- ============================================================================
-- 一、RBAC 权限与账号种子数据
-- ============================================================================

-- 1.1 清理 V1 遗留的通配符权限码（仅精确匹配 5 条）及其角色关联
DELETE rp FROM `role_permissions` rp
JOIN `permissions` p ON p.`id` = rp.`permission_id`
WHERE p.`code` IN ('agent:*', 'model:*', 'prompt:*', 'knowledge:*', 'tool:*');
DELETE FROM `permissions`
WHERE `code` IN ('agent:*', 'model:*', 'prompt:*', 'knowledge:*', 'tool:*');

-- 1.2 内置角色（按 uk_roles_code 幂等：已存在则跳过，不覆盖既有名称/描述）
INSERT INTO `roles` (`code`, `name`, `description`) VALUES
  ('admin', '管理员', '系统管理员,拥有全部权限'),
  ('operator', '运营人员', '日常业务操作人员')
ON DUPLICATE KEY UPDATE `id` = `id`;

-- 1.3 48 条权限码（按 uk_permissions_code 幂等 upsert；MySQL 8.0.19+ 行别名语法）
INSERT INTO `permissions` (`code`, `name`, `description`) VALUES
  ('user:list', '查看用户', NULL),
  ('user:create', '创建用户', NULL),
  ('user:update', '修改用户', NULL),
  ('user:delete', '删除用户', NULL),
  ('role:list', '查看角色', NULL),
  ('role:create', '创建角色', NULL),
  ('role:update', '修改角色', NULL),
  ('role:delete', '删除角色', NULL),
  ('role:assign', '分配角色权限', NULL),
  ('permission:list', '查看权限', NULL),
  ('permission:create', '创建权限', NULL),
  ('permission:update', '修改权限', NULL),
  ('permission:delete', '删除权限', NULL),
  ('provider:list', '查看供应商', NULL),
  ('provider:create', '创建供应商', NULL),
  ('provider:update', '修改供应商', NULL),
  ('provider:delete', '删除供应商', NULL),
  ('provider:test', '测试供应商连接', NULL),
  ('model:list', '查看模型', NULL),
  ('model:create', '创建模型', NULL),
  ('model:update', '修改模型', NULL),
  ('model:delete', '删除模型', NULL),
  ('prompt:list', '查看 Prompt', NULL),
  ('prompt:create', '创建 Prompt', NULL),
  ('prompt:update', '修改 Prompt', NULL),
  ('prompt:delete', '删除 Prompt', NULL),
  ('prompt:publish', '发布 Prompt', NULL),
  ('prompt:rollback', '回滚 Prompt 版本', NULL),
  ('agent:list', '查看 Agent', NULL),
  ('agent:create', '创建 Agent', NULL),
  ('agent:update', '修改 Agent', NULL),
  ('agent:delete', '删除 Agent', NULL),
  ('agent:status', '启停 Agent', NULL),
  ('agent:publish', '发布 Agent 版本', NULL),
  ('agent:rollback', '回滚 Agent 版本', NULL),
  ('knowledge:list', '查看知识库', NULL),
  ('knowledge:create', '创建知识库', NULL),
  ('knowledge:update', '修改知识库', NULL),
  ('knowledge:delete', '删除知识库资源', NULL),
  ('knowledge:upload', '上传文档', NULL),
  ('knowledge:retry', '重试文档处理', NULL),
  ('knowledge:test', '检索测试', NULL),
  ('tool:list', '查看工具', NULL),
  ('tool:create', '注册工具', NULL),
  ('tool:update', '修改工具', NULL),
  ('tool:delete', '删除工具', NULL),
  ('tool:status', '启停工具', NULL),
  ('tool:test', '测试工具', NULL)
AS new
ON DUPLICATE KEY UPDATE `name` = new.`name`, `description` = new.`description`;

-- 1.4 内置角色默认权限（只增不减：INSERT IGNORE 保留管理员手工追加的其他权限）
SET @role_admin := (SELECT `id` FROM `roles` WHERE `code` = 'admin' ORDER BY `id` LIMIT 1);
SET @role_operator := (SELECT `id` FROM `roles` WHERE `code` = 'operator' ORDER BY `id` LIMIT 1);

-- admin 角色：全部 48 条权限码
INSERT IGNORE INTO `role_permissions` (`role_id`, `permission_id`)
SELECT @role_admin, p.`id` FROM `permissions` p
WHERE p.`code` IN ('user:list', 'user:create', 'user:update', 'user:delete', 'role:list', 'role:create', 'role:update', 'role:delete', 'role:assign', 'permission:list', 'permission:create', 'permission:update', 'permission:delete', 'provider:list', 'provider:create', 'provider:update', 'provider:delete', 'provider:test', 'model:list', 'model:create', 'model:update', 'model:delete', 'prompt:list', 'prompt:create', 'prompt:update', 'prompt:delete', 'prompt:publish', 'prompt:rollback', 'agent:list', 'agent:create', 'agent:update', 'agent:delete', 'agent:status', 'agent:publish', 'agent:rollback', 'knowledge:list', 'knowledge:create', 'knowledge:update', 'knowledge:delete', 'knowledge:upload', 'knowledge:retry', 'knowledge:test', 'tool:list', 'tool:create', 'tool:update', 'tool:delete', 'tool:status', 'tool:test');

-- operator 角色：9 条只读权限码
INSERT IGNORE INTO `role_permissions` (`role_id`, `permission_id`)
SELECT @role_operator, p.`id` FROM `permissions` p
WHERE p.`code` IN ('user:list', 'role:list', 'permission:list', 'provider:list', 'model:list', 'prompt:list', 'agent:list', 'knowledge:list', 'tool:list');

-- 1.5 演示账号（已存在则跳过，不重置密码、邮箱、启用状态与角色）
SET @admin_user_exists := (SELECT COUNT(*) FROM `users` WHERE `username` = 'admin');
SET @operator_user_exists := (SELECT COUNT(*) FROM `users` WHERE `username` = 'operator');
INSERT INTO `users` (`username`, `email`, `hashed_password`, `is_active`, `is_superuser`) VALUES
  ('admin', 'admin@example.com', '$2b$12$LURigUBRojN7IiNOsDhWSOSn2rcNiYfgz3CW1eJA9O7H9SJmBn26G', 1, 1),
  ('operator', 'operator@example.com', '$2b$12$vNiu8WOxAFM0MAULulxc5uL.gzRoci/1RrmG19iXfulWNKu619UsC', 1, 0)
ON DUPLICATE KEY UPDATE `id` = `id`;

-- 1.6 演示账号角色绑定（仅对本次新建的账号执行；已存在账号不改动其角色）
INSERT IGNORE INTO `user_roles` (`user_id`, `role_id`)
SELECT u.`id`, r.`id` FROM `users` u JOIN `roles` r ON r.`code` = 'admin'
WHERE u.`username` = 'admin' AND @admin_user_exists = 0;
INSERT IGNORE INTO `user_roles` (`user_id`, `role_id`)
SELECT u.`id`, r.`id` FROM `users` u JOIN `roles` r ON r.`code` = 'operator'
WHERE u.`username` = 'operator' AND @operator_user_exists = 0;

-- ============================================================================
-- 二、业务演示数据（对应 init_data.py；显式主键，主键冲突则跳过）
-- ============================================================================

-- 2.1 模型供应商（5 个，id 1-5）
INSERT INTO `model_providers` (`id`, `name`, `type`, `status`, `endpoint`, `api_key`, `description`) VALUES
  (1, 'OpenAI', 'openai', 'connected', 'https://api.openai.com/v1', 'sk-demo-openai-key', 'OpenAI 官方 API，支持 GPT-4o 等模型'),
  (2, 'Anthropic', 'anthropic', 'connected', 'https://api.anthropic.com', 'sk-ant-demo-key', 'Anthropic Claude 系列模型'),
  (3, '阿里云通义千问', 'aliyun', 'connected', 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'sk-demo-aliyun-key', '阿里云通义千问大模型服务'),
  (4, '智谱AI', 'custom', 'connected', 'https://open.bigmodel.cn/api/paas/v4', 'sk-demo-zhipu-key', '智谱 AI GLM 系列模型'),
  (5, 'DeepSeek', 'custom', 'connected', 'https://api.deepseek.com', 'sk-demo-deepseek-key', '深度求索 DeepSeek 大模型')
ON DUPLICATE KEY UPDATE `id` = `id`;

-- 2.2 大语言模型（10 个，id 1-10；主键或 uk_models_model_id 冲突则跳过）
INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (1, 'GPT-4o', 'gpt-4o', 1, 'function_call,vision,streaming', 128000, 'available', 5.000000, 15.000000, 'USD', 1, 'OpenAI 旗舰多模态模型，支持视觉与工具调用')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (2, 'GPT-4o Mini', 'gpt-4o-mini', 1, 'function_call,streaming', 128000, 'available', 0.150000, 0.600000, 'USD', 0, '轻量高效，适合日常对话与简单任务')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (3, 'Claude 3.5 Sonnet', 'claude-3-5-sonnet-20241022', 2, 'function_call,streaming', 200000, 'available', 3.000000, 15.000000, 'USD', 0, 'Anthropic 新一代主力模型，长上下文表现优秀')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (4, 'Claude 3.5 Haiku', 'claude-3-5-haiku-20241022', 2, 'streaming', 200000, 'available', 0.800000, 4.000000, 'USD', 0, 'Anthropic 轻量快速模型')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (5, '通义千问 Qwen-Max', 'qwen-max', 3, 'function_call,streaming', 32000, 'available', 0.800000, 2.000000, 'USD', 0, '阿里云旗舰推理模型')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (6, '通义千问 Qwen-Plus', 'qwen-plus', 3, 'function_call,streaming', 128000, 'available', 0.280000, 0.920000, 'USD', 0, '通义千问高性价比模型')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (7, '智谱 GLM-4', 'glm-4', 4, 'function_call,streaming', 128000, 'available', 1.000000, 1.000000, 'USD', 0, '智谱 AI 通用大模型')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (8, '智谱 GLM-4-Flash', 'glm-4-flash', 4, 'streaming', 128000, 'available', 0.050000, 0.050000, 'USD', 0, '智谱免费轻量模型')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (9, 'DeepSeek Chat', 'deepseek-chat', 5, 'function_call,streaming', 64000, 'available', 0.050000, 0.280000, 'USD', 0, 'DeepSeek 通用对话模型')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `models` (`id`, `name`, `model_id`, `provider_id`, `capabilities`, `context_length`, `status`, `input_price`, `output_price`, `currency`, `is_default`, `description`)
VALUES (10, 'DeepSeek Coder', 'deepseek-coder', 5, 'function_call,streaming', 128000, 'available', 0.140000, 0.280000, 'USD', 0, 'DeepSeek 代码生成专用模型')
ON DUPLICATE KEY UPDATE `id` = `id`;

-- 2.3 Prompt 模板及初始版本（id 1-4）
INSERT INTO `prompts` (`id`, `name`, `description`, `category`, `tags`, `content`, `variables`, `version`, `status`, `created_by`)
VALUES (1, '智能客服助手', '通用智能客服系统提示词', 'customer_service', '["客服","问答","通用"]', '你是一位专业、耐心的智能客服助手。\n请遵循以下原则：\n1. 始终使用礼貌、友好的语气回复用户。\n2. 当不确定答案时，诚实告知并建议联系人工客服。\n3. 优先使用知识库中的信息回答，不要编造事实。\n4. 回复简洁明了，避免长篇大论。\n\n用户问题：{{question}}', '[{"name":"question","description":"用户提出的问题","type":"string"}]', 'v1.0', 'published', 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `prompt_versions` (`id`, `prompt_id`, `version`, `content`, `changelog`, `is_current`, `published_by`, `published_at`)
VALUES (1, 1, 'v1.0', '你是一位专业、耐心的智能客服助手。\n请遵循以下原则：\n1. 始终使用礼貌、友好的语气回复用户。\n2. 当不确定答案时，诚实告知并建议联系人工客服。\n3. 优先使用知识库中的信息回答，不要编造事实。\n4. 回复简洁明了，避免长篇大论。\n\n用户问题：{{question}}', '初始版本', 1, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `prompts` (`id`, `name`, `description`, `category`, `tags`, `content`, `variables`, `version`, `status`, `created_by`)
VALUES (2, '代码审查专家', '对代码进行专业审查并给出改进建议', 'development', '["代码","审查","开发"]', '你是一位资深代码审查专家。请对以下代码进行审查：\n\n代码：\n```{{language}}\n{{code}}\n```\n\n请从以下维度分析：\n1. 正确性：是否存在逻辑错误或边界问题\n2. 性能：是否有可优化的空间\n3. 安全性：是否存在潜在安全隐患\n4. 可读性：命名、结构是否清晰\n5. 给出具体改进建议', '[{"name":"language","description":"编程语言","type":"string"},{"name":"code","description":"待审查的代码","type":"text"}]', 'v1.0', 'published', 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `prompt_versions` (`id`, `prompt_id`, `version`, `content`, `changelog`, `is_current`, `published_by`, `published_at`)
VALUES (2, 2, 'v1.0', '你是一位资深代码审查专家。请对以下代码进行审查：\n\n代码：\n```{{language}}\n{{code}}\n```\n\n请从以下维度分析：\n1. 正确性：是否存在逻辑错误或边界问题\n2. 性能：是否有可优化的空间\n3. 安全性：是否存在潜在安全隐患\n4. 可读性：命名、结构是否清晰\n5. 给出具体改进建议', '初始版本', 1, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `prompts` (`id`, `name`, `description`, `category`, `tags`, `content`, `variables`, `version`, `status`, `created_by`)
VALUES (3, '文案润色助手', '润色和优化中文文案', 'writing', '["文案","润色","中文"]', '你是一位资深中文文案编辑。请对以下文案进行润色优化：\n\n原文：\n{{text}}\n\n要求：\n- 保持原意不变\n- 语言更流畅、专业\n- 突出核心卖点\n- 控制在 {{max_length}} 字以内', '[{"name":"text","description":"原始文案","type":"text"},{"name":"max_length","description":"最大字数","type":"number"}]', 'v1.0', 'published', 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `prompt_versions` (`id`, `prompt_id`, `version`, `content`, `changelog`, `is_current`, `published_by`, `published_at`)
VALUES (3, 3, 'v1.0', '你是一位资深中文文案编辑。请对以下文案进行润色优化：\n\n原文：\n{{text}}\n\n要求：\n- 保持原意不变\n- 语言更流畅、专业\n- 突出核心卖点\n- 控制在 {{max_length}} 字以内', '初始版本', 1, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `prompts` (`id`, `name`, `description`, `category`, `tags`, `content`, `variables`, `version`, `status`, `created_by`)
VALUES (4, '多语言翻译', '将文本翻译为指定语言', 'translation', '["翻译","多语言"]', '你是一位专业翻译。请将以下文本翻译为 {{target_language}}。\n要求：\n- 准确传达原意\n- 符合目标语言表达习惯\n- 保留专业术语\n\n原文：\n{{text}}', '[{"name":"target_language","description":"目标语言","type":"string"},{"name":"text","description":"待翻译文本","type":"text"}]', 'v1.0', 'draft', 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `prompt_versions` (`id`, `prompt_id`, `version`, `content`, `changelog`, `is_current`, `published_by`, `published_at`)
VALUES (4, 4, 'v1.0', '你是一位专业翻译。请将以下文本翻译为 {{target_language}}。\n要求：\n- 准确传达原意\n- 符合目标语言表达习惯\n- 保留专业术语\n\n原文：\n{{text}}', '初始版本', 1, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;

-- 2.4 知识库（id 1-3）、文档（id 1-4）与分段（id 1-8）
INSERT INTO `knowledge_bases` (`id`, `name`, `description`, `status`, `document_count`, `segment_count`, `embedding_model`, `chunk_method`, `chunk_size`, `chunk_overlap`, `retrieval_strategy`, `top_k`, `similarity_threshold`, `created_by`)
VALUES (1, '产品帮助中心', '产品使用文档、常见问题与操作指南', 'ready', 2, 4, 'text-embedding-ada-002', 'paragraph', 500, 50, 'hybrid', 5, 0.7, 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `documents` (`id`, `knowledge_base_id`, `file_name`, `file_type`, `file_size`, `minio_path`, `status`, `segment_count`, `word_count`, `error_message`, `uploaded_by`, `processed_at`)
VALUES (1, 1, '快速入门指南.md', 'md', '4.2 KB', CONCAT(1, '/', '快速入门指南.md'), 'completed', 2, 320, NULL, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `segments` (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
VALUES (1, 1, 1, 1, '辰光Agent平台是一个一站式 AI Agent 管理平台，支持模型管理、Prompt 编排、知识库 RAG、工具调用和 Agent 版本发布。登录后，管理员可在左侧导航栏进入各模块。', 92, 46, 7)
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `segments` (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
VALUES (2, 1, 1, 2, '快速创建第一个 Agent：进入「Agent 管理」点击「新建」，填写名称、选择绑定模型和知识库，配置系统提示词后保存即可。发布版本后可在对话测试中体验效果。', 79, 39, 4)
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `documents` (`id`, `knowledge_base_id`, `file_name`, `file_type`, `file_size`, `minio_path`, `status`, `segment_count`, `word_count`, `error_message`, `uploaded_by`, `processed_at`)
VALUES (2, 1, '常见问题FAQ.md', 'md', '2.8 KB', CONCAT(1, '/', '常见问题FAQ.md'), 'completed', 2, 280, NULL, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `segments` (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
VALUES (3, 1, 2, 1, '如何重置密码？管理员可在「用户管理」中对指定用户执行重置密码操作，重置后密码为 123456，建议用户首次登录后修改。', 59, 29, 7)
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `segments` (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
VALUES (4, 1, 2, 2, '知识库支持哪些文件格式？目前支持 TXT、Markdown、PDF、DOCX、HTML、CSV 六种格式，单个文件建议不超过 10MB。', 68, 34, 4)
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `knowledge_bases` (`id`, `name`, `description`, `status`, `document_count`, `segment_count`, `embedding_model`, `chunk_method`, `chunk_size`, `chunk_overlap`, `retrieval_strategy`, `top_k`, `similarity_threshold`, `created_by`)
VALUES (2, '公司规章制度', '公司内部制度、考勤、报销等规范文档', 'ready', 1, 2, 'text-embedding-ada-002', 'fixed', 500, 50, 'vector', 3, 0.75, 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `documents` (`id`, `knowledge_base_id`, `file_name`, `file_type`, `file_size`, `minio_path`, `status`, `segment_count`, `word_count`, `error_message`, `uploaded_by`, `processed_at`)
VALUES (3, 2, '员工考勤制度.pdf', 'pdf', '156 KB', CONCAT(2, '/', '员工考勤制度.pdf'), 'completed', 2, 410, NULL, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `segments` (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
VALUES (5, 2, 3, 1, '公司实行标准工时制，工作日为周一至周五，上午 9:00 至下午 18:00，午休 12:00-13:30。迟到 30 分钟以内扣半天年假，超过 30 分钟计旷工半天。', 83, 41, 7)
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `segments` (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
VALUES (6, 2, 3, 2, '报销流程：员工在 OA 系统提交报销单，附发票原件照片，经部门主管审批后转交财务复核，一般 5 个工作日内到账。单次报销超过 5000 元需总监加签。', 75, 37, 4)
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `knowledge_bases` (`id`, `name`, `description`, `status`, `document_count`, `segment_count`, `embedding_model`, `chunk_method`, `chunk_size`, `chunk_overlap`, `retrieval_strategy`, `top_k`, `similarity_threshold`, `created_by`)
VALUES (3, '技术知识库', '研发团队技术文档、架构设计与最佳实践', 'indexing', 1, 2, 'text-embedding-ada-002', 'sentence', 300, 30, 'hybrid', 5, 0.7, 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `documents` (`id`, `knowledge_base_id`, `file_name`, `file_type`, `file_size`, `minio_path`, `status`, `segment_count`, `word_count`, `error_message`, `uploaded_by`, `processed_at`)
VALUES (4, 3, '后端架构设计.md', 'md', '6.5 KB', CONCAT(3, '/', '后端架构设计.md'), 'completed', 2, 580, NULL, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `segments` (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
VALUES (7, 3, 4, 1, '后端采用 FastAPI + SQLAlchemy 2.0 异步架构，按模块划分 model/schema/repository/service/api 五层结构。数据库支持 MySQL 8.4，缓存使用 Redis，对象存储使用 MinIO。', 122, 61, 7)
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `segments` (`id`, `knowledge_base_id`, `document_id`, `position`, `content`, `word_count`, `token_count`, `hit_count`)
VALUES (8, 3, 4, 2, '认证采用 JWT Bearer Token，登录态与验证码存储于 Redis。接口统一返回 ResponseSchema 结构 {code, message, data}，业务异常通过 BizException 抛出。', 109, 54, 4)
ON DUPLICATE KEY UPDATE `id` = `id`;

-- 2.5 工具（4 个，id 1-4；主键或 uk_tools_name 冲突则跳过）
INSERT INTO `tools` (`id`, `name`, `description`, `type`, `status`, `config`, `function_definition`, `call_count_7d`, `success_rate`, `avg_latency`, `created_by`)
VALUES (1, '天气查询', '查询指定城市的实时天气信息', 'http_api', 'enabled', '{"method":"GET","url":"https://api.weather.example.com/current","headers":{"X-API-Key":"demo-key"}}', '{"name":"get_weather","description":"查询指定城市的天气","parameters":{"type":"object","properties":{"city":{"type":"string","description":"城市名称，如 北京"}},"required":["city"]}}', 128, 98.50, 230, 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `tools` (`id`, `name`, `description`, `type`, `status`, `config`, `function_definition`, `call_count_7d`, `success_rate`, `avg_latency`, `created_by`)
VALUES (2, '网络搜索', '调用搜索引擎获取最新信息', 'http_api', 'enabled', '{"method":"POST","url":"https://api.search.example.com/v1/search"}', '{"name":"web_search","description":"搜索互联网信息","parameters":{"type":"object","properties":{"query":{"type":"string","description":"搜索关键词"},"num":{"type":"integer","description":"返回结果数","default":5}},"required":["query"]}}', 356, 95.20, 480, 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `tools` (`id`, `name`, `description`, `type`, `status`, `config`, `function_definition`, `call_count_7d`, `success_rate`, `avg_latency`, `created_by`)
VALUES (3, '计算器', '执行数学表达式计算', 'builtin', 'enabled', '{"precision":10}', '{"name":"calculator","description":"计算数学表达式","parameters":{"type":"object","properties":{"expression":{"type":"string","description":"数学表达式，如 2+3*4"}},"required":["expression"]}}', 89, 99.80, 12, 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `tools` (`id`, `name`, `description`, `type`, `status`, `config`, `function_definition`, `call_count_7d`, `success_rate`, `avg_latency`, `created_by`)
VALUES (4, '代码执行器', '在沙箱环境中执行 Python 代码并返回结果', 'builtin', 'disabled', '{"timeout":30,"memory_limit":"512M"}', '{"name":"run_code","description":"执行 Python 代码","parameters":{"type":"object","properties":{"code":{"type":"string","description":"Python 代码"}},"required":["code"]}}', 0, 0.00, 0, 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;

-- 2.6 Agent 及初始版本（id 1-4；model_id 按 init_data.py 的 model_idx 对应 models.id）
INSERT INTO `agents` (`id`, `name`, `description`, `type`, `status`, `model_id`, `config`, `success_rate`, `call_count_7d`, `version`, `created_by`)
VALUES (1, '智能客服助手', '基于知识库的智能客服，回答产品使用问题', 'conversation', 'active', 1, '{"system_prompt":"你是辰光Agent平台的智能客服助手，请基于知识库回答用户问题。","temperature":0.7,"max_tokens":2048,"knowledge_base":"产品帮助中心"}', 96.80, 1240, 'v1.2', 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `agent_versions` (`id`, `agent_id`, `version`, `config`, `changelog`, `is_current`, `published_by`, `published_at`)
VALUES (1, 1, 'v1.2', '{"system_prompt":"你是辰光Agent平台的智能客服助手，请基于知识库回答用户问题。","temperature":0.7,"max_tokens":2048,"knowledge_base":"产品帮助中心"}', '初始发布版本', 1, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `agents` (`id`, `name`, `description`, `type`, `status`, `model_id`, `config`, `success_rate`, `call_count_7d`, `version`, `created_by`)
VALUES (2, '代码审查助手', '自动审查代码质量并给出改进建议', 'analysis', 'active', 9, '{"system_prompt":"你是资深代码审查专家，从正确性、性能、安全、可读性维度审查代码。","temperature":0.3,"max_tokens":4096}', 92.30, 568, 'v1.0', 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `agent_versions` (`id`, `agent_id`, `version`, `config`, `changelog`, `is_current`, `published_by`, `published_at`)
VALUES (2, 2, 'v1.0', '{"system_prompt":"你是资深代码审查专家，从正确性、性能、安全、可读性维度审查代码。","temperature":0.3,"max_tokens":4096}', '初始发布版本', 1, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `agents` (`id`, `name`, `description`, `type`, `status`, `model_id`, `config`, `success_rate`, `call_count_7d`, `version`, `created_by`)
VALUES (3, '营销文案生成器', '根据产品信息生成营销推广文案', 'creative', 'active', 6, '{"system_prompt":"你是资深营销文案编辑，擅长撰写吸引人的产品推广文案。","temperature":0.9,"max_tokens":1500}', 88.50, 320, 'v1.1', 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `agent_versions` (`id`, `agent_id`, `version`, `config`, `changelog`, `is_current`, `published_by`, `published_at`)
VALUES (3, 3, 'v1.1', '{"system_prompt":"你是资深营销文案编辑，擅长撰写吸引人的产品推广文案。","temperature":0.9,"max_tokens":1500}', '初始发布版本', 1, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;

INSERT INTO `agents` (`id`, `name`, `description`, `type`, `status`, `model_id`, `config`, `success_rate`, `call_count_7d`, `version`, `created_by`)
VALUES (4, '数据分析助手', '帮助分析数据并生成可视化报告建议', 'analysis', 'draft', 3, '{"system_prompt":"你是数据分析专家，能够解读数据并给出业务洞察。","temperature":0.5,"max_tokens":3000}', 0.00, 0, 'v0.1', 'admin')
ON DUPLICATE KEY UPDATE `id` = `id`;
INSERT INTO `agent_versions` (`id`, `agent_id`, `version`, `config`, `changelog`, `is_current`, `published_by`, `published_at`)
VALUES (4, 4, 'v0.1', '{"system_prompt":"你是数据分析专家，能够解读数据并给出业务洞察。","temperature":0.5,"max_tokens":3000}', '初始发布版本', 1, 'admin', NOW())
ON DUPLICATE KEY UPDATE `id` = `id`;

-- ============================================================================
-- 三、初始化结果自检（可选执行，仅查询不修改数据）
-- ============================================================================
-- SELECT 'permissions' AS item, COUNT(*) AS cnt FROM `permissions`
-- UNION ALL SELECT 'roles', COUNT(*) FROM `roles`
-- UNION ALL SELECT 'role_permissions', COUNT(*) FROM `role_permissions`
-- UNION ALL SELECT 'users', COUNT(*) FROM `users`
-- UNION ALL SELECT 'user_roles', COUNT(*) FROM `user_roles`
-- UNION ALL SELECT 'model_providers', COUNT(*) FROM `model_providers`
-- UNION ALL SELECT 'models', COUNT(*) FROM `models`
-- UNION ALL SELECT 'prompts', COUNT(*) FROM `prompts`
-- UNION ALL SELECT 'prompt_versions', COUNT(*) FROM `prompt_versions`
-- UNION ALL SELECT 'knowledge_bases', COUNT(*) FROM `knowledge_bases`
-- UNION ALL SELECT 'documents', COUNT(*) FROM `documents`
-- UNION ALL SELECT 'segments', COUNT(*) FROM `segments`
-- UNION ALL SELECT 'tools', COUNT(*) FROM `tools`
-- UNION ALL SELECT 'agents', COUNT(*) FROM `agents`
-- UNION ALL SELECT 'agent_versions', COUNT(*) FROM `agent_versions`;
