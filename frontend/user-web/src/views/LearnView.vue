<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NAlert, NButton, NIcon, NTag, useDialog, useMessage } from 'naive-ui'
import {
  ArrowBackOutline,
  CheckmarkCircleOutline,
  PlayCircleOutline
} from '@vicons/ionicons5'
import StatePanel from '@/components/StatePanel.vue'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import { useLearningStore } from '@/stores/learning'
import { fetchProgress } from '@/api/learning'
import { errorCode, errorMessage, formatDuration, progressPercent } from '@hw/shared/utils'
import type { Lesson } from '@hw/shared/types'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const catalog = useCatalogStore()
const learning = useLearningStore()
const message = useMessage()
const dialog = useDialog()

const courseId = computed(() => String(route.params.courseId))
const course = computed(() => catalog.detail)
const lessons = computed(() => course.value?.lessons || [])
const ownedCourse = computed(() => catalog.myCourses.find((entry) => entry.id === courseId.value))
const currentLessonId = ref(String(route.query.lesson || ''))
const currentLesson = computed(
  () => lessons.value.find((lesson) => lesson.id === currentLessonId.value) || lessons.value[0] || null
)
const completedIds = computed(
  () => new Set((ownedCourse.value?.progress || []).filter((item) => item.completed).map((item) => item.lesson_id))
)

const loading = ref(true)
const pageError = ref('')
const playError = ref('')
const starting = ref(false)
const videoRef = ref<HTMLVideoElement | null>(null)
const currentTime = ref(0)
const duration = ref(0)
const lastSavedAt = ref(0)
const savedHint = ref('进度会自动保存')

const mediaSrc = computed(() => learning.grant?.media_url || '')
const percent = computed(() => progressPercent(currentTime.value, duration.value || currentLesson.value?.duration || 0))

async function saveCurrentProgress() {
  if (!currentLesson.value) return
  const position = videoRef.value ? videoRef.value.currentTime : currentTime.value
  if (!position || position < 2) return
  lastSavedAt.value = Date.now()
  try {
    await learning.persistProgress(currentLesson.value.id, position)
    savedHint.value = '进度已保存'
  } catch {
    savedHint.value = '进度保存失败，稍后会重试'
  }
}

async function restoreProgress() {
  if (!currentLesson.value) return
  try {
    const progress = await fetchProgress(currentLesson.value.id)
    currentTime.value = progress.position_seconds
    duration.value = currentLesson.value.duration
    if (videoRef.value && progress.position_seconds > 0) {
      videoRef.value.currentTime = progress.position_seconds
    }
  } catch {
    currentTime.value = 0
  }
}

async function startPlayback(replaceExisting = false) {
  if (!currentLesson.value) return
  starting.value = true
  playError.value = ''
  try {
    await learning.start(currentLesson.value.id, replaceExisting)
    await nextTick()
    if (videoRef.value) {
      if (currentTime.value) videoRef.value.currentTime = currentTime.value
      try {
        await videoRef.value.play()
      } catch {
        // 浏览器可能阻止自动播放，保留控件由用户手动开始。
      }
    }
  } catch (error) {
    if (errorCode(error) === 'PLAY_CONFLICT') {
      dialog.warning({
        title: '已有播放会话',
        content: '同一账号同一时间只允许一个播放会话。是否结束旧会话并继续？',
        positiveText: '结束旧会话并继续',
        negativeText: '取消',
        onPositiveClick: () => startPlayback(true)
      })
    } else if (errorCode(error) === 'NO_ENTITLEMENT') {
      playError.value = '当前账号没有有效的课程权益，请先兑换课程或联系运营人员。'
    } else {
      playError.value = errorMessage(error, '播放授权失败，请稍后重试')
    }
  } finally {
    starting.value = false
  }
}

async function selectLesson(lesson: Lesson) {
  if (lesson.id === currentLesson.value?.id) return
  await saveCurrentProgress()
  await learning.end()
  currentLessonId.value = lesson.id
  router.replace({ query: { lesson: lesson.id } })
  currentTime.value = 0
  await restoreProgress()
  await startPlayback()
}

