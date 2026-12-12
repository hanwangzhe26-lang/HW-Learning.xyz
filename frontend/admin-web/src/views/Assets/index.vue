<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { assetSourceUrl, deleteAsset, fetchAssets } from '@/api/admin'
import { uploadAssetInChunks } from '@/api/upload'
import type { VideoAsset } from '@hw/shared/types'
import { ASSET_STATE_LABELS, MAX_UPLOAD_BYTES } from '@hw/shared/constants'
import { errorMessage, formatDateTime, formatFileSize } from '@hw/shared/utils'

const rows = ref<VideoAsset[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref('')

const uploadVisible = ref(false)
const uploading = ref(false)
const uploadPercent = ref(0)
const uploadError = ref('')
const selectedFile = ref<File | null>(null)
const fileInput = ref<HTMLInputElement>()
const cancelSignal = ref({ cancelled: false })

function stateType(state: VideoAsset['state']): 'success' | 'warning' | 'danger' {
  if (state === 'ready') return 'success'
  if (state === 'uploaded') return 'warning'
  return 'danger'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchAssets({ p: page.value })
    rows.value = data.items
    total.value = data.total
  } catch (err) {
    error.value = errorMessage(err, '资产列表加载失败')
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

function openUpload() {
  uploadVisible.value = true
  uploadPercent.value = 0
  uploadError.value = ''
  selectedFile.value = null
  cancelSignal.value = { cancelled: false }
}

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  uploadError.value = ''
  if (!file) {
    selectedFile.value = null
    return
  }
  if (!file.name.toLowerCase().endsWith('.mp4') || (file.type && file.type !== 'video/mp4')) {
    uploadError.value = '只支持 MP4 视频文件'
    selectedFile.value = null
    return
  }
  if (file.size <= 0 || file.size > MAX_UPLOAD_BYTES) {
    uploadError.value = '视频大小必须在 1 字节至 500 MiB 之间'
    selectedFile.value = null
    return
  }
  selectedFile.value = file
}

async function startUpload() {
  if (!selectedFile.value) {
    uploadError.value = '请先选择一个 MP4 视频文件'
    return
  }
  uploading.value = true
  uploadError.value = ''
  uploadPercent.value = 0
  cancelSignal.value = { cancelled: false }
  try {
    await uploadAssetInChunks(
      selectedFile.value,
      (value) => {
        uploadPercent.value = value
      },
      cancelSignal.value
    )
    ElMessage.success('视频已上传并入库')
    uploadVisible.value = false
    await load()
  } catch (err) {
    if (cancelSignal.value.cancelled) {
      ElMessage.info('上传已取消')
    } else {
      uploadError.value = errorMessage(err, '视频上传失败，请重试')
    }
  } finally {
    uploading.value = false
  }
}

function cancelUpload() {
  if (!uploading.value) {
    uploadVisible.value = false
    return
  }
  cancelSignal.value.cancelled = true
}

function exportSource(row: VideoAsset) {
  window.open(assetSourceUrl(row.id), '_blank', 'noopener')
}

async function removeAsset(row: VideoAsset) {
  let reason = ''
  try {
    const result = await ElMessageBox.prompt(
      '删除后资产会标记为不可用，且无法恢复。请填写删除原因（至少 2 个字）。',
      '删除视频资产',
      {
        confirmButtonText: '确认删除',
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
    await deleteAsset(row.id, reason)
    ElMessage.success('资产已删除')
    await load()
  } catch (err) {
    ElMessage.error(errorMessage(err, '删除失败'))
  }
}

onMounted(load)
</script>

<template>
  <div class="admin-page">
    <div class="admin-page__head">
      <div class="admin-page__title">
        <h1>视频资产</h1>
        <p>上传 MP4 视频并关联课时。单文件上限 500 MiB，按 8 MiB 分片上传，支持进度与取消。</p>
      </div>
      <el-button type="primary" @click="openUpload">上传视频</el-button>
    </div>

    <div class="admin-panel">
      <div class="admin-toolbar">
        <div class="admin-toolbar__left">
          <span class="admin-muted">资产库共 {{ total }} 个视频</span>
        </div>
        <div class="admin-toolbar__right">
          <el-tag size="small" effect="plain">仅课程资产管理员可访问</el-tag>
        </div>
      </div>

      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" style="margin-bottom: 14px" />

      <el-table v-loading="loading" :data="rows" row-key="id" stripe>
        <el-table-column label="资产编号" width="130">
          <template #default="{ row }">
            <span class="admin-code">{{ row.id.slice(0, 8) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="大小" width="110">
          <template #default="{ row }">{{ formatFileSize(row.size_bytes) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="stateType(row.state)" effect="plain" size="small">
              {{ ASSET_STATE_LABELS[row.state as VideoAsset['state']] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="关联课时" width="100" align="center">
          <template #default="{ row }">
            <span :class="row.lesson_count ? '' : 'admin-muted'">{{ row.lesson_count ?? 0 }}</span>
          </template>
        </el-table-column>
        <el-table-column label="SHA-256" min-width="180">
          <template #default="{ row }">
            <span class="admin-code">{{ row.sha256.slice(0, 20) }}…</span>
          </template>
        </el-table-column>
        <el-table-column label="上传时间" width="160">
          <template #default="{ row }">
            <span class="admin-muted">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="exportSource(row)">导出源片</el-button>
            <el-button link type="danger" :disabled="(row.lesson_count || 0) > 0" @click="removeAsset(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
        <template #empty>
          <el-empty description="还没有视频资产，先上传一个 MP4" :image-size="72" />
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

    <el-dialog v-model="uploadVisible" title="上传视频" width="560px" :close-on-click-modal="!uploading" append-to-body>
      <div class="asset-upload">
        <input
          ref="fileInput"
          class="asset-upload__input"
          type="file"
          accept="video/mp4,.mp4"
          :disabled="uploading"
          @change="onFileChange"
        />
        <div class="asset-upload__box" :class="{ 'asset-upload__box--selected': selectedFile }">
          <strong>{{ selectedFile ? selectedFile.name : '选择 MP4 视频文件' }}</strong>
          <span v-if="selectedFile">{{ formatFileSize(selectedFile.size) }}</span>
          <span v-else>单文件不超过 500 MiB，上传后需要关联课时才能发布课程</span>
        </div>

        <el-alert v-if="uploadError" :title="uploadError" type="error" show-icon :closable="false" style="margin-top: 12px" />

        <div v-if="uploading || uploadPercent > 0" class="asset-upload__progress">
          <el-progress :percentage="uploadPercent" :status="uploadPercent === 100 ? 'success' : undefined" />
          <span>{{ uploading ? '正在上传，请保持页面打开…' : '上传完成' }}</span>
        </div>

        <p class="asset-upload__note">
          上传过程中会按 8 MiB 分片发送。取消上传会清理未完成的分片；已入库的资产可在列表中删除（需无课时关联）。
        </p>
      </div>
      <template #footer>
        <el-button @click="cancelUpload">{{ uploading ? '取消上传' : '关闭' }}</el-button>
        <el-button type="primary" :loading="uploading" :disabled="!selectedFile" @click="startUpload">
          开始上传
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.asset-upload__input {
  display: block;
  width: 100%;
  margin-bottom: 12px;
  color: #6e6e73;
  font-size: 12px;
}

.asset-upload__box {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 20px;
  border: 1px dashed #c7c7cc;
  border-radius: 10px;
  background: #f5f5f7;
  text-align: center;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.asset-upload__box--selected {
  border-color: #cce4ff;
  background: #f5f5f7;
}

.asset-upload__box strong {
  color: #1d1d1f;
  font-size: 13px;
  font-weight: 600;
}

.asset-upload__box span {
  color: #86868b;
  font-size: 10px;
  line-height: 1.6;
}

.asset-upload__progress {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 16px;
}

.asset-upload__progress span {
  color: #86868b;
  font-size: 10px;
}

.asset-upload__note {
  margin: 16px 0 0;
  padding-top: 12px;
  border-top: 1px solid #f5f5f7;
  color: #86868b;
  font-size: 10px;
  line-height: 1.7;
}
</style>
