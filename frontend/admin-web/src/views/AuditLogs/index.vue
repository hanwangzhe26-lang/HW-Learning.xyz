<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { fetchAuditLogs } from '@/api/admin'
import type { AuditLog } from '@hw/shared/types'
import { errorMessage, formatDateTime } from '@hw/shared/utils'

const rows = ref<AuditLog[]>([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const loading = ref(false)
const error = ref('')

const actionLabels: Record<string, string> = {
  'auth.register': '注册账号',
  'auth.login': '登录',
  'auth.logout': '退出登录',
  'auth.revoke_others': '撤销其他设备',
  'auth.password_changed': '修改密码',
  'course.create': '创建课程',
  'course.update': '更新课程',
  'lesson.create': '创建课时',
  'lesson.update': '更新课时',
  'asset.upload': '上传视频',
  'asset.upload.start': '开始上传',
  'asset.upload.cancel': '取消上传',
  'asset.delete': '删除资产',
  'asset.export': '导出源片',
  'shop.create': '创建店铺',
  'mapping.create': '创建商品映射',
  'mapping.update': '更新商品映射',
  'order.create': '录入订单',
  'order.verify': '核验付款',
  'order.refund': '登记退款',
  'code.issue': '发放兑换码',
  'code.void': '作废兑换码',
  'code.redeem': '兑换课程',
  'entitlement.revoke': '撤销权益',
  'user.status': '修改账号状态',
  'user.roles': '修改账号角色'
}

function actionLabel(action: string): string {
  return actionLabels[action] || action
}

function resultType(result: string): 'success' | 'danger' | 'warning' {
  if (result === 'success') return 'success'
  if (result === 'denied') return 'danger'
  return 'warning'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchAuditLogs({ p: page.value, q: keyword.value.trim() })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '操作记录加载失败')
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

onMounted(load)
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>操作记录</h1>
        <p>关键操作的事务性审计记录。保留原始操作标识、关联编号与请求编号，便于核查。</p>
      </div>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <el-input
            v-model="keyword"
            clearable
            placeholder="按操作标识搜索，例如 order.verify"
            style="width: 320px"
            @keyup.enter="search"
            @clear="search"
          />
          <el-button @click="search">搜索</el-button>
        </div>
        <div class="admin-toolbar__right">
          <span class="admin-muted">共 {{ total }} 条记录</span>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column label="时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" min-width="180">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ actionLabel(row.action) }}</strong>
              <small>{{ row.action }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="关联对象" min-width="190">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.target_type }}</strong>
              <small>{{ row.target_id }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="结果" width="90">
          <template #default="{ row }">
            <el-tag :type="resultType(row.result)" effect="plain" size="small">
              {{ row.result === 'success' ? '成功' : row.result === 'denied' ? '拒绝' : row.result }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="原因" min-width="160">
          <template #default="{ row }">
            <span class="admin-muted">{{ row.reason || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="请求编号" width="180">
          <template #default="{ row }">
            <span class="admin-code">{{ row.request_id.slice(0, 12) }}</span>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="没有找到操作记录" :image-size="72" />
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
