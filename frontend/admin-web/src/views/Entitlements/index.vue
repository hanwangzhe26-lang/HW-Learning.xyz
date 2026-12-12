<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { fetchEntitlements, revokeEntitlement } from '@/api/admin'
import type { Entitlement, EntitlementStatus } from '@hw/shared/types'
import { ENTITLEMENT_STATUS_LABELS } from '@hw/shared/constants'
import { errorMessage, formatDateTime, hasAnyRole } from '@hw/shared/utils'
import { useUserStore } from '@/store/modules/user'

const userStore = useUserStore()
const canOperate = computed(() => hasAnyRole(userStore.roles, ['operator']))

const rows = ref<Entitlement[]>([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const loading = ref(false)
const error = ref('')

function statusType(status: EntitlementStatus): 'success' | 'warning' | 'danger' {
  if (status === 'active') return 'success'
  if (status === 'expired') return 'warning'
  return 'danger'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchEntitlements({ p: page.value, q: keyword.value.trim() })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '学习权限加载失败')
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

async function revoke(row: Entitlement) {
  let reason = ''
  try {
    const result = await ElMessageBox.prompt(
      `撤销后学员将无法继续播放该课程。请填写撤销原因（至少 2 个字）。`,
      '撤销学习权限',
      {
        confirmButtonText: '确认撤销',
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
    await revokeEntitlement(row.id, reason)
    ElMessage.success('学习权限已撤销')
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '撤销权益失败'))
  }
}

onMounted(load)
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>学习权限</h1>
        <p>按学员编号、课程或订单查询有效权益。退款会自动撤权；这里用于人工撤销并留痕。</p>
      </div>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <el-input
            v-model="keyword"
            clearable
            placeholder="搜索学员编号、课程或订单号"
            style="width: 320px"
            @keyup.enter="search"
            @clear="search"
          />
          <el-button @click="search">搜索</el-button>
        </div>
        <div class="admin-toolbar__right">
          <span class="admin-muted">共 {{ total }} 条权益</span>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column label="学员" width="150">
          <template #default="{ row }">
            <span class="admin-code">{{ row.public_code || row.user_id.slice(0, 8) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="课程" min-width="220">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.course_title || '未知课程' }}</strong>
              <small>{{ row.course_code || row.course_id.slice(0, 8) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="订单" min-width="190">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.external_order_id || '—' }}</strong>
              <small>明细 {{ row.external_line_id || row.order_item_id.slice(0, 8) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" effect="plain" size="small">
              {{ ENTITLEMENT_STATUS_LABELS[row.status as EntitlementStatus] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="授予时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.granted_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="撤销原因" min-width="160">
          <template #default="{ row }">
            <span class="admin-muted">{{ row.reason || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="canOperate" label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'active'" link type="danger" @click="revoke(row)">撤销</el-button>
            <span v-else class="admin-muted">—</span>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="没有找到学习权限记录" :image-size="72" />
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
  </div>
</template>
