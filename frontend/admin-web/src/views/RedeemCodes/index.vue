<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { fetchCodes, voidCode } from '@/api/admin'
import type { RedeemCode, RedeemCodeStatus } from '@hw/shared/types'
import { CODE_STATUS_LABELS, CODE_STATUS_OPTIONS } from '@hw/shared/constants'
import { errorMessage, formatDateTime, hasAnyRole } from '@hw/shared/utils'
import { useUserStore } from '@/store/modules/user'

const userStore = useUserStore()
const canOperate = computed(() => hasAnyRole(userStore.roles, ['operator']))

const rows = ref<RedeemCode[]>([])
const total = ref(0)
const page = ref(1)
const statusFilter = ref('')
const loading = ref(false)
const error = ref('')

function statusType(status: RedeemCodeStatus): 'success' | 'warning' | 'danger' | 'info' {
  if (status === 'unused') return 'success'
  if (status === 'redeemed') return 'info'
  if (status === 'expired') return 'warning'
  return 'danger'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchCodes({ p: page.value, q: statusFilter.value })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '兑换码列表加载失败')
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function filterChanged() {
  page.value = 1
  load()
}

function changePage(next: number) {
  page.value = next
  load()
}

async function handleVoid(row: RedeemCode) {
  let reason = ''
  try {
    const result = await ElMessageBox.prompt(
      '只能作废尚未使用的兑换码。请填写作废原因（至少 2 个字）。',
      '作废兑换码',
      {
        confirmButtonText: '确认作废',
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
    await voidCode(row.id, reason)
    ElMessage.success('兑换码已作废')
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '作废失败'))
  }
}

onMounted(load)
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>兑换码</h1>
        <p>兑换码只保存 HMAC，明文仅在发码时展示一次。这里可以按状态筛选，并作废尚未使用的码。</p>
      </div>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <el-select v-model="statusFilter" style="width: 160px" @change="filterChanged">
            <el-option v-for="option in CODE_STATUS_OPTIONS" :key="option.value" :label="option.label" :value="option.value" />
          </el-select>
          <el-button @click="load">刷新</el-button>
        </div>
        <div class="admin-toolbar__right">
          <span class="admin-muted">共 {{ total }} 个兑换码</span>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column label="课程" min-width="220">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.course_title || '未知课程' }}</strong>
              <small>{{ row.course_code || row.course_id.slice(0, 8) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="关联订单" min-width="200">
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
              {{ CODE_STATUS_LABELS[row.status as RedeemCodeStatus] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="过期时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.expires_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="兑换人" width="150">
          <template #default="{ row }">
            <span class="admin-code">{{ row.redeemed_by ? row.redeemed_by.slice(0, 8) : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="canOperate" label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'unused'" link type="danger" @click="handleVoid(row)">作废</el-button>
            <span v-else class="admin-muted">—</span>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="当前筛选条件下没有兑换码" :image-size="72" />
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
