<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NIcon } from 'naive-ui'
import { ArrowBackOutline, CompassOutline, HomeOutline, RefreshOutline } from '@vicons/ionicons5'

const props = withDefaults(defineProps<{ code?: string }>(), { code: '404' })
const router = useRouter()

const content = computed(() => {
  switch (props.code) {
    case '403':
      return {
        title: '这个页面暂时不向你开放',
        description: '当前账号没有访问该页面的权限。如果你是管理员，请确认角色配置；如果是学员，请返回课程继续学习。',
        icon: RefreshOutline
      }
    case '500':
      return {
        title: '服务暂时开小差',
        description: '页面处理遇到问题。可以稍后重试；如果持续出现，请把页面地址和请求编号反馈给运营人员。',
        icon: RefreshOutline
      }
    default:
      return {
        title: '没有找到这个页面',
        description: '链接可能已经失效，或者课程已经调整。回到首页或课程广场继续看看。',
        icon: CompassOutline
      }
  }
})
</script>

<template>
  <div class="error-page">
    <div class="error-page__panel">
      <span class="error-page__code numeric">{{ code }}</span>
      <span class="error-page__icon">
        <n-icon :component="content.icon" :size="26" />
      </span>
      <h1>{{ content.title }}</h1>
      <p>{{ content.description }}</p>
      <div class="error-page__actions">
        <n-button type="primary" size="large" @click="router.push('/')">
          <template #icon>
            <n-icon :component="HomeOutline" />
          </template>
          返回首页
        </n-button>
        <n-button size="large" quaternary @click="router.push('/courses')">
          <template #icon>
            <n-icon :component="ArrowBackOutline" />
          </template>
          浏览课程
        </n-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.error-page {
  display: grid;
  min-height: calc(100vh - var(--header-height));
  place-items: center;
  padding: 60px 24px;
  background:
    radial-gradient(circle at 82% 12%, rgba(0, 113, 227, 0.12), transparent 30%),
    linear-gradient(180deg, #ffffff, var(--bg));
}

.error-page__panel {
  position: relative;
  max-width: 560px;
  padding: 48px;
  border: 1px solid var(--border);
  border-radius: 24px;
  background: var(--surface);
  box-shadow: var(--shadow-card);
  text-align: center;
}

.error-page__code {
  position: absolute;
  top: 18px;
  right: 24px;
  color: var(--brand-100);
  font-size: 64px;
  font-weight: 800;
  line-height: 1;
}

.error-page__icon {
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  margin: 0 auto;
  border-radius: 18px;
  background: var(--brand-100);
  color: var(--brand-700);
}

.error-page h1 {
  margin-top: 20px;
  font-size: 26px;
}

.error-page p {
  margin-top: 12px;
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.85;
}

.error-page__actions {
  display: flex;
  justify-content: center;
  gap: 12px;
  margin-top: 26px;
}
</style>
