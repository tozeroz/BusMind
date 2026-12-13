<!--
  文件：src/views/admin/AdminLoginView.vue
  用途：作为 BusMind 管理端登录页的轻量路由入口。
  存放内容：路由级组件组合以及对应业务模块页面容器的导入代码。
  实现功能：连接 Vue Router 与 auth 模块下的管理员登录页。
-->
<template>
  <AdminLoginPage />
</template>

<script setup>
import AdminLoginPage from '@/modules/auth/components/AdminLoginPage.vue'
</script>
