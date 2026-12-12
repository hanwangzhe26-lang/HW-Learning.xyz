<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { createShop, fetchShops } from '@/api/admin'
import type { Shop, ShopChannel } from '@hw/shared/types'
import { SHOP_CHANNEL_LABELS, SHOP_STATUS_LABELS } from '@hw/shared/constants'
import { errorMessage, formatDateTime, hasAnyRole } from '@hw/shared/utils'
import { useUserStore } from '@/store/modules/user'

const userStore = useUserStore()
const canWrite = computed(() => hasAnyRole(userStore.roles, ['operator']))

const rows = ref<Shop[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref('')

const dialogVisible = ref(false)
const formRef = ref<FormInstance>()
const submitting = ref(false)
const form = reactive<{ channel: ShopChannel; external_shop_id: string }>({
  channel: 'manual',
  external_shop_id: ''
})

const channelOptions = Object.entries(SHOP_CHANNEL_LABELS).map(([value, label]) => ({ value, label }))

const rules: FormRules = {
  channel: [{ required: true, message: '请选择渠道', trigger: ['change', 'blur'] }],
  external_shop_id: [
    { required: true, message: '请输入店铺编号', trigger: ['input', 'blur'] },
    { max: 100, message: '店铺编号不能超过 100 个字符', trigger: ['input', 'blur'] }
  ]
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchShops({ p: page.value })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '店铺列表加载失败')
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function changePage(next: number) {
  page.value = next
  load()
}

function openCreate() {
  form.channel = 'manual'
  form.external_shop_id = ''
  dialogVisible.value = true
}

async function submit() {
  try {
    await formRef.value?.validate()
  } catch {
    return
  }
  submitting.value = true
  try {
    await createShop({ channel: form.channel, external_shop_id: form.external_shop_id.trim() })
    ElMessage.success('店铺已创建')
    dialogVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '创建店铺失败'))
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>店铺管理</h1>
        <p>维护购买渠道的店铺编号。本期店铺模式固定为人工核验，不会显示为平台已连接。</p>
      </div>
      <el-button v-if="canWrite" type="primary" @click="openCreate">新建店铺</el-button>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <span class="admin-muted">共 {{ total }} 家店铺</span>
        </div>
        <div class="admin-toolbar__right">
          <el-tag size="small" effect="plain" type="warning">人工模式</el-tag>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column label="店铺编号" min-width="200">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.external_shop_id }}</strong>
              <small>{{ row.id.slice(0, 8) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="渠道" width="120">
          <template #default="{ row }">
            <el-tag effect="plain" size="small">{{ SHOP_CHANNEL_LABELS[row.channel as ShopChannel] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="模式" width="120">
          <template #default>人工核验</template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'active' ? 'success' : 'info'" effect="plain" size="small">
              {{ SHOP_STATUS_LABELS[row.status as Shop['status']] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="还没有店铺，先新建一家" :image-size="72" />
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

    <el-dialog v-model="dialogVisible" title="新建店铺" width="480px" append-to-body>
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="渠道" prop="channel">
          <el-select v-model="form.channel" style="width: 100%">
            <el-option v-for="option in channelOptions" :key="option.value" :label="option.label" :value="option.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="店铺编号" prop="external_shop_id">
          <el-input v-model="form.external_shop_id" maxlength="100" placeholder="例如 TAOBAO-DEMO-01" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">创建店铺</el-button>
      </template>
    </el-dialog>
  </div>
</template>
