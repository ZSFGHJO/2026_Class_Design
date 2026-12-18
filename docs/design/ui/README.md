# 辰光 Agent · UI 原型（V3）

本目录是辰光 Agent 平台的 **静态 UI 原型**，依据 `docs/prd/PROJECT_SPEC_V3.md` 与 `docs/design/plans/*-plan.md` 产出，用于视觉评审、交互对齐与权限态演示。

- 技术形态：**HTML + CSS + 原生 JavaScript**，无构建工具、无外部依赖、无网络字体与图标库。
- 样式与脚本全部独立成文件：`assets/css/style.css`、`assets/js/main.js`；HTML 中不内嵌 `<style>`、`<script>` 或 `style=""`。
- 主题：**商用 · 科技 · 淡蓝**。全站不使用红色、粉红及另类颜色；青绿与琥珀主要用于状态与类型标识（少量用于图标 / 标签点缀）。
- 每个页面均提供模拟数据与真实跳转链接，并生成对应的 **2x 高清 PNG** 截图（`screenshots/`）。

---

## 一、快速查看

- 直接双击打开 [`index.html`](index.html) 即可浏览原型总览（含页面索引与缩略图）。
- 建议浏览器窗口宽度 ≥ 1440px（截图按 1600×1200 视口生成）。
- 登录页 [`login.html`](login.html)：演示账号 `admin / 123456`（管理员，全部权限），只读账号 `operator / 123456`（运营人员）。点击「一键填入」会自动填充用户名、密码与当前验证码。用 `operator` 登录会以运营人员只读视角进入工作台（`dashboard.html?role=operator`），并在浏览器允许时通过 `sessionStorage` 在本次会话内保持角色；原型登录仅校验必填项与验证码，不校验真实密码。

---

## 二、目录结构

```
docs/design/ui/
├── index.html                 # 原型总览 / 导航（先打开这个）
├── login.html                 # 登录页
├── dashboard.html             # 工作台
├── agents.html                # Agent 管理（列表）
├── agent-detail.html          # Agent 详情（概览 / 配置 / 版本历史 / 监控）
├── models.html                # 模型管理（模型列表 / 供应商管理）
├── prompts.html               # Prompt 管理
├── knowledge.html             # 知识库管理（列表）
├── knowledge-detail.html      # 知识库详情（文档 / 分段 / 概览 / 配置 / 检索测试）
├── tools.html                 # 工具管理
├── conversations.html         # 对话日志（后端待实现，演示数据）
├── analytics.html             # 数据统计（后端待实现，演示数据）
├── system.html                # 系统管理（用户 / 角色 / 权限 + 后端待实现页签）
├── profile.html               # 个人资料
├── 403.html                   # 403 无权限页
├── assets/
│   ├── css/style.css          # 全站样式与设计变量
│   └── js/main.js             # 图标雪碧、角色切换、页签、弹窗、Toast、过滤、登录
├── screenshots/               # 每页对应的 2x 高清 PNG（14 页 + index）
├── ChenguangAgentDesign.md    # 设计系统与原型说明
└── README.md
```

---

## 三、页面清单

