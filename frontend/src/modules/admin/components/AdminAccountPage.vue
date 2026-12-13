<!--
  文件：src/modules/admin/components/AdminAccountPage.vue
  用途：管理端「账号管理（预留）」占位页。
  存放内容：预留说明与后续能力清单。
  实现功能：保持导航完整，同时明确当前版本未接入账号管理接口。
-->
<template>
  <section class="admin-page account-page">
    <header class="page-head">
      <div>
        <h1 class="page-head__title">账号管理</h1>
        <p class="page-head__sub">用户服务只提供自助接口（注册、登录、个人资料），没有账号列表与角色管理接口。</p>
      </div>
      <div class="page-head__actions">
        <span class="source-badge"><i class="source-dot"></i>预留页面</span>
      </div>
    </header>

    <div class="account-layout">
      <section class="card account-card">
        <header class="card__head">
          <p class="label">账号管理 / ACCOUNT</p>
          <span class="mono">NOT CONNECTED</span>
        </header>
        <div class="card__body account-body">
          <h2 class="h2">暂未开放</h2>
          <p class="lede">
            这一页没有内容，不是因为库里没有账号数据，而是后端没有提供管理账号的接口：
            用户服务只开放 <code>/users/me</code> 这类自助路径，缺少账号列表、角色修改与状态禁用接口。
          </p>
          <p class="lede">
            因此该页只作占位，不提供任何写操作；线路、车辆、客流三个页面读取的都是已有接口。
          </p>
          <hr class="rule" />
          <p class="label">后续能力 / ROADMAP</p>
          <ul class="bullet-list">
            <li>管理员账号列表与状态管理</li>
            <li>角色权限与菜单可见性配置</li>
            <li>线路 / 站点 / 车辆写操作审计记录</li>
            <li>LTA 刷新任务的手动触发记录</li>
          </ul>
        </div>
      </section>

      <aside class="account-scope">
        <p class="label">当前能力 / AVAILABLE</p>
        <ul class="scope-list">
          <li><span>线路与站点维护</span><em>已开放</em></li>
          <li><span>车辆状态与到站</span><em>已开放</em></li>
          <li><span>客流与预测查询</span><em>已开放</em></li>
          <li class="is-off"><span>管理员账号与角色</span><em>未开放</em></li>
        </ul>
        <p class="scope-note">账号管理涉及权限模型，需要后端先提供账号列表与角色接口后再接入。</p>
      </aside>
    </div>
  </section>
</template>

<style scoped>
.account-layout {
  display: grid;
  grid-template-columns: minmax(0, 720px) 352px;
  gap: 40px;
  align-items: start;
  margin-top: 22px;
}

.account-card {
  margin-top: 0;
}

.account-scope .label {
  padding-bottom: 12px;
  border-bottom: 1px solid var(--line);
}

.scope-list {
  margin-top: 8px;
}

.scope-list li {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 0;
  border-bottom: 1px solid var(--line-soft);
  font-size: 11.5px;
  color: var(--ink);
}

.scope-list li em {
  flex: 0 0 auto;
  font-style: normal;
  font-size: 9.5px;
  color: #3a3a3d;
}

.scope-list li.is-off {
  color: var(--muted);
}

.scope-list li.is-off em {
  color: var(--muted-2);
}

.scope-note {
  margin-top: 16px;
  font-size: 10.5px;
  line-height: 1.7;
  color: var(--muted);
}

@media (max-width: 1180px) {
  .account-layout {
    grid-template-columns: minmax(0, 1fr);
    gap: 28px;
  }
}

.account-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 28px 24px 32px;
}

.account-body .lede {
  max-width: 620px;
}

.account-body .bullet-list {
  font-size: 12px;
}
</style>
