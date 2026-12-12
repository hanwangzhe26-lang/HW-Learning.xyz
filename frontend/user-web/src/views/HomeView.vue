<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NCollapse, NCollapseItem, NIcon } from 'naive-ui'
import {
  ArrowForwardOutline,
  CheckmarkCircleOutline,
  CompassOutline,
  ShieldCheckmarkOutline,
  SparklesOutline
} from '@vicons/ionicons5'
import CourseCard from '@/components/CourseCard.vue'
import CourseCover from '@/components/CourseCover.vue'
import LoadingSkeleton from '@/components/LoadingSkeleton.vue'
import StatePanel from '@/components/StatePanel.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useAuthStore } from '@/stores/auth'
import { formatDuration } from '@hw/shared/utils'

const router = useRouter()
const catalog = useCatalogStore()
const auth = useAuthStore()

const featured = computed(() => catalog.courses.slice(0, 3))
const firstCourse = computed(() => catalog.courses[0])
const featuredDuration = computed(() =>
  (firstCourse.value?.lessons || []).reduce((sum, lesson) => sum + (lesson.duration || 0), 0)
)
const totalLessons = computed(() =>
  catalog.courses.reduce((sum, course) => sum + (course.lessons?.length || 0), 0)
)
const totalDuration = computed(() =>
  catalog.courses.reduce(
    (sum, course) =>
      sum + (course.lessons || []).reduce((inner, lesson) => inner + (lesson.duration || 0), 0),
    0
  )
)

const steps = [
  {
    icon: CompassOutline,
    title: '找到适合你的课',
    description: '按主题浏览课程，先看目录和课时安排，再决定投入时间。'
  },
  {
    icon: SparklesOutline,
    title: '兑换后立即开学',
    description: '输入购买渠道交付的兑换码，课程会出现在「我的学习」里。'
  },
  {
    icon: CheckmarkCircleOutline,
    title: '进度自动保存',
    description: '看到一半离开也没关系，下次从上次停下的位置继续。'
  }
]

const faqs = [
  {
    title: '兑换码从哪里来？',
    question: '兑换码从哪里来？',
    answer:
      '兑换码由购买渠道在订单核验后交付。本站不自动发送兑换码，也不会通过非订单渠道索要账号密码。'
  },
  {
    title: '课程可以看多久？',
    question: '课程可以看多久？',
    answer:
      '在课程权益有效期内可以反复学习。具体有效期以兑换时的权益记录为准；如遇权限问题，请联系运营人员核对订单。'
  },
  {
    title: '为什么播放时提示已有会话？',
    question: '为什么播放时提示已有会话？',
    answer:
      '同一账号同一时间只允许一个播放会话。若在另一台设备打开过，页面会提示你结束旧会话后继续。'
  },
  {
    title: '退款后还能继续看吗？',
    question: '退款后还能继续看吗？',
    answer:
      '退款按订单行处理，对应权益会被撤销。若同一课程还有另一笔独立有效购买，那笔权益不受影响。'
  }
]

onMounted(() => {
  if (!catalog.courses.length) catalog.loadCourses(1, '')
})
</script>