function onLoadedMetadata() {
  if (!videoRef.value) return
  duration.value = videoRef.value.duration || currentLesson.value?.duration || 0
  if (currentTime.value > 0) videoRef.value.currentTime = currentTime.value
}

function onTimeUpdate() {
  if (!videoRef.value) return
  currentTime.value = videoRef.value.currentTime
  if (Date.now() - lastSavedAt.value > 15000) saveCurrentProgress()
}

function onEnded() {
  currentTime.value = duration.value
  saveCurrentProgress()
  message.success('本课时已播放完成')
}

async function load() {
  loading.value = true
  pageError.value = ''
  await catalog.loadCourse(courseId.value)
  if (!catalog.detail) {
    pageError.value = catalog.detailError || '课程不存在或暂未开放'
    loading.value = false
    return
  }
  await catalog.loadMyCourses()
  if (!currentLessonId.value) currentLessonId.value = lessons.value[0]?.id || ''
  await restoreProgress()
  loading.value = false
}

watch(
  () => route.query.lesson,
  (lessonId) => {
    if (lessonId && lessonId !== currentLessonId.value) {
      currentLessonId.value = String(lessonId)
      restoreProgress()
    }
  }
)

onBeforeUnmount(() => {
  saveCurrentProgress()
  learning.end()
})

onMounted(load)
</script>

<template>
  <div class="learn">
    <header class="learn__topbar">
      <button class="learn__back" type="button" @click="router.push(`/courses/${courseId}`)">
        <n-icon :component="ArrowBackOutline" :size="18" />
        返回课程
      </button>
      <div class="learn__title">
        <span class="learn__brand">弘文寰宇</span>
        <strong>{{ course?.title || '学习播放' }}</strong>
      </div>
      <div class="learn__user">
        <span>{{ auth.username }}</span>
        <small>{{ auth.publicCode }}</small>
      </div>
    </header>

    <div v-if="loading" class="learn__loading">
      <div class="learn__loading-player"></div>
      <div class="learn__loading-side"></div>
    </div>

    <div v-else-if="pageError || !course" class="learn__state">
      <StatePanel
        variant="error"
        title="课程没有加载出来"
        :description="pageError"
        action-label="返回课程广场"
        @action="router.push('/courses')"
      />
    </div>

    <div v-else-if="!ownedCourse" class="learn__state">
      <StatePanel
        title="当前账号尚未开通这门课程"
        description="兑换课程后即可进入完整播放与进度记录。如果你已经购买，请使用渠道交付的兑换码开通。"
        action-label="去兑换课程"
        @action="router.push('/redeem')"
      />
    </div>

    <main v-else class="learn__main">
      <section class="stage">
        <div class="stage__head">
          <div>
            <span class="stage__eyebrow">Now learning</span>
            <h1>{{ currentLesson?.title || '选择课时开始学习' }}</h1>
          </div>
          <div class="stage__meta">
            <n-tag v-if="currentLesson" size="small" :bordered="false" type="success">
              第 {{ currentLesson.sort_order }} 课
            </n-tag>
            <span>{{ formatDuration(currentLesson?.duration || 0) }}</span>
          </div>
        </div>

        <n-alert v-if="playError" type="error" :bordered="false" class="stage__alert">
          {{ playError }}
        </n-alert>

        <div class="player">
          <template v-if="learning.grant">
            <video
              ref="videoRef"
              class="player__video"
              :src="mediaSrc"
              controls
              playsinline
              preload="metadata"
              @loadedmetadata="onLoadedMetadata"
              @timeupdate="onTimeUpdate"
              @ended="onEnded"
            ></video>
            <div class="player__watermark">{{ learning.grant.watermark }}</div>
          </template>

          <template v-else>
            <div class="player__cover">
              <span class="player__cover-ring" aria-hidden="true"></span>
              <div class="player__cover-body">
                <span class="player__cover-label">Ready to learn</span>
                <h2>{{ currentLesson?.title || '选择课时开始学习' }}</h2>
                <p>点击开始后会申请播放授权，学习进度将自动保存。</p>
                <n-button type="primary" size="large" :loading="starting" @click="startPlayback(false)">
                  <template #icon>
                    <n-icon :component="PlayCircleOutline" />
                  </template>
                  开始播放
                </n-button>
              </div>
            </div>
          </template>
        </div>

        <div class="stage__foot">
          <div class="stage__progress">
            <span>{{ savedHint }}</span>
            <strong class="numeric">{{ percent }}%</strong>
          </div>
          <div class="stage__progressbar">
            <span :style="{ width: `${percent}%` }"></span>
          </div>
          <div class="stage__actions">
            <n-button v-if="learning.grant" size="small" quaternary @click="startPlayback(true)">
              重新申请授权
            </n-button>
            <n-button size="small" quaternary @click="saveCurrentProgress">立即保存进度</n-button>
          </div>
        </div>
      </section>

      <aside class="catalog">
        <div class="catalog__head">
          <div>
            <h2>课程目录</h2>
            <p>{{ lessons.length }} 个课时 · 按顺序学习</p>
          </div>
          <n-tag size="small" :bordered="false">{{ completedIds.size }}/{{ lessons.length }}</n-tag>
        </div>

        <ol class="catalog__list">
          <li v-for="(lesson, index) in lessons" :key="lesson.id">
            <button
              type="button"
              class="catalog__item"
              :class="{ 'catalog__item--active': lesson.id === currentLesson?.id }"
              @click="selectLesson(lesson)"
            >
              <span class="catalog__index numeric">
                <n-icon
                  v-if="completedIds.has(lesson.id)"
                  :component="CheckmarkCircleOutline"
                  :size="16"
                />
                <template v-else>{{ String(index + 1).padStart(2, '0') }}</template>
              </span>
              <span class="catalog__body">
                <strong>{{ lesson.title }}</strong>
                <small>{{ formatDuration(lesson.duration) }}</small>
              </span>
              <n-icon :component="PlayCircleOutline" :size="16" class="catalog__play" />
            </button>
          </li>
        </ol>

        <div class="catalog__note">
          <strong>学习提示</strong>
          <p>进度每 15 秒自动保存。离开页面或切换课时前，也会尝试保存一次。</p>
        </div>
      </aside>
    </main>
  </div>
