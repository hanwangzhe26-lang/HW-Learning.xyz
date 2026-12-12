<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElDropdown, ElDropdownItem, ElDropdownMenu, ElMessage, ElMessageBox } from 'element-plus'
import { useUserStore } from '@/store/modules/user'
import { usePermissionStore } from '@/store/modules/permission'
import { useTagsViewStore } from '@/store/modules/tagsView'
import { ROLE_LABELS } from '@hw/shared/constants'
import type { Role } from '@hw/shared/types'

const userStore = useUserStore()
const permissionStore = usePermissionStore()
const tagsViewStore = useTagsViewStore()
const router = useRouter()

const initial = computed(() => (userStore.username || '管').slice(0, 1).toUpperCase())
const roleText = computed(() =>
  userStore.roles.length
    ? userStore.roles.map((role) => ROLE_LABELS[role as Role] || role).join(' · ')
    : '后台用户'
)

async function logout() {
  try {
    await ElMessageBox.confirm('退出后需要重新登录，确定退出运营后台吗？', '退出登录', {
      confirmButtonText: '退出登录',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }
  await userStore.signOut()
  permissionStore.setIsAddRouters(false)
  tagsViewStore.delAllViews()
  ElMessage.success('已退出登录')
  router.replace('/login')
}
</script>

<template>
  <ElDropdown class="user-info" trigger="click">
    <button class="user-info__trigger" type="button">
      <span class="user-info__avatar">{{ initial }}</span>
      <span class="user-info__text">
        <strong>{{ userStore.username }}</strong>
        <small>{{ roleText }}</small>
      </span>
    </button>
    <template #dropdown>
      <ElDropdownMenu>
        <ElDropdownItem disabled>
          <div class="user-info__meta">
            <strong>{{ userStore.username }}</strong>
            <small>{{ userStore.publicCode }}</small>
          </div>
        </ElDropdownItem>
        <ElDropdownItem divided @click="logout">退出登录</ElDropdownItem>
      </ElDropdownMenu>
    </template>
  </ElDropdown>
</template>

<style scoped lang="less">
.user-info__trigger {
  display: flex;
  align-items: center;
  gap: 9px;
  height: 38px;
  padding: 4px 10px 4px 4px;
  border: 1px solid #d2d2d7;
  border-radius: 999px;
  background: #fff;
  cursor: pointer;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}

.user-info__trigger:hover {
  border-color: #cce4ff;
  box-shadow: 0 4px 12px rgba(29, 29, 31, 0.06);
}

.user-info__avatar {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #0071e3;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
}

.user-info__text {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.15;
}

.user-info__text strong {
  color: #1d1d1f;
  font-size: 12px;
  font-weight: 600;
}

.user-info__text small {
  margin-top: 3px;
  color: #86868b;
  font-size: 9px;
}

.user-info__meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 140px;
}

.user-info__meta strong {
  color: #1d1d1f;
  font-size: 12px;
}

.user-info__meta small {
  color: #86868b;
  font-size: 10px;
}
</style>