<template>
  <div class="home">
    <section class="hero">
      <div class="container hero__inner">
        <div class="hero__copy rise-in">
          <span class="eyebrow">HW Learning · 大学生成长课程</span>
          <h1>
            学得更清楚，<br />
            也更从容一点。
          </h1>
          <p>
            弘文寰宇把课程、练习与复盘放在同一个学习空间里。没有信息噪音，只有清晰的目录、可执行的节奏和看得见的进步。
          </p>
          <div class="hero__actions">
            <n-button type="primary" size="large" @click="router.push('/courses')">
              浏览课程
              <template #icon>
                <n-icon :component="ArrowForwardOutline" />
              </template>
            </n-button>
            <n-button size="large" quaternary @click="router.push(auth.isLoggedIn ? '/redeem' : '/auth/register')">
              {{ auth.isLoggedIn ? '兑换课程' : '免费注册' }}
            </n-button>
          </div>
          <div class="hero__trust">
            <div>
              <strong class="numeric">{{ catalog.total || '—' }}</strong>
              <span>门在架课程</span>
            </div>
            <div>
              <strong class="numeric">{{ totalLessons || '—' }}</strong>
              <span>个可学习课时</span>
            </div>
            <div>
              <strong>PC</strong>
              <span>清晰的大屏学习体验</span>
            </div>
          </div>
        </div>

        <div class="hero__stage rise-in rise-in--delay-2">
          <router-link
            class="hero-feature"
            :to="firstCourse ? `/courses/${firstCourse.id}` : '/courses'"
            :aria-label="firstCourse ? `查看课程：${firstCourse.title}` : '浏览课程'"
          >
            <div class="hero-feature__media">
              <CourseCover
                :title="firstCourse?.title || '弘文寰宇课程'"
                :cover="firstCourse?.cover"
                size="lg"
                eager
              />
              <span class="hero-feature__badge">本期推荐</span>
            </div>
            <div class="hero-feature__body">
              <div class="hero-feature__meta">
                <span>{{ firstCourse?.lessons?.length || 0 }} 个课时</span>
                <span>{{ formatDuration(featuredDuration) }}</span>
                <span>{{ firstCourse?.code || 'HW LEARNING' }}</span>
              </div>
              <h2>{{ firstCourse?.title || '从一门真正想学的课开始' }}</h2>
              <p>{{ firstCourse?.description || '课程发布后会出现在这里。' }}</p>
              <span class="hero-feature__cta">
                查看课程
                <n-icon :component="ArrowForwardOutline" :size="15" />
              </span>
              <div class="hero-feature__assurance">
                <n-icon :component="ShieldCheckmarkOutline" :size="15" />
                <span>学习进度自动保存 · 换设备登录也能接着学</span>
              </div>
            </div>
          </router-link>
        </div>
      </div>
    </section>

    <section class="page-section">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">Featured courses</span>
            <h2 class="section-title">从一门真正想学的课开始</h2>
            <p class="section-lead">
              每门课都按“理解问题 → 建立方法 → 动手练习 → 复盘迁移”组织，适合在课余时间稳定推进。
            </p>
          </div>
          <n-button quaternary @click="router.push('/courses')">
            全部课程
            <template #icon>
              <n-icon :component="ArrowForwardOutline" />
            </template>
          </n-button>
        </div>

        <LoadingSkeleton v-if="catalog.loading && !catalog.courses.length" :rows="3" />
        <StatePanel
          v-else-if="catalog.error"
          variant="error"
          title="课程暂时没有加载出来"
          :description="catalog.error"
          action-label="重新加载"
          @action="catalog.loadCourses(1, '')"
        />
        <div v-else-if="featured.length" class="course-grid">
          <CourseCard
            v-for="(course, index) in featured"
            :key="course.id"
            :course="course"
            :eager="index < 3"
            :action-label="auth.isLoggedIn ? '查看并学习' : '查看课程'"
          />
        </div>
        <StatePanel
          v-else
          title="课程正在准备中"
          description="课程发布后会出现在这里。你可以稍后再来，或先注册账号等待开课。"
          action-label="去注册"
          @action="router.push('/auth/register')"
        />
      </div>
    </section>

    <section class="page-section how">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">How it works</span>
            <h2 class="section-title">简单三步，把学习接上</h2>
          </div>
          <p class="how__note">不需要复杂配置，兑换后就能开始。</p>
        </div>
        <div class="how__grid">
          <article v-for="(step, index) in steps" :key="step.title" class="how__card">
            <span class="how__index numeric">0{{ index + 1 }}</span>
            <span class="how__icon">
              <n-icon :component="step.icon" :size="22" />
            </span>
            <h3>{{ step.title }}</h3>
            <p>{{ step.description }}</p>
          </article>
        </div>
      </div>
    </section>

    <section class="page-section">
      <div class="container cta">
        <div class="cta__copy">
          <span class="eyebrow cta__eyebrow">Ready when you are</span>
          <h2>已经有兑换码？<br />现在就把课程开起来。</h2>
          <p>兑换后课程会进入「我的学习」，学习进度自动保存，随时可以继续。</p>
          <div class="cta__actions">
            <n-button type="primary" size="large" @click="router.push(auth.isLoggedIn ? '/redeem' : '/auth/login')">
              {{ auth.isLoggedIn ? '去兑换课程' : '登录后兑换' }}
            </n-button>
            <n-button ghost size="large" @click="router.push('/courses')">先看看课程</n-button>
          </div>
        </div>
        <div class="cta__aside">
          <div class="cta__stat">
            <strong class="numeric">{{ totalDuration ? Math.round(totalDuration / 60) : '—' }}</strong>
            <span>分钟课程内容</span>
          </div>
          <div class="cta__stat">
            <strong>1 : 1</strong>
            <span>账号与学习进度绑定</span>
          </div>
          <div class="cta__stat">
            <strong>95%</strong>
            <span>观看时长即完成判定</span>
          </div>
        </div>
      </div>
    </section>

    <section class="page-section faq">
      <div class="container faq__inner">
        <div class="faq__copy">
          <span class="eyebrow">FAQ</span>
          <h2 class="section-title">常见问题</h2>
          <p class="section-lead">
            还有没解决的问题？先登录后在个人中心查看登录记录，或联系运营人员核对订单与权益。
          </p>
        </div>
        <n-collapse class="faq__list" :default-expanded-names="['0']" arrow-placement="right">
          <n-collapse-item
            v-for="(item, index) in faqs"
            :key="item.title"
            :title="item.question"
            :name="String(index)"
          >
            <p class="faq__answer">{{ item.answer }}</p>
          </n-collapse-item>
        </n-collapse>
      </div>
    </section>
  </div>
