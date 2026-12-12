<script setup lang="ts">
import { computed } from 'vue'
import { NIcon, NProgress, NTag } from 'naive-ui'
import { ArrowForwardOutline, PlayCircleOutline, TimeOutline } from '@vicons/ionicons5'
import type { Course } from '@hw/shared/types'
import { formatDuration, progressPercent } from '@hw/shared/utils'
import CourseCover from './CourseCover.vue'

const props = defineProps<{
  course: Course
  to?: string
  actionLabel?: string
  showProgress?: boolean
  eager?: boolean
}>()

const lessonCount = computed(() => props.course.lessons?.length || 0)
const totalDuration = computed(() =>
  (props.course.lessons || []).reduce((sum, lesson) => sum + (lesson.duration || 0), 0)
)
const progress = computed(() => {
  const records = props.course.progress || []
  if (!records.length) return 0
  const total = (props.course.lessons || []).reduce((sum, lesson) => sum + (lesson.duration || 0), 0)
  if (!total) return 0
  const watched = records.reduce((sum, record) => {
    const lesson = (props.course.lessons || []).find((item) => item.id === record.lesson_id)
    if (!lesson) return sum
    return sum + Math.min(record.position_seconds, lesson.duration)
  }, 0)
  return Math.min(100, Math.round((watched / total) * 100))
})
</script>

<template>
  <router-link :to="to || `/courses/${course.id}`" class="course-card hover-lift">
    <CourseCover :title="course.title" :cover="course.cover" :eager="eager" />
    <div class="course-card__body">
      <div class="course-card__meta">
        <n-tag size="small" :bordered="false" type="success">
          {{ lessonCount }} 个课时
        </n-tag>
        <span class="course-card__duration">
          <n-icon :component="TimeOutline" :size="13" />
          {{ formatDuration(totalDuration) }}
        </span>
      </div>
      <h3>{{ course.title }}</h3>
      <p>{{ course.description }}</p>
      <div v-if="showProgress && progress > 0" class="course-card__progress">
        <div class="course-card__progress-label">
          <span>学习进度</span>
          <strong>{{ progress }}%</strong>
        </div>
        <n-progress
          type="line"
          :percentage="progress"
          :show-indicator="false"
          :height="6"
          color="#0071e3"
          rail-color="#e8f2ff"
        />
      </div>
      <div class="course-card__footer">
        <span class="course-card__action">
          <n-icon :component="showProgress && progress > 0 ? PlayCircleOutline : ArrowForwardOutline" :size="15" />
          {{ actionLabel || '查看课程' }}
        </span>
        <span class="course-card__code">{{ course.code }}</span>
      </div>
    </div>
  </router-link>
</template>

<style scoped>
.course-card {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  padding: 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.course-card__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  padding: 16px 8px 8px;
}

.course-card__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.course-card__duration {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--text-tertiary);
  font-size: 12px;
}

.course-card h3 {
  margin-top: 12px;
  font-size: 17px;
  font-weight: 680;
  line-height: 1.45;
}

.course-card p {
  display: -webkit-box;
  overflow: hidden;
  margin-top: 8px;
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.75;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.course-card__progress {
  margin-top: 16px;
}

.course-card__progress-label {
  display: flex;
  justify-content: space-between;
  margin-bottom: 6px;
  color: var(--text-tertiary);
  font-size: 11px;
}

.course-card__progress-label strong {
  color: var(--brand-600);
  font-size: 11px;
}

.course-card__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: auto;
  padding-top: 16px;
}

.course-card__action {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--brand-700);
  font-size: 13px;
  font-weight: 650;
}

.course-card__code {
  color: var(--text-tertiary);
  font-size: 10px;
  letter-spacing: 0.08em;
}
</style>