</template>

<style scoped>
.learn {
  min-height: 100vh;
  background: var(--bg);
  color: var(--text);
}

.learn__topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 24px;
  height: 66px;
  padding: 0 32px;
  border-bottom: 1px solid var(--border);
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(16px);
}

.learn__back {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 8px 12px;
  border: 1px solid var(--border);
  border-radius: 9px;
  background: var(--surface);
  color: var(--text-secondary);
  font-size: 12px;
  cursor: pointer;
  transition: background 160ms ease, color 160ms ease;
}

.learn__back:hover {
  background: var(--brand-50);
  color: var(--text);
}

.learn__title {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.learn__brand {
  color: var(--brand-600);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
}

.learn__title strong {
  overflow: hidden;
  max-width: 48vw;
  color: var(--text);
  font-size: 14px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.learn__user {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  margin-left: auto;
}

.learn__user span {
  color: var(--text);
  font-size: 12px;
}

.learn__user small {
  color: var(--text-tertiary);
  font-size: 9px;
  letter-spacing: 0.06em;
}

.learn__main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 24px;
  max-width: 1440px;
  margin: 0 auto;
  padding: 24px 32px 48px;
}

.learn__loading {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 24px;
  max-width: 1440px;
  margin: 0 auto;
  padding: 24px 32px;
}

.learn__loading-player {
  aspect-ratio: 16 / 9;
  border-radius: 16px;
  background: #e8e8ed;
  animation: soft-pulse 1.4s ease infinite;
}

.learn__loading-side {
  height: 460px;
  border-radius: 16px;
  background: #e8e8ed;
  animation: soft-pulse 1.4s ease infinite;
}

.learn__state {
  max-width: 720px;
  margin: 80px auto;
  padding: 0 32px;
}

.stage {
  min-width: 0;
  padding: 22px;
  border: 1px solid var(--border);
  border-radius: 18px;
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.stage__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 16px;
}

.stage__eyebrow {
  color: var(--brand-600);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.stage__head h1 {
  margin-top: 6px;
  color: var(--text);
  font-size: 20px;
  font-weight: 620;
}

.stage__meta {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--text-secondary);
  font-size: 11px;
}

.stage__alert {
  margin-bottom: 14px;
}

.player {
  position: relative;
  overflow: hidden;
  aspect-ratio: 16 / 9;
  border-radius: 14px;
  background: #e8e8ed;
}

.player__video {
  width: 100%;
  height: 100%;
  background: var(--bg);
}

.player__watermark {
  position: absolute;
  right: 16px;
  bottom: 56px;
  padding: 5px 9px;
  border: 1px solid rgba(255, 255, 255, 0.45);
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.88);
  color: var(--text-secondary);
  font-size: 10px;
  letter-spacing: 0.06em;
  pointer-events: none;
}