</template>

<style scoped>
.home {
  overflow: hidden;
}

.hero {
  position: relative;
  padding: 64px 0 48px;
  background: linear-gradient(180deg, #fbfdff 0%, rgba(251, 253, 255, 0) 78%);
}

.hero::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at 88% 8%, rgba(0, 113, 227, 0.08), transparent 30%),
    radial-gradient(circle at 4% 92%, rgba(94, 92, 230, 0.07), transparent 30%),
    radial-gradient(rgba(29, 29, 31, 0.12) 0.7px, transparent 0.7px);
  background-size: auto, auto, 22px 22px;
  mask-image: linear-gradient(180deg, #000 0%, rgba(0, 0, 0, 0.6) 55%, transparent 100%);
  pointer-events: none;
}

.hero + .page-section {
  padding-top: 48px;
}

.hero__inner {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  align-items: center;
  gap: 64px;
}

.hero__copy h1 {
  margin-top: 18px;
  font-size: 54px;
  font-weight: 720;
  line-height: 1.16;
  letter-spacing: -0.035em;
}

.hero__copy > p {
  max-width: 560px;
  margin-top: 22px;
  color: var(--text-secondary);
  font-size: 16px;
  line-height: 1.9;
}

.hero__actions {
  display: flex;
  gap: 12px;
  margin-top: 30px;
}

.hero__trust {
  display: flex;
  gap: 40px;
  margin-top: 44px;
  padding-top: 24px;
  border-top: 1px solid var(--border);
}

.hero__trust div {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.hero__trust strong {
  color: var(--brand-700);
  font-size: 22px;
  font-weight: 700;
}

.hero__trust span {
  color: var(--text-tertiary);
  font-size: 11px;
}

.hero__stage {
  display: block;
  align-self: center;
  min-width: 0;
}

.hero-feature {
  display: block;
  overflow: hidden;
  padding: 0;
  border: 1px solid var(--border);
  border-radius: 24px;
  background: var(--surface);
  box-shadow: var(--shadow-raised);
  transition: transform 200ms ease, box-shadow 200ms ease, border-color 200ms ease;
}

.hero-feature:hover {
  transform: translateY(-4px);
  border-color: var(--brand-200);
  box-shadow: 0 4px 8px rgba(23, 37, 31, 0.05), 0 24px 56px rgba(23, 37, 31, 0.12);
}

.hero-feature__media {
  position: relative;
  overflow: hidden;
  border-radius: 23px 23px 0 0;
}

.hero-feature__media :deep(.course-cover) {
  border-radius: 23px 23px 0 0 !important;
}

.hero-feature__badge {
  position: absolute;
  top: 16px;
  left: 16px;
  z-index: 2;
  padding: 6px 10px;
  border: 1px solid rgba(255, 255, 255, 0.7);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--brand-600);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  backdrop-filter: blur(8px);
}