| 页面 | 文件 | 对应路由（PRD） | 页面所需权限 | 截图（3200×2400，总览页为整页长图） |
|------|------|------------------|--------------|--------------------------------------|
| 原型总览 | `index.html` | —（评审入口） | — | `screenshots/index.png` |
| 登录页 | `login.html` | `/login` | 公开 | `screenshots/login.png` |
| 工作台 | `dashboard.html` | `/` | 仅登录 | `screenshots/dashboard.png` |
| Agent 管理 | `agents.html` | `/agents` | `agent:list` | `screenshots/agents.png` |
| Agent 详情 | `agent-detail.html` | `/agents/:id`、`/agents/:id/versions` | `agent:list` | `screenshots/agent-detail.png` |
| 模型管理 | `models.html` | `/models`、`/models/providers` | `model:list` / `provider:list` | `screenshots/models.png` |
| Prompt 管理 | `prompts.html` | `/prompts` | `prompt:list` | `screenshots/prompts.png` |
| 知识库管理 | `knowledge.html` | `/knowledge` | `knowledge:list` | `screenshots/knowledge.png` |
| 知识库详情 | `knowledge-detail.html` | `/knowledge/:id`、`/documents`、`/segments`、`/test` | `knowledge:list` / `knowledge:test` | `screenshots/knowledge-detail.png` |
| 工具管理 | `tools.html` | `/tools` | `tool:list` | `screenshots/tools.png` |
| 对话日志 | `conversations.html` | `/conversations` | 仅登录（后端待实现） | `screenshots/conversations.png` |
| 数据统计 | `analytics.html` | `/analytics`、`/analytics/costs`、`/analytics/evaluation` | 仅登录（后端待实现） | `screenshots/analytics.png` |
| 系统管理 | `system.html` | `/system/users`、`/system/roles`、`/system/permissions` 等 | `user:list` / `role:list` / `permission:list`（其余仅登录） | `screenshots/system.png` |
| 个人资料 / 账户设置 | `profile.html` | `/profile`、`/settings`（页面内 `#settings` 锚点） | 仅登录 | `screenshots/profile.png` |
| 403 无权限 | `403.html` | `/403` | 仅登录 | `screenshots/403.png` |

> 原型以「每个核心业务页面一个文件，表单 / 详情 / 检索测试等以页签或弹窗承载」的方式组织；侧边栏与面包屑链接与 PRD 路由语义一致（如系统管理子菜单通过 `system.html#roles` 直达对应页签）。

---

## 四、设计语言

设计系统定义于 `assets/css/style.css` 的 `:root` 变量：

| 类别 | 变量 / 取值 | 用途 |
|------|-------------|------|
| 品牌蓝 | `--brand #2F6BFF`、`--brand-600 #1F55E0`、`--brand-50 #EDF4FF` | 主按钮、选中态、链接、图表主线 |
| 深海军蓝 | `--sidebar #0B1F3A`、`--sidebar-deep #081627` | 侧边栏；顶部带淡蓝光晕渐变 |
| 天空蓝 | `--sky #38BDF8`、`--sky-50 #E8F8FF` | 次线、能力标签、图表第二序列 |
| 静谧青 | `--teal #12A594`、`--teal-50 #E4F7F4` | 成功 / 运行中 / 正向指标，也用于部分类型与能力标签 |
| 琥珀 | `--amber #C77A0A`、`--amber-50 #FDF4E3` | 警告 / 异常 / 待处理及少量强调性图标（替代红色） |
| 墨色 | `--ink #16233A`、`--ink-2 #44566F`、`--ink-3 #5C6F89`、`--ink-4 #5E7189` | 正文标题与多级辅助文字（`--ink-3` / `--ink-4` 满足 WCAG AA） |
| 中性色 | `--bg #F2F6FC`、`--surface #FFFFFF`、`--line #DFE7F3`、`--line-2 #EEF3FA` | 页面底色、卡片、描边 |
| 字体 | `--font`：Inter / Segoe UI / Microsoft YaHei；`--mono`：JetBrains Mono / Cascadia Code / Consolas | 正文与界面；权限码、版本、模型 ID、延迟等使用等宽字体 |
| 版式 | 侧边栏 240px（≤1080px 折叠为 68px 图标栏）、顶栏 60px、内容区 24–28px 内边距、卡片圆角 14px | PC 端优先，基础响应式 |
| 基础字号 | 14px / 行高 1.5；页标题 22px；卡片标题 15px；统计数值 26px；表格 13px | 信息密度与可读性平衡 |

**视觉约束**

