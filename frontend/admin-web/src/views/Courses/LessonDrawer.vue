<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { createLesson, fetchAssets, fetchLessons, updateLesson } from '@/api/admin'
import type { Course, Lesson, VideoAsset } from '@hw/shared/types'
import { ASSET_STATE_LABELS } from '@hw/shared/constants'
import { errorMessage, formatDateTime, formatDuration, formatFileSize, hasAnyRole } from '@hw/shared/utils'
import { useUserStore } from '@/store/modules/user'

const props = defineProps<{
  modelValue: boolean
  course: Course | null
}>()

const emit = defineEmits<{ 'update:modelValue': [boolean] }>()

const userStore = useUserStore()
const canWrite = computed(() => hasAnyRole(userStore.roles, ['asset_manager']))
const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit('update:modelValue', value)
})

const lessons = ref<Lesson[]>([])
const assets = ref<VideoAsset[]>([])
const loading = ref(false)
const error = ref('')

const dialogVisible = ref(false)
const editingId = ref('')
const formRef = ref<FormInstance>()
const submitting = ref(false)
const form = reactive({
  title: '',
  sort_order: 1,
  asset_id: '',
  duration: 0
})

const rules: FormRules = {
  title: [
    { required: true, message: '请输入课时标题', trigger: ['input', 'blur'] },
    { max: 200, message: '课时标题不能超过 200 个字符', trigger: ['input', 'blur'] }
  ],
  sort_order: [{ required: true, message: '请输入课时序号', trigger: ['change', 'blur'] }],
  duration: [{ type: 'number', min: 0, max: 86400, message: '时长需在 0–86400 秒之间', trigger: ['change', 'blur'] }]
}

function assetName(assetId: string | null): string {
  if (!assetId) return '未关联'
  const asset = assets.value.find((item) => item.id === assetId)
  return asset ? `${asset.id.slice(0, 8)} · ${formatFileSize(asset.size_bytes)}` : assetId.slice(0, 8)
}

async function load() {
  if (!props.course) return
  loading.value = true
  error.value = ''
  try {
    const data = await fetchLessons(props.course.id)
    lessons.value = data.items
    if (canWrite.value) {
      const assetData = await fetchAssets({ p: 1 })
      assets.value = assetData.items.filter((item) => item.state === 'ready')
    }
  } catch (err) {
    error.value = errorMessage(err, '课时列表加载失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = ''
  form.title = ''
  form.sort_order = lessons.value.length + 1
  form.asset_id = ''
  form.duration = 0
  dialogVisible.value = true
}

function openEdit(row: Lesson) {
  editingId.value = row.id
  form.title = row.title
  form.sort_order = row.sort_order
  form.asset_id = row.asset_id || ''
  form.duration = row.duration
  dialogVisible.value = true
}

async function submit() {
  if (!props.course) return
  try {
    await formRef.value?.validate()
  } catch {
    return
  }
  submitting.value = true
  try {
    const payload = {
      title: form.title.trim(),
      sort_order: form.sort_order,
      asset_id: form.asset_id || null,
      duration: form.duration
    }
    if (editingId.value) {
      await updateLesson(editingId.value, payload)
      ElMessage.success('课时已更新')
    } else {
      await createLesson(props.course.id, payload)
      ElMessage.success('课时已创建')
    }
    dialogVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '保存课时失败'))
  } finally {
    submitting.value = false
  }
}

async function archive(row: Lesson) {
  try {
    await ElMessageBox.confirm(
      `归档后学员将无法继续访问《${row.title}》，正在进行中的播放会话会被结束。确定归档吗？`,
      '归档课时',
      { confirmButtonText: '确认归档', cancelButtonText: '取消', type: 'warning' }
    )
  } catch {
    return
  }
  try {
    await updateLesson(row.id, { status: 'archived' })
    ElMessage.success('课时已归档')
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '归档失败'))
  }
}

watch(
  () => props.modelValue,
  (value) => {
    if (value) load()
  }
)

watch(
  () => props.course?.id,
  () => {
    if (props.modelValue) load()
  }
)
</script>

<template>
  <el-drawer v-model="visible" size="760px" :title="course ? `课时管理 · ${course.title}` : '课时管理'">
    <div class="lesson-drawer">
      <div class="lesson-drawer__head">
        <div>
          <strong>{{ lessons.length }} 个课时</strong>
          <p>课时按序号排序。发布课程前，至少需要一个课时关联可用视频。</p>
        </div>
        <el-button v-if="canWrite" type="primary" size="small" @click="openCreate">新增课时</el-button>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 12px" />

      <el-table v-loading="loading" :data="lessons" row-key="id" stripe>
        <el-table-column prop="sort_order" label="序号" width="64" align="center" />
        <el-table-column label="课时标题" min-width="220">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.title }}</strong>
              <small>{{ formatDuration(row.duration) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="视频资产" width="150">
          <template #default="{ row }">
            <span class="admin-code">{{ assetName(row.asset_id) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="86">
          <template #default="{ row }">
            <el-tag :type="row.status === 'active' ? 'success' : 'info'" effect="plain" size="small">
              {{ row.status === 'active' ? '启用' : '已归档' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="150">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="canWrite" label="操作" width="130" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button v-if="row.status === 'active'" link type="warning" @click="archive(row)">归档</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="还没有课时，先新增一节课" :image-size="68" />
        </template>
      </el-table>

      <p v-if="!canWrite" class="lesson-drawer__note">
        当前角色只能查看课时。课程与课时的编辑需要课程资产管理员权限。
      </p>
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑课时' : '新增课时'"
      width="520px"
      append-to-body
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="课时标题" prop="title">
          <el-input v-model="form.title" maxlength="200" show-word-limit placeholder="例如 复盘让输入变成能力" />
        </el-form-item>
        <el-form-item label="课时序号" prop="sort_order">
          <el-input-number v-model="form.sort_order" :min="1" :max="999" controls-position="right" />
        </el-form-item>
        <el-form-item label="关联视频（可选）" prop="asset_id">
          <el-select v-model="form.asset_id" clearable filterable placeholder="选择就绪的视频资产" style="width: 100%">
            <el-option v-for="asset in assets" :key="asset.id" :label="`${asset.id.slice(0, 8)} · ${formatFileSize(asset.size_bytes)}`" :value="asset.id" />
          </el-select>
          <p v-if="!assets.length" class="lesson-drawer__hint">
            资产库还没有就绪视频。请先到「视频资产」上传并处理完成。
          </p>
        </el-form-item>
        <el-form-item label="时长（秒）" prop="duration">
          <el-input-number v-model="form.duration" :min="0" :max="86400" controls-position="right" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">保存课时</el-button>
      </template>
    </el-dialog>
  </el-drawer>
</template>

<style scoped>
.lesson-drawer__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.lesson-drawer__head strong {
  color: #1d1d1f;
  font-size: 14px;
}

.lesson-drawer__head p {
  margin: 4px 0 0;
  color: #86868b;
  font-size: 11px;
  line-height: 1.6;
}

.lesson-drawer__note {
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #f5f5f7;
  color: #86868b;
  font-size: 11px;
}

.lesson-drawer__hint {
  margin: 6px 0 0;
  color: #ff9f0a;
  font-size: 10px;
  line-height: 1.6;
}
</style>
