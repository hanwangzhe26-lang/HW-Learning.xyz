<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NIcon, NTag } from 'naive-ui'
import {
  ArrowBackOutline,
  ArrowForwardOutline,
  CheckmarkCircleOutline,
  LockClosedOutline,
  PlayCircleOutline,
  TimeOutline
} from '@vicons/ionicons5'
import CourseCover from '@/components/CourseCover.vue'
import StatePanel from '@/components/StatePanel.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useAuthStore } from '@/stores/auth'
import { formatDuration } from '@hw/shared/utils'

const route = useRoute()
const router = useRouter()
const catalog = useCatalogStore()
const auth = useAuthStore()

const course = computed(() => catalog.detail)
const lessonCount = computed(() => course.value?.lessons?.length || 0)
const totalDuration = computed(() =>
  (course.value?.lessons || []).reduce((sum, lesson) => sum + (lesson.duration || 0), 0)
)
const owned = computed(() => {
  if (!course.value) return false
  return catalog.myCourses.some((entry) => entry.id === course.value?.id)
})
const firstLesson = computed(() => course.value?.lessons?.[0])

async function load() {
  await catalog.loadCourse(String(route.params.id))
  if (auth.isLoggedIn) {
    await catalog.loadMyCourses()
  }
}

function primaryAction() {
  if (!auth.isLoggedIn) {
    router.push({ name: 'login', query: { redirect: route.fullPath } })
    return
  }
  if (owned.value && firstLesson.value) {
    router.push({ name: 'learn', params: { courseId: course.value?.id }, query: { lesson: firstLesson.value.id } })
    return
  }
  router.push('/redeem')
}

onMounted(load)
watch(() => route.params.id, load)
</script>

<template>
  <div class="detail-page">
    <div class="container detail-page__back">
      <n-button quaternary size="small" @click="router.push('/courses')">
        <template #icon>
          <n-icon :component="ArrowBackOutline" />
        </template>
        返回课程广场
      </n-button>
    </div>

    <div v-if="catalog.detailLoading" class="container detail-loading">
      <div class="detail-loading__cover"></div>
      <div class="detail-loading__body">
        <div class="detail-loading__line detail-loading__line--lg"></div>
        <div class="detail-loading__line"></div>
        <div class="detail-loading__line detail-loading__line--sm"></div>
      </div>
    </div>

    <div v-else-if="catalog.detailError || !course" class="container">
      <StatePanel
        variant="error"
        title="课程不存在或暂未开放"
        :description="catalog.detailError || '课程可能已下架，或链接不正确。'"
        action-label="看看其他课程"
        @action="router.push('/courses')"
      />
    </div>

    <template v-else>
      <section class="container detail-hero">
        <div class="detail-hero__cover">
          <CourseCover :title="course.title" :cover="course.cover" size="lg" eager />
        </div>
        <div class="detail-hero__body">
          <div class="detail-hero__tags">
            <n-tag size="small" :bordered="false" type="success">在架课程</n-tag>
            <n-tag v-if="owned" size="small" :bordered="false" type="warning">已开通</n-tag>
            <span class="detail-hero__code">{{ course.code }}</span>
          </div>
          <h1>{{ course.title }}</h1>
          <p>{{ course.description }}</p>
          <div class="detail-hero__facts">
            <span><n-icon :component="PlayCircleOutline" /> {{ lessonCount }} 个课时</span>
            <span><n-icon :component="TimeOutline" /> 共 {{ formatDuration(totalDuration) }}</span>
            <span><n-icon :component="CheckmarkCircleOutline" /> 进度自动保存</span>
          </div>
          <div class="detail-hero__actions">
            <n-button type="primary" size="large" @click="primaryAction">
              {{ owned ? '继续学习' : auth.isLoggedIn ? '兑换后学习' : '登录后学习' }}
              <template #icon>
                <n-icon :component="owned ? PlayCircleOutline : ArrowForwardOutline" />
              </template>
            </n-button>
            <n-button v-if="!owned" size="large" quaternary @click="router.push('/redeem')">
              我有兑换码
            </n-button>
          </div>
          <p v-if="!owned" class="detail-hero__hint">
            <n-icon :component="LockClosedOutline" :size="14" />
            {{ auth.isLoggedIn ? '当前账号尚未开通这门课程，兑换成功后即可播放。' : '登录并兑换课程后，可进入完整播放与进度记录。' }}
          </p>
        </div>
      </section>

      <section class="container detail-content">
        <div class="detail-content__main">
          <article class="detail-card">
            <h2>课程简介</h2>
            <p>{{ course.description }}</p>
            <div class="detail-card__points">
              <div>
                <strong>适合谁</strong>
                <span>希望建立稳定学习方法、需要把输入转化为输出的大学生。</span>
              </div>
              <div>
                <strong>怎么学</strong>
                <span>按课时顺序推进，每节课后留出 10 分钟做一次小复盘。</span>
              </div>
              <div>
                <strong>学完会怎样</strong>
                <span>拥有一套能反复使用的方法，而不是一次性听完就忘。</span>
              </div>
            </div>
          </article>

          <article class="detail-card">
            <div class="detail-card__head">
              <h2>课程目录</h2>
              <span class="muted">{{ lessonCount }} 个课时</span>
            </div>
            <ol v-if="course.lessons?.length" class="lesson-list">
              <li v-for="(lesson, index) in course.lessons" :key="lesson.id">
                <span class="lesson-list__index numeric">{{ String(index + 1).padStart(2, '0') }}</span>
                <div class="lesson-list__body">
                  <strong>{{ lesson.title }}</strong>
                  <small>{{ formatDuration(lesson.duration) }}</small>
                </div>
                <n-icon
                  :component="owned ? PlayCircleOutline : LockClosedOutline"
                  :size="17"
                  class="lesson-list__icon"
                />
              </li>
            </ol>
            <StatePanel
              v-else
              title="课时正在整理"
              description="课程目录尚未开放，稍后再来看看。"
            />
          </article>
        </div>

        <aside class="detail-aside">
          <div class="detail-card detail-card--sticky">
            <h3>学习说明</h3>
            <ul>
              <li><span>01</span> 兑换码由购买渠道核验订单后交付</li>
              <li><span>02</span> 同一账号同一时间仅允许一个播放会话</li>
              <li><span>03</span> 观看时长达到 95% 即记录为已完成</li>
              <li><span>04</span> 退款按订单行撤销对应课程权益</li>
            </ul>
            <n-button block secondary type="primary" @click="primaryAction">
              {{ owned ? '进入学习' : '去兑换课程' }}
            </n-button>
          </div>
        </aside>
      </section>
    </template>
  </div>
