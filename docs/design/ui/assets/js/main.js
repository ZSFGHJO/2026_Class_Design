/* ==========================================================================
   辰光 Agent — UI 原型交互脚本
   纯原生 JavaScript，无外部依赖；所有页面共用。
   功能：图标雪碧注入 / 导航高亮 / 角色切换（RBAC 演示） / 页签 / 弹窗 /
        二次确认 / Toast / 搜索过滤 / 登录页验证码与表单 / 密码显隐
   ========================================================================== */
(function () {
  "use strict";

  /* ---------- 1. 图标雪碧（内联 SVG symbols） ---------- */
  var ICONS = {
    grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    bot: '<rect x="4" y="8" width="16" height="12" rx="3"/><path d="M12 8V5"/><circle cx="12" cy="3.5" r="1.2"/><path d="M9 13h.01M15 13h.01"/><path d="M9 16.5h6"/>',
    layers: '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 13 9 5 9-5"/><path d="m3 17 9 5 9-5"/>',
    prompt: '<path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z"/><path d="M7 8h10M7 12h6"/>',
    book: '<path d="M2 4h6a4 4 0 0 1 4 4v13a3 3 0 0 0-3-3H2Z"/><path d="M22 4h-6a4 4 0 0 0-4 4v13a3 3 0 0 1 3-3h7Z"/>',
    wrench: '<path d="M14.5 6.5a4 4 0 0 0-5.4 5.4L3 18l3 3 6.1-6.1a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.4-.6-.6-2.4Z"/>',
    messages: '<path d="M14 9a2 2 0 0 1-2 2H6l-4 4V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2Z"/><path d="M18 9h2a2 2 0 0 1 2 2v10l-4-4h-4a2 2 0 0 1-2-2v-1"/>',
    chart: '<path d="M3 3v18h18"/><path d="M8 16v-4M13 16V9M18 16V6"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h0a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h0a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
    bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
    'chevron-down': '<path d="m6 9 6 6 6-6"/>',
    'chevron-right': '<path d="m9 6 6 6-6 6"/>',
    'chevron-left': '<path d="m15 6-6 6 6 6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    play: '<path d="m7 4 13 8-13 8Z"/>',
    pause: '<rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/>',
    edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    trash: '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/>',
    upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    filter: '<path d="M22 3H2l8 9.46V19l4 2v-8.54Z"/>',
    more: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
    'eye-off': '<path d="M9.9 4.24A9.1 9.1 0 0 1 12 4c6.5 0 10 8 10 8a18.5 18.5 0 0 1-2.16 3.19"/><path d="M6.61 6.61A18.2 18.2 0 0 0 2 12s3.5 8 10 8a9.7 9.7 0 0 0 5.39-1.61"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><path d="m2 2 20 20"/>',
    'arrow-left': '<path d="M19 12H5"/><path d="m12 19-7-7 7-7"/>',
    'arrow-up-right': '<path d="M7 17 17 7"/><path d="M7 7h10v10"/>',
    'arrow-down-right': '<path d="M7 7l10 10"/><path d="M17 7v10H7"/>',
    external: '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    cpu: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
    zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8Z"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    'check-circle': '<path d="M22 11.1V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
    'alert-triangle': '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/>',
    folder: '<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
    send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/>',
    'shield-check': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18 14 14 0 0 1 0-18Z"/>',
    terminal: '<path d="m4 17 6-6-6-6"/><path d="M12 19h8"/>',
    key: '<circle cx="7.5" cy="15.5" r="4.5"/><path d="m10.7 12.3 8.8-8.8"/><path d="m17 6 3 3"/><path d="m15 8 2 2"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/>',
    scroll: '<path d="M8 21h12a2 2 0 0 0 2-2v-2H10v2a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v3h4"/><path d="M19 17V5a2 2 0 0 0-2-2H4"/><path d="M15 8h-5M15 12h-5"/>',
    sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
    sparkles: '<path d="m12 3-1.9 5.1L5 10l5.1 1.9L12 17l1.9-5.1L19 10l-5.1-1.9Z"/><path d="M19 15v4M17 17h4"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    'log-out': '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    'rotate-ccw': '<path d="M3 12a9 9 0 1 0 2.64-6.36"/><path d="M3 3v6h6"/>',
    sliders2: '<path d="M20 7h-9M14 17H5"/><circle cx="17" cy="17" r="3"/><circle cx="7" cy="7" r="3"/>',
    'trending-up': '<path d="m22 7-8.5 8.5-5-5L2 17"/><path d="M16 7h6v6"/>',
    'trending-down': '<path d="m22 17-8.5-8.5-5 5L2 7"/><path d="M16 17h6v-6"/>',
    'file-text': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/>',
    'msg-circle': '<circle cx="12" cy="12" r="9"/><path d="M8 11h8M8 14h5"/>',
    activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    'more-h': '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
    wifi: '<path d="M5 12.55a11 11 0 0 1 14 0"/><path d="M8.5 16.03a6 6 0 0 1 7 0"/><path d="M12 20h.01"/>',
    database: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.7 4 3 9 3s9-1.3 9-3V5"/><path d="M3 12c0 1.7 4 3 9 3s9-1.3 9-3"/>',
    'file-check': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/><path d="m9 15 2 2 4-4"/>'
  };

  function injectSprite() {
    var parts = ['<svg xmlns="http://www.w3.org/2000/svg" aria-hidden="true" style="position:absolute;width:0;height:0;overflow:hidden">'];
    Object.keys(ICONS).forEach(function (name) {
      parts.push('<symbol id="i-' + name + '" viewBox="0 0 24 24">' + ICONS[name] + "</symbol>");
    });
    parts.push("</svg>");
    var holder = document.createElement("div");
    holder.innerHTML = parts.join("");
    document.body.insertBefore(holder.firstChild, document.body.firstChild);
  }

  /* ---------- 2. 角色与权限（原型演示） ---------- */
  var ROLE_PERMS = {
    admin: null,
    operator: ["user:list", "role:list", "permission:list", "provider:list", "model:list", "prompt:list", "agent:list", "knowledge:list", "tool:list"],
    custom: ["agent:list", "model:list", "prompt:list"]
  };
  var ROLE_META = {
    admin: {
      name: "管理员", sub: "超级管理员", avatar: "管", note: "管理员",
      username: "admin", displayName: "系统管理员", userId: "1", lastLogin: "2026-12-18 14:20",
      bio: "负责辰光 Agent 平台的日常运维、模型配置与权限治理。",
      email: "admin@example.com", roleName: "超级管理员", roleDesc: "内置角色 admin", dept: "平台技术部",
      permCount: "48 条",
      permText: "超级管理员不受权限码限制，始终拥有全部权限；权限集合每次页面刷新后重新拉取。",
      chips: ["agent:list", "agent:create", "knowledge:list", "knowledge:upload", "tool:test"]
    },
    operator: {
      name: "运营人员", sub: "只读角色", avatar: "运", note: "运营人员",
      username: "operator", displayName: "运营专员", userId: "2", lastLogin: "2026-12-18 13:05",
      bio: "负责各业务模块的日常运营与内容巡检（只读视角）。",
      email: "operator@example.com", roleName: "运营人员", roleDesc: "内置角色 operator", dept: "运营支持部",
      permCount: "9 条",
      permText: "只读角色：可查看各业务模块的列表与详情，不包含任何写操作权限。",
      chips: ["user:list", "role:list", "permission:list", "model:list", "agent:list", "knowledge:list", "tool:list"]
    },
    custom: {
      name: "林晓", sub: "自定义角色", avatar: "林", note: "自定义角色",
      username: "linxiao", displayName: "林晓", userId: "7", lastLogin: "2026-12-18 10:08",
      bio: "体验角色演示账号，用于展示 Agent / 模型 / Prompt 的只读视角与菜单隐藏、403 页面效果。",
      email: "linxiao@example.com", roleName: "体验角色", roleDesc: "演示角色 viewer", dept: "数据平台部",
      permCount: "3 条",
      permText: "体验角色（演示视角）：仅授予 Agent / 模型 / Prompt 的查看权限（3 条只读），不具备 knowledge:list 与 tool:list，用于演示菜单隐藏与 403 页面。",
      chips: ["agent:list", "model:list", "prompt:list"]
    }
  };

  /* 角色权限清单：用于「分配权限」弹窗按所选角色回显，与 system.html 角色管理表格的权限数一致 */
  var ROLE_GRANTS = {
    admin: [
      "user:list", "user:create", "user:update", "user:delete",
      "role:list", "role:create", "role:update", "role:delete", "role:assign",
      "permission:list", "permission:create", "permission:update", "permission:delete",
      "provider:list", "provider:create", "provider:update", "provider:delete", "provider:test",
      "model:list", "model:create", "model:update", "model:delete",
      "prompt:list", "prompt:create", "prompt:update", "prompt:delete", "prompt:publish", "prompt:rollback",
      "agent:list", "agent:create", "agent:update", "agent:delete", "agent:status", "agent:publish", "agent:rollback",
      "knowledge:list", "knowledge:create", "knowledge:update", "knowledge:delete", "knowledge:upload", "knowledge:retry", "knowledge:test",
      "tool:list", "tool:create", "tool:update", "tool:delete", "tool:status", "tool:test"
    ],
    operator: ["user:list", "role:list", "permission:list", "provider:list", "model:list", "prompt:list", "agent:list", "knowledge:list", "tool:list"],
    "data-analyst": ["agent:list", "agent:create", "model:list", "model:create", "prompt:list", "prompt:create", "knowledge:list", "tool:list"],
    "content-team": ["prompt:list", "prompt:create", "prompt:update", "prompt:delete", "prompt:publish", "prompt:rollback", "knowledge:list", "knowledge:create", "knowledge:update", "knowledge:delete", "knowledge:upload", "knowledge:retry"],
    viewer: ["agent:list", "model:list", "prompt:list"]
  };

  function currentRole() {
    return document.body.getAttribute("data-role") || "admin";
  }

  function hasPerm(code) {
    if (!code) return true;
    var role = currentRole();
    if (role === "admin") return true;
    var list = ROLE_PERMS[role] || [];
    return code.split(",").some(function (c) { return list.indexOf(c.trim()) !== -1; });
  }

  /* 启动时从 URL ?role= 或 sessionStorage 恢复角色视角（登录 operator 时使用）
     data-role-restore="none" 的页面（如 403.html 固定演示页）不参与角色恢复 */
  function initRoleFromQuery() {
    try {
      if (document.body.getAttribute("data-role-restore") === "none") return;
      var role = typeof URLSearchParams !== "undefined" ? new URLSearchParams(location.search).get("role") : null;
      if (role && ROLE_META[role]) {
        document.body.setAttribute("data-role", role);
        try { sessionStorage.setItem("cg_role", role); } catch (e1) {}
        return;
      }
      var saved = null;
      try { saved = sessionStorage.getItem("cg_role"); } catch (e2) {}
      if (saved && ROLE_META[saved]) document.body.setAttribute("data-role", saved);
    } catch (e) {}
  }

  var savedPageHTML = null;

  function deniedHTML(perm) {
    var path = "/" + (location.pathname.split("/").pop() || "").replace(/\.html$/, "").replace(/^$/, "");
    return (
      '<div class="denied-inline"><div class="denied-card">' +
      '<div class="denied-code">403 · 无权限访问</div>' +
      "<h1>您没有权限访问此页面</h1>" +
      "<p>当前登录账号的生效权限集合中不包含该页面所需权限码，页面内容与业务数据均不会加载。</p>" +
      '<span class="denied-path"><span class="mono">' + (perm || "-") + "</span><span class=\"dot-sep\"></span><span class=\"mono\">" + path + "</span></span>" +
      '<div><a class="btn btn-primary" href="dashboard.html"><svg class="icon"><use href="#i-grid"/></svg>返回工作台</a></div>' +
      "</div></div>"
    );
  }

  function setAll(sel, text) {
    var nodes = document.querySelectorAll(sel);
    for (var n = 0; n < nodes.length; n++) nodes[n].textContent = text;
  }

  function setVal(sel, val) {
    var el = document.querySelector(sel);
    if (el) el.value = val == null ? "" : val;
  }

  function applyProfileMeta(meta) {
    setAll("[data-user-name]", meta.name);
    setAll("[data-user-sub]", meta.sub);
    setAll("[data-user-avatar]", meta.avatar);
    setAll("[data-role-note-name]", meta.note);
    setAll("[data-user-email]", meta.email);
    setAll("[data-profile-role-name]", meta.roleName);
    setAll("[data-profile-role-desc]", meta.roleDesc);
    setAll("[data-profile-dept]", meta.dept);
    setAll("[data-profile-perm-count]", meta.permCount);
    setAll("[data-profile-perm-text]", meta.permText);
    setAll("[data-profile-user-id]", meta.userId);
    setAll("[data-profile-last-login]", meta.lastLogin);
    // 个人资料页「基本信息」表单与展示信息保持一致
    setVal("[data-profile-username]", meta.username);
    setVal("[data-profile-email-input]", meta.email);
    setVal("[data-profile-name-input]", meta.displayName);
    setVal("[data-profile-dept-input]", meta.dept);
    setVal("[data-profile-bio-input]", meta.bio);
    var chips = document.querySelector("[data-profile-chips]");
    if (chips) {
      chips.innerHTML = "";
      (meta.chips || []).forEach(function (c) {
        var s = document.createElement("span");
        s.className = "code-chip";
        s.textContent = c;
        chips.appendChild(s);
      });
    }
  }

  /* 当前激活页签若因权限被隐藏，回退到同组第一个可见页签 */
  function ensureVisibleTab() {
    var scopes = document.querySelectorAll("[data-tab-scope]");
    for (var i = 0; i < scopes.length; i++) {
      var scope = scopes[i];
      var active = scope.querySelector("[data-tab-panel].active");
      if (active && active.classList.contains("hidden")) {
        activateTab(active.getAttribute("data-tab-panel"), scope);
        var now = scope.querySelector("[data-tab-panel].active");
        if (now) {
          var newName = now.getAttribute("data-tab-panel");
          var hashName = (location.hash || "").replace("#", "");
          if (hashName && hashName !== newName && scope.querySelector('[data-tab-panel="' + hashName + '"]')) {
            try { history.replaceState(null, "", "#" + newName); } catch (e) {}
          }
        }
        if (document.body.getAttribute("data-page") === "system") initNav();
      }
    }
  }

  function applyRole() {
    var role = currentRole();
    var meta = ROLE_META[role] || ROLE_META.admin;

    // 页面级权限（data-page-perm）：无权限时原位展示 403，不加载受保护内容
    var main = document.querySelector("[data-page-perm]");
    if (main) {
      var perm = main.getAttribute("data-page-perm");
      if (!hasPerm(perm)) {
        if (savedPageHTML === null) savedPageHTML = main.innerHTML;
        main.innerHTML = deniedHTML(perm);
      } else if (savedPageHTML !== null) {
        main.innerHTML = savedPageHTML;
        savedPageHTML = null;
      }
    }

    // 元素级权限（data-perm）：无权限不渲染（含页签按钮与面板、侧栏菜单）
    var nodes = document.querySelectorAll("[data-perm]");
    for (var i = 0; i < nodes.length; i++) {
      var code = nodes[i].getAttribute("data-perm");
      nodes[i].classList.toggle("hidden", !hasPerm(code));
    }

    // 角色信息在页面内容恢复之后写入，避免恢复出的旧 HTML 覆盖当前角色名 / 角色提示条
    applyProfileMeta(meta);

    // 若当前激活页签无权限，回退到同组第一个可见页签
    ensureVisibleTab();
  }

  /* ---------- 3. 导航高亮 ---------- */
  function initNav() {
    var page = document.body.getAttribute("data-page");
    if (!page) return;
    var items = document.querySelectorAll(".nav-item[data-nav], .subnav a[data-nav]");
    Array.prototype.forEach.call(items, function (a) { a.classList.remove("active"); });

    var parent = document.querySelector('.nav-item[data-nav="' + page + '"]');
    if (parent) parent.classList.add("active");

    if (page === "system") {
      var activePanel = document.querySelector("[data-tab-panel].active");
      var key = activePanel ? activePanel.getAttribute("data-tab-panel") : (location.hash || "#users").replace("#", "");
      var sub = document.querySelector('.subnav a[data-nav="system-' + key + '"]');
      if (sub) sub.classList.add("active");
    }
  }

  /* ---------- 4. Toast ---------- */
  function toast(msg, type) {
    var wrap = document.getElementById("toastWrap");
    if (!wrap) {
      wrap = document.createElement("div");
      wrap.id = "toastWrap";
      wrap.className = "toast-wrap";
      wrap.setAttribute("role", "status");
      wrap.setAttribute("aria-live", "polite");
      document.body.appendChild(wrap);
    }
    var el = document.createElement("div");
    el.className = "toast" + (type ? " " + type : "");
    var ico = type === "warn" ? "alert-triangle" : type === "success" ? "check-circle" : "info";
    el.innerHTML = '<svg class="icon"><use href="#i-' + ico + '"/></svg><span>' + msg + "</span>";
    wrap.appendChild(el);
    setTimeout(function () {
      el.classList.add("out");
      setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 220);
    }, 3000);
  }

  /* ---------- 5. 弹窗与二次确认 ---------- */
  var lastFocused = null;

  function closeModal(el) {
    if (!el) return;
    el.classList.remove("open");
    el.setAttribute("aria-hidden", "true");
    if (lastFocused && typeof lastFocused.focus === "function") {
      try { lastFocused.focus(); } catch (e) {}
    }
    lastFocused = null;
  }

  function openModal(el) {
    if (!el) return;
    lastFocused = document.activeElement;
    el.classList.add("open");
    el.setAttribute("aria-hidden", "false");
    var focusable = el.querySelector("input, select, textarea, button.btn-primary");
    if (focusable) setTimeout(function () { focusable.focus(); }, 30);
  }

  /* 按被点击的行回显弹窗内容：分配角色（用户行）、分配权限（角色行） */
  function prepareModal(opener, modal) {
    if (!modal) return;
    if (modal.id === "assignRoleModal") {
      var user = opener.getAttribute("data-user");
      var roles = (opener.getAttribute("data-roles") || "").split(",");
      var title = modal.querySelector(".modal-title");
      if (user && title) title.textContent = "分配角色 · " + user;
      var inputs = modal.querySelectorAll(".modal-body input[type=checkbox]");
      for (var i = 0; i < inputs.length; i++) {
        inputs[i].checked = roles.indexOf(inputs[i].getAttribute("data-role-code")) !== -1;
      }
    } else if (modal.id === "permModal") {
      var roleKey = opener.getAttribute("data-role-key") || "operator";
      var roleName = opener.getAttribute("data-role-name") || "运营人员";
      var title2 = modal.querySelector(".modal-title");
      if (title2) title2.textContent = "分配权限 · " + roleName;
      var granted = ROLE_GRANTS[roleKey] || [];
      var boxes = modal.querySelectorAll(".perm-grid input[type=checkbox]");
      for (var j = 0; j < boxes.length; j++) {
        var codeNode = boxes[j].parentNode.querySelector("code");
        var c = boxes[j].getAttribute("data-code") || (codeNode ? codeNode.textContent.trim() : "");
        boxes[j].setAttribute("data-code", c);
        boxes[j].checked = roleKey === "admin" ? true : granted.indexOf(c) !== -1;
      }
    }
  }

  function ensureConfirmModal() {
    if (document.getElementById("cgConfirmModal")) return document.getElementById("cgConfirmModal");
    var div = document.createElement("div");
    div.className = "modal-backdrop";
    div.id = "cgConfirmModal";
    div.setAttribute("aria-hidden", "true");
    div.innerHTML =
      '<div class="modal" role="dialog" aria-modal="true" aria-labelledby="cgConfirmTitle">' +
      '<div class="modal-head">' +
      '<span class="modal-icon" data-confirm-icon><svg class="icon"><use href="#i-alert-triangle"/></svg></span>' +
      '<h2 class="modal-title" id="cgConfirmTitle">确认操作</h2>' +
      '<button class="modal-close" data-modal-close type="button" aria-label="关闭"><svg class="icon"><use href="#i-x"/></svg></button>' +
      "</div>" +
      '<div class="modal-body"><p data-confirm-msg></p></div>' +
      '<div class="modal-foot">' +
      '<button class="btn btn-outline" data-modal-close type="button">取消</button>' +
      '<button class="btn btn-primary" data-confirm-ok type="button">确认</button>' +
      "</div></div>";
    document.body.appendChild(div);
    return div;
  }

  var confirmAction = null;

  function bindConfirm() {
    document.addEventListener("click", function (e) {
      var trigger = e.target.closest("[data-confirm]");
      if (trigger) {
        e.preventDefault();
        var modal = ensureConfirmModal();
        var title = trigger.getAttribute("data-confirm-title") || "确认操作";
        var msg = trigger.getAttribute("data-confirm-msg") || "该操作提交后将立即生效，确认继续吗？";
        var okText = trigger.getAttribute("data-confirm-ok") || "确认";
        var doneMsg = trigger.getAttribute("data-confirm-done") || "操作已完成（原型演示）";
        var rowSel = trigger.getAttribute("data-confirm-remove");
        var targetRow = rowSel ? trigger.closest("tr") : null;
        modal.querySelector(".modal-title").textContent = title;
        modal.querySelector("[data-confirm-msg]").textContent = msg;
        var okBtn = modal.querySelector("[data-confirm-ok]");
        okBtn.textContent = okText;
        okBtn.className = "btn " + (trigger.getAttribute("data-confirm-tone") === "warn" ? "btn-danger-soft" : "btn-primary");
        confirmAction = function () {
          if (targetRow && targetRow.parentNode) {
            targetRow.style.transition = "opacity .18s ease";
            targetRow.style.opacity = "0";
            setTimeout(function () { if (targetRow.parentNode) targetRow.parentNode.removeChild(targetRow); }, 180);
          }
          toast(doneMsg, trigger.getAttribute("data-confirm-tone") === "warn" ? "warn" : "success");
        };
        openModal(modal);
        return;
      }

      var opener = e.target.closest("[data-modal-open]");
      if (opener) {
        e.preventDefault();
        var targetModal = document.querySelector(opener.getAttribute("data-modal-open"));
        prepareModal(opener, targetModal);
        openModal(targetModal);
        return;
      }
      var closer = e.target.closest("[data-modal-close]");
      if (closer) {
        e.preventDefault();
        closeModal(closer.closest(".modal-backdrop"));
        return;
      }
      if (e.target.classList && e.target.classList.contains("modal-backdrop")) {
        closeModal(e.target);
        return;
      }
      var ok = e.target.closest("[data-confirm-ok]");
      if (ok) {
        closeModal(ok.closest(".modal-backdrop"));
        if (typeof confirmAction === "function") {
          var fn = confirmAction;
          confirmAction = null;
          fn();
        }
      }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        var opened = document.querySelector(".modal-backdrop.open");
        if (opened) closeModal(opened);
        var menu = document.querySelector(".user-menu.open");
        if (menu) {
          menu.classList.remove("open");
          var mt = menu.querySelector("[data-dropdown-toggle]");
          if (mt) mt.setAttribute("aria-expanded", "false");
        }
      }
    });
  }

  /* ---------- 6. 页签 ---------- */
  function activateTab(name, scope) {
    scope = scope || document;
    var panel = scope.querySelector('[data-tab-panel="' + name + '"]');
    if (!panel) return;
    var tabEl = scope.querySelector('.tab[data-tab-target="' + name + '"]');
    var allowed = !panel.classList.contains("hidden") && !(tabEl && tabEl.classList.contains("hidden"));
    if (!allowed) {
      // 该页签无权限（含通过 hash 直达）：回退到同组第一个可见页签
      var allTabs = scope.querySelectorAll(".tab[data-tab-target]");
      var pick = null;
      for (var i = 0; i < allTabs.length; i++) {
        var nm = allTabs[i].getAttribute("data-tab-target");
        var p = scope.querySelector('[data-tab-panel="' + nm + '"]');
        if (!allTabs[i].classList.contains("hidden") && p && !p.classList.contains("hidden")) {
          pick = nm;
          break;
        }
      }
      if (!pick) return;
      name = pick;
    }
    var tabs = scope.querySelectorAll("[data-tab-target]");
    var panels = scope.querySelectorAll("[data-tab-panel]");
    Array.prototype.forEach.call(tabs, function (t) {
      if (t.classList.contains("tab")) t.classList.toggle("active", t.getAttribute("data-tab-target") === name);
    });
    Array.prototype.forEach.call(panels, function (p) {
      p.classList.toggle("active", p.getAttribute("data-tab-panel") === name);
    });
  }

  function initTabs() {
    // 按 hash 激活页签（如 system.html#roles）
    var hash = (location.hash || "").replace("#", "");
    if (hash) {
      var panel = document.querySelector('[data-tab-panel="' + hash + '"]');
      if (panel) {
        var scope = panel.closest("[data-tab-scope]") || document;
        activateTab(hash, scope);
      }
    }
    window.addEventListener("hashchange", function () {
      var h = (location.hash || "").replace("#", "");
      var p = document.querySelector('[data-tab-panel="' + h + '"]');
      if (p) {
        var scope = p.closest("[data-tab-scope]") || document;
        activateTab(h, scope);
        // 无权限页签被回退后，同步修正地址栏 hash，避免保留被拒绝的页签名
        var act = scope.querySelector("[data-tab-panel].active");
        if (act && act.getAttribute("data-tab-panel") !== h) {
          try { history.replaceState(null, "", "#" + act.getAttribute("data-tab-panel")); } catch (e) {}
        }
      }
      if (document.body.getAttribute("data-page") === "system") initNav();
    });
  }

  /* ---------- 7. 搜索过滤 ---------- */
  function initFilters() {
    document.addEventListener("input", function (e) {
      var input = e.target.closest("[data-filter]");
      if (!input) return;
      var sel = input.getAttribute("data-filter");
      var table = document.querySelector(sel);
      if (!table) return;
      var q = input.value.trim().toLowerCase();
      var rows = table.querySelectorAll("tbody tr");
      var visible = 0;
      Array.prototype.forEach.call(rows, function (tr) {
        var text = tr.textContent.toLowerCase();
        var show = !q || text.indexOf(q) !== -1;
        tr.style.display = show ? "" : "none";
        if (show) visible++;
      });
      var counter = document.querySelector('[data-filter-count="' + sel + '"]');
      if (counter) counter.textContent = input.value.trim() ? "匹配 " + visible + " 条" : "";
    });
  }

  /* ---------- 8. 下拉菜单 / 密码显隐 / 复制 ---------- */
  function initMisc() {
    document.addEventListener("click", function (e) {
      var toggle = e.target.closest("[data-dropdown-toggle]");
      if (toggle) {
        var menu = toggle.closest(".user-menu") || toggle.parentNode;
        var isOpen = menu.classList.toggle("open");
        toggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
        return;
      }
      if (!e.target.closest(".user-menu")) {
        var opened = document.querySelector(".user-menu.open");
        if (opened) {
          opened.classList.remove("open");
          var opToggle = opened.querySelector("[data-dropdown-toggle]");
          if (opToggle) opToggle.setAttribute("aria-expanded", "false");
        }
      }

      // 退出登录：清除角色视角缓存（链接继续跳转 login.html）
      var logout = e.target.closest('a[href="login.html"]');
      if (logout) {
        try { sessionStorage.removeItem("cg_role"); } catch (errLogout) {}
      }

      var pw = e.target.closest("[data-toggle-pw]");
      if (pw) {
        var input = document.querySelector(pw.getAttribute("data-toggle-pw"));
        if (input) {
          var show = input.type === "password";
          input.type = show ? "text" : "password";
          pw.innerHTML = '<svg class="icon"><use href="#i-' + (show ? "eye-off" : "eye") + '"/></svg>';
          pw.setAttribute("aria-label", show ? "隐藏密码" : "显示密码");
        }
        return;
      }

      var copy = e.target.closest("[data-copy]");
      if (copy) {
        var text = copy.getAttribute("data-copy");
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).catch(function () {});
        }
        toast("已复制 " + text, "success");
        return;
      }

      // 演示用 Toast 触发器
      var demoToast = e.target.closest("[data-demo-toast]");
      if (demoToast) {
        if (demoToast.tagName === "A") e.preventDefault();
        toast(demoToast.getAttribute("data-demo-toast"), "success");
        return;
      }

      // 页签
      var tab = e.target.closest("[data-tab-target]");
      if (tab) {
        var name = tab.getAttribute("data-tab-target");
        var targetPanel = document.querySelector('[data-tab-panel="' + name + '"]');
        var scope = tab.closest("[data-tab-scope]") || (targetPanel && targetPanel.closest("[data-tab-scope]")) || document;
        activateTab(name, scope);
        if (document.body.getAttribute("data-page") === "system" && tab.classList.contains("tab")) {
          var act = scope.querySelector("[data-tab-panel].active");
          if (act) {
            try { history.replaceState(null, "", "#" + act.getAttribute("data-tab-panel")); } catch (err) {}
          }
          initNav();
        }
      }
    });

    // 列表工具栏筛选下拉：原型演示，给出可见反馈
    document.addEventListener("change", function (e) {
      var sel = e.target.closest(".toolbar select");
      if (sel && sel.options[sel.selectedIndex]) {
        toast("已按「" + sel.options[sel.selectedIndex].text + "」筛选（原型演示）", "success");
      }
    });
  }

  /* ---------- 9. 角色切换 ---------- */
  function initRoleSwitch() {
    var sel = document.getElementById("roleSwitch");
    if (!sel) return;
    sel.value = currentRole();
    sel.addEventListener("change", function () {
      document.body.setAttribute("data-role", sel.value);
      try { sessionStorage.setItem("cg_role", sel.value); } catch (e) {}
      applyRole();
      var meta = ROLE_META[sel.value] || ROLE_META.admin;
      if (sel.value === "admin") {
        toast("已切换为管理员视角：全部菜单与操作可见", "success");
      } else {
        toast("已切换为" + meta.note + "视角：无权限的菜单与写操作已隐藏", "warn");
      }
    });
  }

  /* ---------- 10. 登录页 ---------- */
  function initLogin() {
    var form = document.getElementById("loginForm");
    if (!form) return;

    // 进入登录页即清除上次角色视角缓存；登录成功后按账号重新设定
    try { sessionStorage.removeItem("cg_role"); } catch (e) {}

    var captchaCode = "";
    var canvas = document.getElementById("captchaCanvas");
    var errBox = document.getElementById("loginError");
    var errText = document.getElementById("loginErrorText");
    var btn = document.getElementById("loginBtn");
    var username = document.getElementById("loginUsername");
    var password = document.getElementById("loginPassword");
    var captchaInput = document.getElementById("loginCaptcha");

    function randCode() {
      var chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
      var out = "";
      for (var i = 0; i < 4; i++) out += chars.charAt(Math.floor(Math.random() * chars.length));
      return out;
    }

    function drawCaptcha() {
      if (!canvas) return;
      captchaCode = randCode();
      var ctx = canvas.getContext("2d");
      var w = canvas.width, h = canvas.height;
      var grad = ctx.createLinearGradient(0, 0, w, h);
      grad.addColorStop(0, "#EAF2FF");
      grad.addColorStop(1, "#D8EEFF");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);
      // 干扰线
      for (var l = 0; l < 4; l++) {
        ctx.strokeStyle = l % 2 ? "rgba(47,107,255,.28)" : "rgba(56,189,248,.36)";
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.moveTo(Math.random() * w, Math.random() * h);
        ctx.bezierCurveTo(Math.random() * w, Math.random() * h, Math.random() * w, Math.random() * h, Math.random() * w, Math.random() * h);
        ctx.stroke();
      }
      // 字符
      var colors = ["#1F55E0", "#0B7FB3", "#1A46BD", "#0E7C98"];
      for (var c = 0; c < captchaCode.length; c++) {
        ctx.save();
        var x = 16 + c * 26;
        var y = 30 + (Math.random() * 4 - 2);
        ctx.translate(x, y);
        ctx.rotate((Math.random() - 0.5) * 0.42);
        ctx.font = "700 23px Consolas, monospace";
        ctx.fillStyle = colors[c % colors.length];
        ctx.fillText(captchaCode.charAt(c), 0, 0);
        ctx.restore();
      }
      // 噪点
      for (var d = 0; d < 26; d++) {
        ctx.fillStyle = "rgba(47,107,255,.22)";
        ctx.fillRect(Math.random() * w, Math.random() * h, 1.6, 1.6);
      }
    }

    function showError(msg, ok) {
      if (!errBox) return;
      errBox.classList.add("show");
      errBox.classList.toggle("success", !!ok);
      if (errText) errText.textContent = msg;
      var ico = errBox.querySelector("use");
      if (ico) ico.setAttribute("href", ok ? "#i-check-circle" : "#i-alert-triangle");
    }
    function hideError() {
      if (errBox) errBox.classList.remove("show", "success");
    }

    drawCaptcha();
    var box = document.getElementById("captchaBox");
    if (box) box.addEventListener("click", function () {
      drawCaptcha();
      if (captchaInput) captchaInput.value = "";
      toast("验证码已刷新", "success");
    });

    var fillBtn = document.getElementById("fillDemo");
    if (fillBtn) fillBtn.addEventListener("click", function () {
      username.value = "admin";
      password.value = "123456";
      if (captchaInput) captchaInput.value = captchaCode;
      hideError();
      showError("已填入演示账号 admin / 123456，点击「登录」进入工作台。", true);
      username.focus();
    });

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var u = username.value.trim();
      var p = password.value;
      var c = captchaInput.value.trim();
      if (!u) { showError("请输入用户名"); username.focus(); return; }
      if (!p) { showError("请输入密码"); password.focus(); return; }
      if (!c) { showError("请输入验证码"); captchaInput.focus(); return; }
      if (c.toUpperCase() !== captchaCode) {
        showError("验证码错误（业务码 10002），请点击验证码图片刷新后重试。");
        drawCaptcha();
        captchaInput.value = "";
        return;
      }
      hideError();
      var isOperator = u === "operator";
      var targetRole = isOperator ? "operator" : "admin";
      try { sessionStorage.setItem("cg_role", targetRole); } catch (errRole) {}
      btn.disabled = true;
      btn.innerHTML = "登录中…";
      setTimeout(function () {
        btn.innerHTML = "登录成功，正在进入…";
        setTimeout(function () {
          window.location.href = isOperator ? "dashboard.html?role=operator" : "dashboard.html";
        }, 500);
      }, 650);
    });
  }

  /* ---------- 11. 启动 ---------- */
  function boot() {
    injectSprite();
    initRoleFromQuery();
    initRoleSwitch();
    initTabs();
    initNav();
    bindConfirm();
    initFilters();
    initMisc();
    initLogin();
    applyRole();
    Array.prototype.forEach.call(document.querySelectorAll("[data-dropdown-toggle]"), function (b) {
      b.setAttribute("aria-expanded", "false");
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  // 暴露少量调试/演示接口
  window.CG = { toast: toast, hasPerm: hasPerm, openModal: openModal };
})();
