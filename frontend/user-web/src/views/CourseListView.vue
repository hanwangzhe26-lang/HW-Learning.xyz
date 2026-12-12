<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NIcon, NInput, NPagination } from 'naive-ui'
import { SearchOutline } from '@vicons/ionicons5'
import CourseCard from '@/components/CourseCard.vue'
import LoadingSkeleton from '@/components/LoadingSkeleton.vue'
import StatePanel from '@/components/StatePanel.vue'
import { useCatalogStore } from '@/stores/catalog'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const catalog = useCatalogStore()
const auth = useAuthStore()

const keyword = ref(String(route.query.q || ''))
const page = ref(Number(route.query.p || 1) || 1)
const pageCount = computed(() => Math.max(1, Math.ceil(catalog.total / 12)))

function syncUrl() {
  router.replace({
    query: {
      ...(keyword.value ? { q: keyword.value } : {}),
      ...(page.value > 1 ? { p: String(page.value) } : {})
    }
  })
}

function search() {
  page.value = 1
  syncUrl()
  catalog.loadCourses(1, keyword.value.trim())
}

function changePage(next: number) {
  page.value = next
  syncUrl()
  catalog.loadCourses(next, keyword.value.trim())
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

watch(
  () => route.query,
  (query) => {
    const q = String(query.q || '')
    const p = Number(query.p || 1) || 1
    if (q !== keyword.value || p !== page.value) {
      keyword.value = q
      page.value = p
      catalog.loadCourses(p, q)
    }
  }
)

onMounted(() => {
  catalog.loadCourses(page.value, keyword.value.trim())
})
</script>

<template>
  <div class="course-list-page">
    <section class="page-head">
      <div class="container">
        <span class="eyebrow">Course library</span>
        <h1>课程广场</h1>
        <p>
          按主题浏览在架课程，先看目录与课时安排，再决定投入时间。已购买或兑换的课程会出现在「我的学习」。
        </p>
      </div>
    </section>

    <section class="container course-list">
      <div class="course-list__toolbar">
        <div class="course-list__search">
          <n-input
            v-model:value="keyword"
            clearable
            placeholder="搜索课程标题，例如「学习法」"
            @keyup.enter="search"
          >
            <template #prefix>
              <n-icon :component="SearchOutline" :size="16" />
            </template>
          </n-input>
          <n-button type="primary" @click="search">搜索</n-button>
        </div>
        <div class="course-list__result">
          共 <strong class="numeric">{{ catalog.total }}</strong> 门课程
          <span v-if="keyword">· 关键词「{{ keyword }}」</span>
        </div>
      </div>

      <LoadingSkeleton v-if="catalog.loading && !catalog.courses.length" :rows="3" />
      <StatePanel
        v-else-if="catalog.error"
        variant="error"
        title="课程没有加载出来"
        :description="catalog.error"
        action-label="重新加载"
        @action="catalog.loadCourses(page, keyword.trim())"
      />
      <template v-else-if="catalog.courses.length">
        <div class="course-grid">
          <CourseCard
            v-for="(course, index) in catalog.courses"
            :key="course.id"
            :course="course"
            :eager="index < 3"
            :action-label="auth.isLoggedIn ? '查看并学习' : '查看课程'"
          />
        </div>
        <div v-if="pageCount > 1" class="course-list__pagination">
          <n-pagination
            :page="page"
            :page-count="pageCount"
            :page-slot="7"
            @update:page="changePage"
          />
        </div>
      </template>
      <StatePanel
        v-else
        :title="keyword ? '没有找到匹配的课程' : '课程正在准备中'"
        :description="
          keyword
            ? '试试更短的关键词，或清空搜索查看全部在架课程。'
            : '课程发布后会出现在这里。你可以先注册账号，开课后会更容易找到。'
        "
        :action-label="keyword ? '清空搜索' : '去注册'"
        @action="
          keyword
            ? ((keyword = ''), (page = 1), syncUrl(), catalog.loadCourses(1, ''))
            : router.push('/auth/register')
        "
      />
    </section>
  </div>
</template>

<style scoped>
.course-list-page {
  padding-bottom: var(--space-8);
}

.page-head {
  padding: 64px 0 40px;
  background: linear-gradient(180deg, #ffffff, var(--bg));
}

.page-head h1 {
  margin-top: 14px;
  font-size: 42px;
  font-weight: 720;
  letter-spacing: -0.03em;
}

.page-head p {
  max-width: 620px;
  margin-top: 14px;
  color: var(--text-secondary);
  font-size: 15px;
  line-height: 1.85;
}

.course-list {
  padding-top: 8px;
}

.course-list__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 26px;
  padding: 14px 18px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.course-list__search {
  display: flex;
  width: 100%;
  max-width: 480px;
  gap: 10px;
}

.course-list__result {
  color: var(--text-secondary);
  font-size: 12px;
  white-space: nowrap;
}

.course-list__result strong {
  color: var(--brand-700);
  font-size: 15px;
}

.course-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}

.course-list__pagination {
  display: flex;
  justify-content: center;
  margin-top: 40px;
}
</style>
