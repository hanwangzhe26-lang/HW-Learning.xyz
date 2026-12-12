<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { createMapping, fetchAdminCourses, fetchMappings, fetchShops, updateMapping } from '@/api/admin'
import type { Course, Mapping, Shop } from '@hw/shared/types'
import { MAPPING_STATUS_LABELS, SHOP_CHANNEL_LABELS } from '@hw/shared/constants'
import { errorMessage, formatDateTime, hasAnyRole } from '@hw/shared/utils'
import { useUserStore } from '@/store/modules/user'

const userStore = useUserStore()
const canWrite = computed(() => hasAnyRole(userStore.roles, ['operator']))

const rows = ref<Mapping[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref('')
const shops = ref<Shop[]>([])
const courses = ref<Course[]>([])

const createVisible = ref(false)
const createRef = ref<FormInstance>()
const createSubmitting = ref(false)
const createForm = reactive({ shop_id: '', external_sku: '', course_id: '' })

const editVisible = ref(false)
const editRef = ref<FormInstance>()
const editSubmitting = ref(false)
const editForm = reactive({ id: '', course_id: '', status: 'active' })

const createRules: FormRules = {
  shop_id: [{ required: true, message: '请选择店铺', trigger: ['change', 'blur'] }],
  external_sku: [
    { required: true, message: '请输入外部 SKU', trigger: ['input', 'blur'] },
    { max: 100, message: 'SKU 不能超过 100 个字符', trigger: ['input', 'blur'] }
  ],
  course_id: [{ required: true, message: '请选择课程', trigger: ['change', 'blur'] }]
}

const editRules: FormRules = {
  course_id: [{ required: true, message: '请选择课程', trigger: ['change', 'blur'] }],
  status: [{ required: true, message: '请选择状态', trigger: ['change', 'blur'] }]
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchMappings({ p: page.value })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '商品映射加载失败')
    rows.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

async function loadOptions() {
  try {
    const [shopData, courseData] = await Promise.all([
      fetchShops({ p: 1 }),
      fetchAdminCourses({ p: 1 })
    ])
    shops.value = shopData.items.filter((shop) => shop.status === 'active')
    courses.value = courseData.items
  } catch {
    // 选项加载失败时保留空列表，页面仍可查看映射。
  }
}

function changePage(next: number) {
  page.value = next
  load()
}

function openCreate() {
  createForm.shop_id = ''
  createForm.external_sku = ''
  createForm.course_id = ''
  createVisible.value = true
}

async function submitCreate() {
  try {
    await createRef.value?.validate()
  } catch {
    return
  }
  createSubmitting.value = true
  try {
    await createMapping({
      shop_id: createForm.shop_id,
      external_sku: createForm.external_sku.trim(),
      course_id: createForm.course_id
    })
    ElMessage.success('商品映射已创建')
    createVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '创建映射失败'))
  } finally {
    createSubmitting.value = false
  }
}

function openEdit(row: Mapping) {
  editForm.id = row.id
  editForm.course_id = row.course_id
  editForm.status = row.status
  editVisible.value = true
}

async function submitEdit() {
  try {
    await editRef.value?.validate()
  } catch {
    return
  }
  editSubmitting.value = true
  try {
    await updateMapping(editForm.id, { course_id: editForm.course_id, status: editForm.status })
    ElMessage.success('映射已更新')
    editVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '更新映射失败'))
  } finally {
    editSubmitting.value = false
  }
}

onMounted(async () => {
  await Promise.all([load(), loadOptions()])
})
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>商品映射</h1>
        <p>把渠道店铺的外部 SKU 映射到内部课程。录单时按 SKU 自动带出课程，未映射的 SKU 会被拒绝。</p>
      </div>
      <el-button v-if="canWrite" type="primary" @click="openCreate">新建映射</el-button>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <span class="admin-muted">共 {{ total }} 条映射</span>
        </div>
        <div class="admin-toolbar__right">
          <el-tag size="small" effect="plain">一个 SKU 对应一门课程</el-tag>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column label="店铺 / SKU" min-width="220">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.external_sku }}</strong>
              <small>
                {{ row.shop_channel ? SHOP_CHANNEL_LABELS[row.shop_channel] : '—' }}
                · {{ row.external_shop_id || row.shop_id.slice(0, 8) }}
              </small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="对应课程" min-width="220">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.course_title || '未知课程' }}</strong>
              <small>{{ row.course_code || row.course_id.slice(0, 8) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'active' ? 'success' : 'info'" effect="plain" size="small">
              {{ MAPPING_STATUS_LABELS[row.status as Mapping['status']] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="canWrite" label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="还没有商品映射，先配置一条" :image-size="72" />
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

    <el-dialog v-model="createVisible" title="新建商品映射" width="520px" append-to-body>
      <el-form ref="createRef" :model="createForm" :rules="createRules" label-position="top">
        <el-form-item label="店铺" prop="shop_id">
          <el-select v-model="createForm.shop_id" filterable style="width: 100%" placeholder="选择启用中的店铺">
            <el-option
              v-for="shop in shops"
              :key="shop.id"
              :label="`${SHOP_CHANNEL_LABELS[shop.channel]} · ${shop.external_shop_id}`"
              :value="shop.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="外部 SKU" prop="external_sku">
          <el-input v-model="createForm.external_sku" maxlength="100" placeholder="例如 SKU-STUDY-01" />
        </el-form-item>
        <el-form-item label="对应课程" prop="course_id">
          <el-select v-model="createForm.course_id" filterable style="width: 100%" placeholder="选择课程">
            <el-option v-for="course in courses" :key="course.id" :label="`${course.title}（${course.code}）`" :value="course.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="createSubmitting" @click="submitCreate">创建映射</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editVisible" title="编辑商品映射" width="480px" append-to-body>
      <el-form ref="editRef" :model="editForm" :rules="editRules" label-position="top">
        <el-form-item label="对应课程" prop="course_id">
          <el-select v-model="editForm.course_id" filterable style="width: 100%">
            <el-option v-for="course in courses" :key="course.id" :label="`${course.title}（${course.code}）`" :value="course.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-select v-model="editForm.status" style="width: 100%">
            <el-option label="启用" value="active" />
            <el-option label="停用" value="disabled" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="editSubmitting" @click="submitEdit">保存修改</el-button>
      </template>
    </el-dialog>
  </div>
</template>
