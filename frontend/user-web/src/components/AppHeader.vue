<script setup lang="ts">
import { computed, h, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAvatar,
  NButton,
  NDropdown,
  NIcon,
  useMessage,
  type DropdownOption
} from 'naive-ui'
import { LogOutOutline, PersonOutline, SchoolOutline } from '@vicons/ionicons5'
import BrandMark from '@/components/BrandMark.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const message = useMessage()

const navItems = [
  { name: 'home', label: '首页', to: '/' },
  { name: 'courses', label: '课程广场', to: '/courses' },
  { name: 'me', label: '我的学习', to: '/me' }
]

const activeName = computed(() => {
  if (route.name === 'course-detail') return 'courses'
  if (route.name === 'learn' || route.name === 'redeem') return 'me'
  return route.name
})

function renderIcon(icon: Component) {
  return () => h(NIcon, null, { default: () => h(icon) })
}

const userOptions: DropdownOption[] = [
  { label: '个人中心', key: 'me', icon: renderIcon(PersonOutline) },
  { label: '我的课程', key: 'courses', icon: renderIcon(SchoolOutline) },
  { type: 'divider', key: 'divider' },
  { label: '退出登录', key: 'logout', icon: renderIcon(LogOutOutline) }
]

async function handleSelect(key: string) {
  if (key === 'me') router.push('/me')
  if (key === 'courses') router.push('/me')
  if (key === 'logout') {
    await auth.signOut()
    message.success('已退出登录')
    router.push('/')
  }
}
</script>

<template>
  <header class="site-header">
    <div class="site-header__inner">
      <router-link to="/" class="site-header__brand" aria-label="弘文寰宇首页">
        <BrandMark size="sm" />
      </router-link>

      <nav class="site-nav" aria-label="主导航">
        <router-link
          v-for="item in navItems"
          :key="item.name"
          :to="item.to"
          class="site-nav__link"
          :class="{ 'site-nav__link--active': activeName === item.name }"
        >
          {{ item.label }}
        </router-link>
      </nav>

      <div class="site-header__actions">
        <template v-if="auth.isLoggedIn">
          <n-dropdown :options="userOptions" trigger="click" @select="handleSelect">
            <button class="user-chip" type="button">
              <n-avatar round :size="30" color="#e8f2ff" text-color="#0071e3">
                {{ auth.username.slice(0, 1).toUpperCase() }}
              </n-avatar>
              <span class="user-chip__text">
                <strong>{{ auth.username }}</strong>
                <small>{{ auth.publicCode }}</small>
              </span>
            </button>
          </n-dropdown>
        </template>
        <template v-else>
          <n-button quaternary size="medium" @click="router.push('/auth/login')">登录</n-button>
          <n-button type="primary" size="medium" @click="router.push('/auth/register')">
            免费注册
          </n-button>
        </template>
      </div>
    </div>
  </header>
</template>

<style scoped>
.site-header {
  position: sticky;
  top: 0;
  z-index: 20;
  border-bottom: 1px solid rgba(210, 210, 215, 0.8);
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(16px);
}

.site-header__inner {
  display: flex;
  align-items: center;
  gap: var(--space-7);
  max-width: var(--container);
  height: var(--header-height);
  margin: 0 auto;
  padding: 0 var(--space-6);
}

.site-header__brand {
  flex: none;
}

.site-nav {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.site-nav__link {
  position: relative;
  padding: 8px 14px;
  border-radius: 999px;
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 550;
  transition: color 160ms ease, background 160ms ease;
}

.site-nav__link:hover {
  background: var(--brand-50);
  color: var(--brand-700);
}

.site-nav__link--active {
  color: var(--brand-700);
  background: var(--brand-100);
}

.site-header__actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-left: auto;
}

.user-chip {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 5px 12px 5px 5px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: #fff;
  color: var(--text);
  cursor: pointer;
  transition: border-color 160ms ease, box-shadow 160ms ease;
}

.user-chip:hover {
  border-color: var(--brand-200);
  box-shadow: var(--shadow-card);
}

.user-chip__text {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.2;
}

.user-chip__text strong {
  font-size: 13px;
  font-weight: 650;
}

.user-chip__text small {
  margin-top: 3px;
  color: var(--text-tertiary);
  font-size: 10px;
  letter-spacing: 0.04em;
}
</style>
