<script setup lang="ts">
import ErrorPage from './ErrorPage.vue'
</script>

<template>
  <ErrorPage
    code="403"
    title="当前角色没有访问权限"
    description="这个页面需要更高的后台角色。请确认账号角色配置，或联系超级管理员调整权限。"
  />
</template>
