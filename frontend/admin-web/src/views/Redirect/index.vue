<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

onMounted(() => {
  const path = String(route.params.path || '/dashboard')
  router.replace(path.startsWith('/') ? path : `/${path}`)
})
</script>

<template>
  <div class="redirect-page">正在返回…</div>
</template>

<style scoped>
.redirect-page {
  display: grid;
  min-height: 60vh;
  place-items: center;
  color: #86868b;
  font-size: 13px;
}
</style>
