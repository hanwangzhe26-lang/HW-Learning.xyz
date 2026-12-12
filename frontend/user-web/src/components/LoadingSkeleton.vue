<script setup lang="ts">
withDefaults(defineProps<{ rows?: number; height?: string }>(), {
  rows: 3,
  height: '100%'
})
</script>

<template>
  <div class="skeleton-grid" :style="{ height }" aria-hidden="true">
    <div v-for="row in rows" :key="row" class="skeleton-card">
      <div class="skeleton-block skeleton-card__cover"></div>
      <div class="skeleton-card__body">
        <div class="skeleton-block skeleton-card__tag"></div>
        <div class="skeleton-block skeleton-card__title"></div>
        <div class="skeleton-block skeleton-card__line"></div>
        <div class="skeleton-block skeleton-card__line skeleton-card__line--short"></div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.skeleton-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}

.skeleton-card {
  overflow: hidden;
  padding: 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.skeleton-card__cover {
  aspect-ratio: 16 / 10;
  border-radius: var(--radius-md);
}

.skeleton-card__body {
  padding: 16px 8px 8px;
}

.skeleton-block {
  background: linear-gradient(90deg, #f5f5f7 25%, #f5f5f7 37%, #f5f5f7 63%);
  background-size: 400% 100%;
  border-radius: 999px;
  animation: skeleton-shimmer 1.5s ease infinite;
}

.skeleton-card__tag {
  width: 74px;
  height: 18px;
}

.skeleton-card__title {
  width: 78%;
  height: 20px;
  margin-top: 14px;
}

.skeleton-card__line {
  width: 100%;
  height: 12px;
  margin-top: 12px;
}

.skeleton-card__line--short {
  width: 62%;
}

@keyframes skeleton-shimmer {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0 50%;
  }
}
</style>
