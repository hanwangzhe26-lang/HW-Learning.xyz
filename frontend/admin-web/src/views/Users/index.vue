<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { fetchUserEntitlements, fetchUsers, updateUserRoles, updateUserStatus } from '@/api/admin'
import type { Entitlement, EntitlementStatus, Role, User, UserStatus } from '@hw/shared/types'
import { ENTITLEMENT_STATUS_LABELS, ROLE_LABELS, USER_STATUS_LABELS } from '@hw/shared/constants'
import { errorMessage, formatDateTime, hasAnyRole } from '@hw/shared/utils'
import { useUserStore } from '@/store/modules/user'

const userStore = useUserStore()
const canOperate = computed(() => hasAnyRole(userStore.roles, ['operator']))
const canAssignRoles = computed(() => userStore.roles.includes('superadmin'))

const rows = ref<User[]>([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const loading = ref(false)
const error = ref('')

const entVisible = ref(false)
const entLoading = ref(false)
const entRows = ref<Entitlement[]>([])
const entUser = ref<User | null>(null)

const rolesVisible = ref(false)
const rolesSubmitting = ref(false)
const rolesForm = reactive({ userId: '', username: '', roles: [] as string[], reason: '' })

const roleOptions = (Object.keys(ROLE_LABELS) as Role[]).map((role) => ({
  value: role,
  label: ROLE_LABELS[role]
}))

function statusType(status: UserStatus): 'success' | 'info' {
  return status === 'active' ? 'success' : 'info'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchUsers({ p: page.value, q: keyword.value.trim() })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '用户列表加载失败')
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  load()
}

function changePage(next: number) {
  page.value = next
  load()
}

async function openEntitlements(row: User) {
  entUser.value = row
  entVisible.value = true
  entLoading.value = true
  entRows.value = []
  try {
    const data = await fetchUserEntitlements(row.id)
    entRows.value = data.items
  } catch (err) {
    ElMessage.error(errorMessage(err, '用户权益加载失败'))
  } finally {
    entLoading.value = false
  }
}

async function toggleStatus(row: User) {
  const next: UserStatus = row.status === 'active' ? 'disabled' : 'active'
  let reason = ''
  try {
    const result = await ElMessageBox.prompt(
      next === 'disabled'
        ? '停用后该用户的所有登录会话会失效。请填写停用原因（至少 2 个字）。'
        : '请填写恢复账号的原因（至少 2 个字）。',
      next === 'disabled' ? '停用账号' : '恢复账号',
      {
        confirmButtonText: next === 'disabled' ? '确认停用' : '确认恢复',
        cancelButtonText: '取消',
        inputPattern: /^.{2,300}$/,
        inputErrorMessage: '原因长度需为 2–300 个字符',
        type: 'warning'
      }
    )
    reason = String(result.value || '').trim()
  } catch {
    return
  }
  try {
    await updateUserStatus(row.id, { status: next, reason })
    ElMessage.success(next === 'disabled' ? '账号已停用' : '账号已恢复')
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '修改账号状态失败'))
  }
}

function openRoles(row: User) {
  rolesForm.userId = row.id
  rolesForm.username = row.username
  rolesForm.roles = [...row.roles]
  rolesForm.reason = ''
  rolesVisible.value = true
}

async function submitRoles() {
  if (rolesForm.reason.trim().length < 2) {
    ElMessage.warning('请填写角色调整原因（至少 2 个字）')
    return
  }
  rolesSubmitting.value = true
  try {
    await updateUserRoles(rolesForm.userId, {
      roles: rolesForm.roles,
      reason: rolesForm.reason.trim()
    })
    ElMessage.success('用户角色已更新')
    rolesVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '更新角色失败'))
  } finally {
    rolesSubmitting.value = false
  }
}

function entStatusType(status: EntitlementStatus): 'success' | 'warning' | 'danger' {
  if (status === 'active') return 'success'
  if (status === 'expired') return 'warning'
  return 'danger'
}

onMounted(load)
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>用户管理</h1>
        <p>查看账号状态与角色。角色分配仅超级管理员可操作；停用账号会立即撤销其登录会话。</p>
      </div>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <el-input
            v-model="keyword"
            clearable
            placeholder="搜索用户名"
            style="width: 280px"
            @keyup.enter="search"
            @clear="search"
          />
          <el-button @click="search">搜索</el-button>
        </div>
        <div class="admin-toolbar__right">
          <span class="admin-muted">共 {{ total }} 个账号</span>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column label="用户名" min-width="180">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.username }}</strong>
              <small>{{ row.public_code }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="220">
          <template #default="{ row }">
            <div class="user-roles">
              <el-tag v-for="role in row.roles" :key="role" size="small" effect="plain">
                {{ ROLE_LABELS[role as Role] || role }}
              </el-tag>
              <span v-if="!row.roles.length" class="admin-muted">学员</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" effect="plain" size="small">
              {{ USER_STATUS_LABELS[row.status as UserStatus] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="240" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEntitlements(row)">权益</el-button>
            <el-button
              v-if="canOperate && row.id !== userStore.user?.id"
              link
              :type="row.status === 'active' ? 'warning' : 'success'"
              @click="toggleStatus(row)"
            >
              {{ row.status === 'active' ? '停用' : '恢复' }}
            </el-button>
            <el-button
              v-if="canAssignRoles && row.id !== userStore.user?.id"
              link
              type="primary"
              @click="openRoles(row)"
            >
              角色
            </el-button>
            <span v-if="row.id === userStore.user?.id" class="admin-muted">当前账号</span>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="没有找到用户" :image-size="72" />
        </template>
      </el-table>

      <div class="admin-pager">
        <el-pagination
          layout="total, prev, pager, next"
          :total="total"
          :page-size="20"
          :current-page="page"
          @current-change="changePage"
        />
      </div>
    </div>

    <el-drawer v-model="entVisible" size="680px" :title="entUser ? `用户权益 · ${entUser.username}` : '用户权益'">
      <el-table v-loading="entLoading" :data="entRows" row-key="id" stripe>
        <el-table-column label="课程" min-width="200">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.course_title || '未知课程' }}</strong>
              <small>{{ row.course_code || row.course_id.slice(0, 8) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="entStatusType(row.status)" effect="plain" size="small">
              {{ ENTITLEMENT_STATUS_LABELS[row.status as EntitlementStatus] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="授予时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.granted_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="原因" min-width="140">
          <template #default="{ row }">
            <span class="admin-muted">{{ row.reason || '—' }}</span>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="该用户还没有学习权益" :image-size="64" />
        </template>
      </el-table>
    </el-drawer>

    <el-dialog v-model="rolesVisible" title="分配角色" width="480px" append-to-body>
      <el-form label-position="top">
        <el-form-item label="用户">
          <el-input :model-value="rolesForm.username" readonly />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="rolesForm.roles" multiple style="width: 100%" placeholder="不选择表示仅保留学员身份">
            <el-option v-for="option in roleOptions" :key="option.value" :label="option.label" :value="option.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="调整原因" required>
          <el-input v-model="rolesForm.reason" type="textarea" :rows="3" maxlength="300" show-word-limit placeholder="至少 2 个字，将写入操作记录" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="rolesVisible = false">取消</el-button>
        <el-button type="primary" :loading="rolesSubmitting" @click="submitRoles">保存角色</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.user-roles {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
</style>
