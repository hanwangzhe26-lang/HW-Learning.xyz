<script setup lang="ts">
import { NButton, NIcon } from 'naive-ui'
import { BookOutline, RefreshOutline } from '@vicons/ionicons5'

withDefaults(
  defineProps<{
    title?: string
    description?: string
    actionLabel?: string
    variant?: 'empty' | 'error'
  }>(),
  {
    title: '这里还没有内容',
    description: '换个条件试试，或者稍后再来看看。',
    variant: 'empty'
  }
)

defineEmits<{ action: [] }>()
</script>

<template>
  <div class="state-panel" :class="`state-panel--${variant}`">
    <span class="state-panel__icon" aria-hidden="true">
      <n-icon :component="variant === 'error' ? RefreshOutline : BookOutline" :size="24" />
    </span>
    <h3>{{ title }}</h3>
    <p>{{ description }}</p>
    <n-button v-if="actionLabel" secondary type="primary" @click="$emit('action')">
      {{ actionLabel }}
    </n-button>
  </div>
</template>

<style scoped>
.state-panel {
  display: flex;
  min-height: 260px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 24px;
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-lg);
  background: var(--surface-muted);
  text-align: center;
}

.state-panel__icon {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  border-radius: 16px;
  background: var(--brand-100);
  color: var(--brand-600);
}

.state-panel--error .state-panel__icon {
  background: #fbeeea;
  color: var(--accent-600);
}

.state-panel h3 {
  margin-top: 16px;
  font-size: 17px;
}

.state-panel p {
  max-width: 380px;
  margin-top: 8px;
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.75;
}

.state-panel :deep(.n-button) {
  margin-top: 18px;
}
</style>
