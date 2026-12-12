<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { useUserStore } from '@/store/modules/user'
import { createCourse, fetchAdminCourses, updateCourse } from '@/api/admin'
import type { Course, CourseStatus } from '@hw/shared/types'
import { COURSE_STATUS_LABELS } from '@hw/shared/constants'
import { errorMessage, formatDateTime, hasAnyRole } from '@hw/shared/utils'
import LessonDrawer from './LessonDrawer.vue'

const userStore = useUserStore()
const canWrite = computed(() => hasAnyRole(userStore.roles, ['asset_manager']))

const rows = ref<Course[]>([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const loading = ref(false)
const error = ref('')

const createVisible = ref(false)
const createRef = ref<FormInstance>()
const createSubmitting = ref(false)
const createForm = reactive({ code: '', title: '', description: '', cover: '' })

const editVisible = ref(false)
const editRef = ref<FormInstance>()
const editSubmitting = ref(false)
const editForm = reactive({ id: '', title: '', description: '', cover: '' })

const lessonVisible = ref(false)
const lessonCourse = ref<Course | null>(null)

const coverPattern = /^(|\/covers\/[a-z0-9-]+\.svg|https:\/\/[^\s]+)$/

const createRules: FormRules = {
  code: [
    { required: true, message: '请输入课程编号', trigger: ['input', 'blur'] },
    { max: 60, message: '课程编号不能超过 60 个字符', trigger: ['input', 'blur'] }
  ],
  title: [
    { required: true, message: '请输入课程标题', trigger: ['input', 'blur'] },
    { max: 200, message: '课程标题不能超过 200 个字符', trigger: ['input', 'blur'] }
  ],
  description: [{ max: 10000, message: '课程简介不能超过 10000 个字符', trigger: ['input', 'blur'] }],
  cover: [{ pattern: coverPattern, message: '封面只支持 /covers/*.svg 或 HTTPS 图片地址', trigger: ['input', 'blur'] }]
}

const editRules: FormRules = {
  title: [
    { required: true, message: '请输入课程标题', trigger: ['input', 'blur'] },
    { max: 200, message: '课程标题不能超过 200 个字符', trigger: ['input', 'blur'] }
  ],
  description: [{ max: 10000, message: '课程简介不能超过 10000 个字符', trigger: ['input', 'blur'] }],
  cover: [{ pattern: coverPattern, message: '封面只支持 /covers/*.svg 或 HTTPS 图片地址', trigger: ['input', 'blur'] }]
}

function statusType(status: CourseStatus): 'success' | 'warning' | 'info' {
  if (status === 'published') return 'success'
  if (status === 'archived') return 'warning'
  return 'info'
}

function nextStatus(status: CourseStatus): CourseStatus | null {
  if (status === 'draft') return 'published'
  if (status === 'published') return 'archived'
  if (status === 'archived') return 'published'
  return null
}

function statusActionLabel(status: CourseStatus): string {
  if (status === 'draft') return '发布'
  if (status === 'published') return '归档'
  return '重新发布'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchAdminCourses({ p: page.value, q: keyword.value.trim() })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '课程列表加载失败')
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

function openCreate() {
  createForm.code = ''
  createForm.title = ''
  createForm.description = ''
  createForm.cover = ''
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
    await createCourse({
      code: createForm.code.trim(),
      title: createForm.title.trim(),
      description: createForm.description.trim(),
      cover: createForm.cover.trim()
    })
    ElMessage.success('课程已创建，默认为草稿状态')
    createVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '创建课程失败'))
  } finally {
    createSubmitting.value = false
  }
}

function openEdit(row: Course) {
  editForm.id = row.id
  editForm.title = row.title
  editForm.description = row.description
  editForm.cover = row.cover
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
    await updateCourse(editForm.id, {
      title: editForm.title.trim(),
      description: editForm.description.trim(),
      cover: editForm.cover.trim()
    })
    ElMessage.success('课程信息已保存')
    editVisible.value = false
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '保存课程失败'))
  } finally {
    editSubmitting.value = false
  }
}

