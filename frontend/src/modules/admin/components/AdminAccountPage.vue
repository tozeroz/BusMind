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
        <p class="page-head__sub">管理员账号、角色与审计能力预留；当前版本未接入接口。</p>
      </div>
      <div class="page-head__actions">
        <span class="source-badge"><i class="source-dot"></i>预留页面</span>
      </div>
    </header>

    <section class="card account-card">
      <header class="card__head">
        <p class="label">账号管理 / ACCOUNT</p>
        <span class="mono">NOT CONNECTED</span>
      </header>
      <div class="card__body account-body">
        <h2 class="h2">暂未开放</h2>
        <p class="lede">
          本版本只提供线路、站点、车辆与客流数据的运维视图。账号管理不在本轮接口范围内，
          因此该页仅作占位，不提供任何写操作。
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
  </section>
</template>

<style scoped>
.account-card {
  margin-top: 22px;
  max-width: 760px;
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
