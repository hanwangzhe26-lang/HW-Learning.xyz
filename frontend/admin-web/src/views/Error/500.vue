<script setup lang="ts">
import ErrorPage from './ErrorPage.vue'
</script>

<template>
  <ErrorPage
    code="500"
    title="服务暂时没有响应"
    description="页面处理遇到问题。可以稍后重试；如果持续出现，请记录页面地址和请求编号，交给技术同学排查。"
  />
</template>