async function changeStatus(row: Course) {
  const target = nextStatus(row.status)
  if (!target) return
  const action = statusActionLabel(row.status)
  const extra =
    target === 'published'
      ? '发布前请确认课程下至少有一个已关联就绪视频的课时。'
      : '归档后课程将从公开课程列表移除，已有权益不受影响。'
  try {
    await ElMessageBox.confirm(`${extra} 确定要${action}《${row.title}》吗？`, `${action}课程`, {
      confirmButtonText: `确认${action}`,
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    await updateCourse(row.id, { status: target })
    ElMessage.success(`课程已${COURSE_STATUS_LABELS[target]}`)
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, `${action}失败`))
  }
}

function openLessons(row: Course) {
  lessonCourse.value = row
  lessonVisible.value = true
}

onMounted(load)
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>课程管理</h1>
        <p>创建课程、维护简介与课时。课程需先关联就绪视频才能发布，发布后对学员端公开。</p>
      </div>
      <el-button v-if="canWrite" type="primary" @click="openCreate">新建课程</el-button>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <el-input
            v-model="keyword"
            clearable
            placeholder="搜索课程标题"
            style="width: 280px"
            @keyup.enter="search"
            @clear="search"
          />
          <el-button @click="search">搜索</el-button>
        </div>
        <div class="admin-toolbar__right">
          <span class="admin-muted">共 {{ total }} 门课程</span>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column label="课程" min-width="280">
          <template #default="{ row }">
            <div class="admin-table-title">
              <strong>{{ row.title }}</strong>
              <small>{{ row.description || '暂无课程简介' }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="code" label="课程编号" width="150">
          <template #default="{ row }">
            <span class="admin-code">{{ row.code }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" effect="plain" size="small">
              {{ COURSE_STATUS_LABELS[row.status as CourseStatus] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="160">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="240" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openLessons(row)">课时管理</el-button>
            <el-button v-if="canWrite" link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button v-if="canWrite" link type="warning" @click="changeStatus(row)">
              {{ statusActionLabel(row.status) }}
            </el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty :description="keyword ? '没有匹配的课程' : '还没有课程，先新建一门吧'" :image-size="72" />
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

    <el-dialog v-model="createVisible" title="新建课程" width="560px" append-to-body>
      <el-form ref="createRef" :model="createForm" :rules="createRules" label-position="top">
        <el-form-item label="课程编号" prop="code">
          <el-input v-model="createForm.code" placeholder="例如 C-STUDY-01，创建后不可修改" maxlength="60" />
        </el-form-item>
        <el-form-item label="课程标题" prop="title">
          <el-input v-model="createForm.title" placeholder="例如 高效学习法：从笔记到复盘" maxlength="200" show-word-limit />
        </el-form-item>
        <el-form-item label="课程简介" prop="description">
          <el-input v-model="createForm.description" type="textarea" :rows="4" placeholder="说明课程适合谁、会学到什么" maxlength="10000" show-word-limit />
        </el-form-item>
        <el-form-item label="封面地址（可选）" prop="cover">
          <el-input v-model="createForm.cover" placeholder="留空使用品牌色 CSS 封面；也可填 /covers/xxx.svg 或 HTTPS 图片" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="createSubmitting" @click="submitCreate">创建课程</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editVisible" title="编辑课程" width="560px" append-to-body>
      <el-form ref="editRef" :model="editForm" :rules="editRules" label-position="top">
        <el-form-item label="课程标题" prop="title">
          <el-input v-model="editForm.title" maxlength="200" show-word-limit />
        </el-form-item>
        <el-form-item label="课程简介" prop="description">
          <el-input v-model="editForm.description" type="textarea" :rows="5" maxlength="10000" show-word-limit />
        </el-form-item>
        <el-form-item label="封面地址" prop="cover">
          <el-input v-model="editForm.cover" placeholder="留空使用品牌色 CSS 封面" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="editSubmitting" @click="submitEdit">保存修改</el-button>
      </template>
    </el-dialog>

    <LessonDrawer v-model="lessonVisible" :course="lessonCourse" />
  </div>
</template>
