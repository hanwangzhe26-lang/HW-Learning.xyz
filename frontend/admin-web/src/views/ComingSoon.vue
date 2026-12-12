<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const title = computed(() => (route.meta.title as string) || '功能模块')
</script>

<template>
  <div class="coming-soon">
    <div class="coming-soon__card">
      <span class="coming-soon__eyebrow">Module in progress</span>
      <h1>{{ title }}</h1>
      <p>该模块正在接入真实接口，稍后会替换为完整的列表、筛选与操作界面。</p>
      <el-tag type="success" effect="plain">接口已对齐 /api/v1</el-tag>
    </div>
  </div>
</template>

<style scoped>
.coming-soon {
  padding: 24px;
}

.coming-soon__card {
  padding: 48px;
  border: 1px dashed #c7c7cc;
  border-radius: 16px;
  background: #fff;
  text-align: center;
}

.coming-soon__eyebrow {
  color: #0071e3;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.coming-soon h1 {
  margin-top: 12px;
  color: #1d1d1f;
  font-size: 26px;
}

.coming-soon p {
  margin: 10px auto 18px;
  max-width: 420px;
  color: #6e6e73;
  font-size: 13px;
  line-height: 1.8;
}
</style>