.hero-feature__body {
  padding: 18px 18px 16px;
}

.hero-feature__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 14px;
  color: var(--text-tertiary);
  font-size: 11px;
}

.hero-feature__meta span:last-child {
  margin-left: auto;
  letter-spacing: 0.08em;
}

.hero-feature__body h2 {
  margin-top: 10px;
  color: var(--text);
  font-size: 24px;
  line-height: 1.35;
}

.hero-feature__body p {
  display: -webkit-box;
  overflow: hidden;
  margin-top: 8px;
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.75;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.hero-feature__cta {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 16px;
  color: var(--brand-600);
  font-size: 13px;
  font-weight: 650;
}

.hero-feature__assurance {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  color: var(--text-tertiary);
  font-size: 10px;
}

.hero-feature__assurance .n-icon {
  color: var(--brand-600);
}

.hero-feature:hover .hero-feature__cta .n-icon {
  transform: translateX(3px);
}

.hero-feature__cta .n-icon {
  transition: transform 180ms ease;
}

.section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  margin-bottom: 32px;
}

.course-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}

.how {
  background: linear-gradient(180deg, var(--bg) 0%, #f5f5f7 100%);
}

.how__note {
  color: var(--text-tertiary);
  font-size: 12px;
}

.how__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
}

.how__card {
  position: relative;
  overflow: hidden;
  padding: 26px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.how__index {
  position: absolute;
  top: 18px;
  right: 22px;
  color: var(--brand-100);
  font-size: 46px;
  font-weight: 800;
  line-height: 1;
}

.how__icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: var(--brand-100);
  color: var(--brand-700);
}

.how__card h3 {
  margin-top: 18px;
  font-size: 17px;
}

.how__card p {
  margin-top: 8px;
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.8;
}

.cta {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 56px;
  padding: 52px;
  border-radius: 24px;
  background:
    radial-gradient(circle at 92% 10%, rgba(0, 113, 227, 0.26), transparent 30%),
    linear-gradient(135deg, var(--brand-800), var(--brand-900));
  color: #fff;
  box-shadow: var(--shadow-raised);
}

.cta__eyebrow {
  color: rgba(255, 255, 255, 0.58);
}

.cta h2 {
  margin-top: 14px;
  color: #fff;
  font-size: 34px;
  line-height: 1.35;
}

.cta p {
  max-width: 460px;
  margin-top: 14px;
  color: rgba(255, 255, 255, 0.64);
  font-size: 14px;
  line-height: 1.85;
}

.cta__actions {
  display: flex;
  gap: 12px;
  margin-top: 26px;
}

.cta__aside {
  display: grid;
  align-content: center;
  gap: 1px;
  overflow: hidden;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.12);
}

.cta__stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 18px 22px;
  background: rgba(255, 255, 255, 0.06);
}

.cta__stat strong {
  color: #fff;
  font-size: 24px;
  font-weight: 700;
}

.cta__stat span {
  color: rgba(255, 255, 255, 0.52);
  font-size: 11px;
}

.faq {
  padding-bottom: 0;
}

.faq__inner {
  display: grid;
  grid-template-columns: minmax(0, 0.8fr) minmax(0, 1.2fr);
  gap: 72px;
  padding-bottom: 72px;
}

.faq__list {
  padding: 8px 24px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.faq__answer {
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.85;
}

@media (max-width: 1280px) {
  .hero__inner {
    gap: 48px;
  }

  .hero__copy h1 {
    font-size: 46px;
  }

  .hero__stage {
    padding-left: 0;
  }

  .hero-feature__body h2 {
    font-size: 21px;
  }
}
</style>