.player__cover {
  position: relative;
  display: grid;
  height: 100%;
  place-items: center;
  overflow: hidden;
  background:
    radial-gradient(circle at 80% 16%, rgba(0, 113, 227, 0.12), transparent 32%),
    radial-gradient(circle at 12% 86%, rgba(94, 92, 230, 0.09), transparent 36%),
    linear-gradient(180deg, #f5f5f7, #e8f2ff);
}

.player__cover-ring {
  position: absolute;
  top: -22%;
  right: -8%;
  width: 52%;
  aspect-ratio: 1;
  border: 1px solid rgba(0, 0, 0, 0.05);
  border-radius: 50%;
  box-shadow: 0 0 0 40px rgba(255, 255, 255, 0.45), 0 0 0 80px rgba(255, 255, 255, 0.3);
}

.player__cover-body {
  position: relative;
  z-index: 1;
  max-width: 480px;
  padding: 24px;
  text-align: center;
}

.player__cover-label {
  color: var(--brand-600);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.2em;
  text-transform: uppercase;
}

.player__cover-body h2 {
  margin-top: 10px;
  color: var(--text);
  font-size: 24px;
  line-height: 1.4;
}

.player__cover-body p {
  margin-top: 10px;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.75;
}

.player__cover-body :deep(.n-button) {
  margin-top: 20px;
}

.stage__foot {
  margin-top: 16px;
}

.stage__progress {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--text-secondary);
  font-size: 11px;
}

.stage__progress strong {
  color: var(--text);
}

.stage__progressbar {
  overflow: hidden;
  height: 4px;
  margin-top: 7px;
  border-radius: 999px;
  background: #e8e8ed;
}

.stage__progressbar span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--brand-500);
  transition: width 300ms linear;
}

.stage__actions {
  display: flex;
  justify-content: flex-end;
  gap: 6px;
  margin-top: 10px;
}

.stage__actions :deep(.n-button) {
  color: var(--text-secondary);
}

.catalog {
  align-self: start;
  padding: 20px;
  border: 1px solid var(--border);
  border-radius: 18px;
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.catalog__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border);
}

.catalog__head h2 {
  color: var(--text);
  font-size: 16px;
}

.catalog__head p {
  margin-top: 4px;
  color: var(--text-tertiary);
  font-size: 10px;
}

.catalog__list {
  display: grid;
  gap: 6px;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.catalog__item {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 11px;
  padding: 11px;
  border: 1px solid transparent;
  border-radius: 11px;
  background: transparent;
  color: var(--text);
  text-align: left;
  cursor: pointer;
  transition: background 160ms ease, border-color 160ms ease;
}

.catalog__item:hover {
  background: var(--brand-50);
}

.catalog__item--active {
  border-color: #cce4ff;
  background: #e8f2ff;
}

.catalog__index {
  display: grid;
  flex: none;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--brand-50);
  color: var(--text-secondary);
  font-size: 9px;
  font-weight: 700;
}

.catalog__item--active .catalog__index {
  background: var(--brand-500);
  color: #fff;
}

.catalog__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.catalog__body strong {
  overflow: hidden;
  color: var(--text);
  font-size: 12px;
  font-weight: 550;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.catalog__body small {
  color: var(--text-tertiary);
  font-size: 10px;
}

.catalog__play {
  color: var(--text-tertiary);
}

.catalog__note {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

.catalog__note strong {
  color: var(--text-secondary);
  font-size: 11px;
}

.catalog__note p {
  margin-top: 5px;
  color: var(--text-tertiary);
  font-size: 10px;
  line-height: 1.7;
}
</style>