</template>

<style scoped>
.detail-page {
  padding-bottom: var(--space-8);
}

.detail-page__back {
  padding-top: 20px;
  padding-bottom: 8px;
}

.detail-hero {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
  gap: 48px;
  padding-top: 28px;
  padding-bottom: 52px;
}

.detail-hero__cover {
  align-self: start;
}

.detail-hero__body h1 {
  margin-top: 16px;
  font-size: 38px;
  font-weight: 720;
  line-height: 1.28;
  letter-spacing: -0.03em;
}

.detail-hero__tags {
  display: flex;
  align-items: center;
  gap: 10px;
}

.detail-hero__code {
  margin-left: auto;
  color: var(--text-tertiary);
  font-size: 10px;
  letter-spacing: 0.12em;
}

.detail-hero__body > p {
  margin-top: 18px;
  color: var(--text-secondary);
  font-size: 15px;
  line-height: 1.9;
}

.detail-hero__facts {
  display: flex;
  flex-wrap: wrap;
  gap: 22px;
  margin-top: 22px;
  padding: 16px 0;
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
}

.detail-hero__facts span {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--text-secondary);
  font-size: 12px;
}

.detail-hero__facts .n-icon {
  color: var(--brand-600);
}

.detail-hero__actions {
  display: flex;
  gap: 12px;
  margin-top: 26px;
}

.detail-hero__hint {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 14px;
  color: var(--text-tertiary);
  font-size: 12px;
}

.detail-content {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.75fr);
  gap: 28px;
  align-items: start;
}

.detail-content__main {
  display: grid;
  gap: 24px;
}

.detail-card {
  padding: 28px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.detail-card h2 {
  font-size: 20px;
}

.detail-card h3 {
  font-size: 16px;
}

.detail-card > p {
  margin-top: 14px;
  color: var(--text-secondary);
  font-size: 14px;
  line-height: 1.9;
}

.detail-card__points {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin-top: 24px;
}

.detail-card__points div {
  padding: 16px;
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.detail-card__points strong {
  display: block;
  color: var(--brand-700);
  font-size: 12px;
}

.detail-card__points span {
  display: block;
  margin-top: 7px;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.75;
}

.detail-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.lesson-list {
  display: grid;
  gap: 8px;
  margin: 20px 0 0;
  padding: 0;
  list-style: none;
}

.lesson-list li {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.lesson-list__index {
  color: var(--brand-500);
  font-size: 11px;
  font-weight: 700;
}

.lesson-list__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
}

.lesson-list__body strong {
  font-size: 13px;
  font-weight: 600;
}

.lesson-list__body small {
  color: var(--text-tertiary);
  font-size: 11px;
}

.lesson-list__icon {
  color: var(--text-tertiary);
}

.detail-card--sticky {
  position: sticky;
  top: 96px;
}

.detail-card--sticky ul {
  display: grid;
  gap: 14px;
  margin: 18px 0 22px;
  padding: 0;
  list-style: none;
}

.detail-card--sticky li {
  display: flex;
  gap: 10px;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.7;
}

.detail-card--sticky li span {
  color: var(--accent-500);
  font-size: 10px;
  font-weight: 700;
}

.detail-loading {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
  gap: 48px;
  padding: 40px 0;
}

.detail-loading__cover {
  aspect-ratio: 16 / 9;
  border-radius: var(--radius-lg);
  background: #f5f5f7;
  animation: soft-pulse 1.4s ease infinite;
}

.detail-loading__body {
  padding-top: 20px;
}

.detail-loading__line {
  width: 100%;
  height: 14px;
  margin-bottom: 14px;
  border-radius: 999px;
  background: #f5f5f7;
  animation: soft-pulse 1.4s ease infinite;
}

.detail-loading__line--lg {
  width: 70%;
  height: 32px;
}

.detail-loading__line--sm {
  width: 45%;
}
</style>