- 卡片以 1px 淡蓝描边为主、弱阴影为辅；仅弹窗、下拉与主按钮使用明显阴影。
- 删除等破坏性操作不使用红色：按钮为中性图标 + 琥珀色 hover，确认弹窗使用琥珀语义图标与中性确认按钮。
- 状态语义统一：`运行中 / 可用 / 已连接 / 已发布 / 满意` 等使用青绿或品牌蓝；`异常 / 限流 / 处理失败 / 不满意` 等使用琥珀；`已停用 / 草稿 / 空` 等使用灰蓝。
- 品牌「辰光」标记为日出光束图形（水平线 + 半圆 + 放射光线），在侧边栏、登录页与总览页复用。
- 无障碍：可见键盘焦点（`:focus-visible`）、语义化标签（`header` / `nav` / `main` / `section` / `table`）、`aria-label`、支持 `prefers-reduced-motion`。

---

## 五、RBAC 权限态演示

每个业务页面右上角提供「角色切换」下拉（原型演示用，不改变真实权限逻辑）：

| 角色视角 | 权限集合 | 页面表现 |
|----------|---------|---------|
| 管理员（admin） | 全部 | 全部菜单、按钮可见（默认视角，与截图一致） |
| 运营人员（operator） | 9 条只读 `:list` 权限 | 侧边栏与列表保留；写操作与专项操作按钮（新建 / 启停 / 编辑 / 删除 / 发布 / 上传 / 重试 / 分配 / 知识库检索测试等）不渲染；顶部显示角色提示条。例外：模型列表的「测试」按钮按 PRD FR-4.4 属于 `model:list`（页面已有），保持可见 |
| 自定义角色（custom · 体验角色 viewer） | 仅 `agent:list`、`model:list`、`prompt:list`（3 条只读） | 可见菜单：工作台、Agent 管理、模型管理、Prompt 管理、对话日志、数据统计，以及「系统管理」下仅需登录的 API 密钥 / 审计日志 / 告警规则 / 系统配置 4 个子项；知识库、工具管理、用户 / 角色 / 权限管理菜单不渲染；停留在无权页面（如 `tools.html`、`knowledge.html`）时原位展示 403 说明（含所需权限码与当前路径），切换回有权限角色后恢复内容与当前角色名；打开 `system.html` 自动落到首个有权限的页签（API 密钥）。该视角对应系统管理中的用户「林晓」与角色「体验角色 viewer」 |

页面级权限通过 `<main data-page-perm="...">` 声明；元素级权限通过 `data-perm="资源:操作"` 声明（无权限时添加 `.hidden` 不渲染），适用范围包括侧边栏菜单、写操作按钮、页签按钮与对应页签面板。系统管理不设整页权限，而是按页签鉴权（用户 / 角色 / 权限管理分别需要 `user:list` / `role:list` / `permission:list`，其余 4 个页签仅需登录）；若当前激活页签（含通过 `#hash` 直达）无权限，会自动回退到同组第一个可见页签。独立 403 页面 `403.html` 固定以「自定义角色」视角演示访问 `/tools`（需要 `tool:list`）的场景：该页不参与会话角色恢复、不提供角色切换，以保证顶栏、侧栏与 403 文案始终一致。

---

## 六、交互清单

| 交互 | 说明 |
|------|------|
| 登录 | Canvas 验证码（点击图片重绘，键盘可操作）；空值校验；验证码错误提示（业务码 10002 语义）；「一键填入」演示账号；提交 loading 与跳转 `dashboard.html`（`operator` 登录时携带 `?role=operator` 进入只读视角）；密码显隐切换 |
| 页面跳转 | 侧边栏、详情页面包屑、列表行名称（Agent / 知识库等提供详情页的模块）、卡片与按钮均为真实链接；系统管理子菜单通过 `#users` / `#roles` / `#permissions` / `#api-keys` / `#audit` / `#alerts` / `#settings` 直达对应页签 |
| 页签 | Agent 详情（概览 / 配置 / 版本历史 / 监控）、模型管理（模型列表 / 供应商管理）、知识库详情（文档 / 分段 / 概览 / 配置 / 检索测试）、数据统计（用量 / 费用 / 效果评估）、系统管理（7 个页签）；支持 hash 激活；无权限的页签（含 hash 直达）不展示并回退到首个可见页签 |
| 二次确认与弹窗 | 删除类操作统一打开确认弹窗（可移除行并弹出 Toast）；用户管理「分配角色」按所点击的用户行回显标题与已绑定角色；角色管理「分配权限」按所点击的角色行回显标题与勾选项（48 条权限码平铺复选：管理员 48 条、运营人员 9 条只读、数据分析组 8 条、内容团队 12 条、体验角色 3 条）；Prompt 草稿行可打开发布弹窗 |
| 搜索过滤 | 各列表搜索框实时过滤表格行并显示「匹配 N 条」；工具栏筛选下拉切换时以 Toast 给出演示反馈 |
| 反馈 | 保存 / 启停 / 测试 / 重试 / 导出 / 复制等操作弹出 Toast（右上角 `role="status"` 区域，约 3 秒自动消失）；角色切换有提示条 |
| 动效 | 仅保留页签、弹窗、下拉、Toast 等响应操作的过渡；不自动播放动画；`prefers-reduced-motion` 下关闭过渡 |

