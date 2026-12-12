<script setup lang="ts">
import { useRouter } from 'vue-router'

defineProps<{
  code: string
  title: string
  description: string
}>()

const router = useRouter()
</script>

<template>
  <div class="error-page">
    <div class="error-page__panel">
      <span class="error-page__code">{{ code }}</span>
      <span class="error-page__eyebrow">Something needs attention</span>
      <h1>{{ title }}</h1>
      <p>{{ description }}</p>
      <div class="error-page__actions">
        <el-button type="primary" @click="router.push('/dashboard')">返回看板</el-button>
        <el-button @click="router.back()">返回上一页</el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.error-page {
  display: grid;
  min-height: calc(100vh - 140px);
  place-items: center;
  padding: 48px;
}

.error-page__panel {
  position: relative;
  max-width: 560px;
  padding: 48px;
  border: 1px solid #d2d2d7;
  border-radius: 20px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(29, 29, 31, 0.04), 0 12px 32px rgba(29, 29, 31, 0.07);
  text-align: center;
}

.error-page__code {
  position: absolute;
  top: 18px;
  right: 24px;
  color: #e8f2ff;
  font-size: 64px;
  font-weight: 800;
  line-height: 1;
}

.error-page__eyebrow {
  color: #0071e3;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.error-page h1 {
  margin-top: 12px;
  color: #1d1d1f;
  font-size: 26px;
}

.error-page p {
  margin-top: 12px;
  color: #6e6e73;
  font-size: 13px;
  line-height: 1.85;
}

.error-page__actions {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: 26px;
}
</style>