---

## 七、重新生成高清截图

截图使用本机 Microsoft Edge 无头模式生成（视口 1600×1200，2x 缩放 → 3200×2400 PNG；总览页按整页高度 2480 生成 3200×4960）：

```bash
EDGE="/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
UI="docs/design/ui"
for p in login dashboard agents agent-detail models prompts knowledge knowledge-detail tools conversations analytics system profile 403; do
  "$EDGE" --headless=new --disable-gpu --hide-scrollbars --window-size=1600,1200 \
    --force-device-scale-factor=2 --virtual-time-budget=4000 \
    --screenshot="$UI/screenshots/$p.png" "file:///$(pwd)/$UI/$p.html"
done
# 总览页依赖其余截图作为缩略图，最后生成
"$EDGE" --headless=new --disable-gpu --hide-scrollbars --window-size=1600,2480 \
  --force-device-scale-factor=2 --virtual-time-budget=4000 \
  --screenshot="$UI/screenshots/index.png" "file:///$(pwd)/$UI/index.html"
```

---

## 八、与 PRD / 设计文档的对应关系

- 权限码、页面路由、按钮与权限映射、角色默认权限：以 `docs/prd/PROJECT_SPEC_V3.md` §6.3 / §6.4 / 附录 A 为准；原型中的 48 条权限码清单、「分配权限」弹窗选项与 `operator` 的 9 条只读权限均与之对齐。
- 页面结构与交互要求：参考 `docs/design/plans/frontend-plan.md`（403 页面、错误提示）、`auth-plan.md`（登录页）、各业务模块计划书的「UI 设计」章节。
- 设计系统说明：见同目录 [`ChenguangAgentDesign.md`](ChenguangAgentDesign.md)。
- 对话日志、数据统计、API 密钥、审计日志、告警规则、系统配置在 PRD 中为「后端待实现」模块，原型按「仅需登录、不定义权限码」呈现，并以演示数据填充；系统管理中这 4 个仅需登录的页签（API 密钥 / 审计日志 / 告警规则 / 系统配置）对任意登录角色可见，不受 `user:list` 等权限限制。
- PRD 的 `/settings`（账户设置，仅登录）在原型中合并到 `profile.html` 的 `#settings` 区域（修改密码 / 账户设置入口），与 `/system/settings`（系统配置，后端待实现）区分；顶栏用户下拉的「账户设置」指向 `profile.html#settings`。
- 对话日志页为单页主从布局：左侧对话列表行链接使用 `#conv-xxxx` 锚点定位到对应行，右侧「对话详情 · 链路追踪」为选中对话 `#CONV-20261218-0042` 的静态演示数据。
- 无障碍：正文辅助文字 `--ink-3 #5C6F89`（白底 5.13:1，页面底色 4.73:1）、`--ink-4 #5E7189`（白底 5.00:1）与 `.tag-sky` / `.badge-sky` 前景 `#0A6E9C`（在 `--sky-50` 背景上 5.18:1）均满足 WCAG AA ≥ 4.5:1。
