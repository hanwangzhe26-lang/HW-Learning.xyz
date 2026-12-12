<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NForm,
  NFormItem,
  NIcon,
  NInput,
  NTabPane,
  NTabs,
  NTag,
  useDialog,
  useMessage
} from 'naive-ui'
import type { FormInst, FormRules } from 'naive-ui'
import {
  DesktopOutline,
  LogOutOutline,
  ShieldCheckmarkOutline,
  TimeOutline
} from '@vicons/ionicons5'
import CourseCard from '@/components/CourseCard.vue'
import LoadingSkeleton from '@/components/LoadingSkeleton.vue'
import StatePanel from '@/components/StatePanel.vue'
import { useAuthStore } from '@/stores/auth'
import { useCatalogStore } from '@/stores/catalog'
import { ROLE_LABELS } from '@hw/shared/constants'
import { errorMessage, formatDateTime, relativeTime } from '@hw/shared/utils'
import type { Role } from '@hw/shared/types'

const router = useRouter()
const auth = useAuthStore()
const catalog = useCatalogStore()
const message = useMessage()
const dialog = useDialog()

const tab = ref('courses')
const passwordFormRef = ref<FormInst | null>(null)
const passwordError = ref('')
const changing = ref(false)
const password = reactive({ old: '', next: '', confirm: '' })

const roleLabels = computed(() =>
  auth.roles.length ? auth.roles.map((role) => ROLE_LABELS[role as Role] || role) : ['学员']
)

const passwordRules: FormRules = {
  old: [{ required: true, message: '请输入当前密码', trigger: ['input', 'blur'] }],
  next: [
    { required: true, message: '请输入新密码', trigger: ['input', 'blur'] },
    { min: 6, max: 128, message: '新密码长度需为 6–128 位', trigger: ['input', 'blur'] }
  ],
  confirm: [
    { required: true, message: '请再次输入新密码', trigger: ['input', 'blur'] },
    {
      validator: (_rule, value: string) => {
        if (!value) return false
        return value === password.next
      },
      message: '两次输入的新密码不一致',
      trigger: ['input', 'blur']
    }
  ]
}

async function reload() {
  await Promise.all([catalog.loadMyCourses(), auth.loadSessions()])
}

async function submitPassword() {
  passwordError.value = ''
  try {
    await passwordFormRef.value?.validate()
  } catch {
    return
  }
  changing.value = true
  try {
    await auth.updatePassword({ old_password: password.old, new_password: password.next })
    message.success('密码已更新，请使用新密码重新登录')
    router.push({ name: 'login' })
  } catch (error) {
    passwordError.value = errorMessage(error, '修改密码失败，请核对当前密码')
  } finally {
    changing.value = false
  }
}

function confirmRevokeOthers() {
  dialog.warning({
    title: '撤销其他登录设备',
    content: '除当前设备外的其他登录会话会立即失效。确定继续吗？',
    positiveText: '确认撤销',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await auth.revokeOthers()
        message.success('其他登录设备已撤销')
      } catch (error) {
        message.error(errorMessage(error, '撤销失败，请稍后重试'))
      }
    }
  })
}

async function handleLogout() {
  await auth.signOut()
  message.success('已退出登录')
  router.push('/')
}

onMounted(reload)
</script>

<template>
  <div class="me-page">
    <section class="page-head">
      <div class="container">
        <span class="eyebrow">My learning space</span>
        <h1>个人中心</h1>
        <p>查看已开通的课程、管理账号密码与登录设备。学习记录与账号绑定，换设备登录后可继续。</p>
      </div>
    </section>

    <section class="container me">
      <aside class="account-card">
        <div class="account-card__top">
          <span class="account-card__avatar">{{ auth.username.slice(0, 1).toUpperCase() }}</span>
          <div>
            <strong>{{ auth.username }}</strong>
            <small>{{ auth.publicCode }}</small>
          </div>
        </div>
        <div class="account-card__tags">
          <n-tag size="small" :bordered="false" type="success">
            {{ auth.user?.status === 'active' ? '账号正常' : '账号已停用' }}
          </n-tag>
          <n-tag v-for="role in roleLabels" :key="role" size="small" :bordered="false">
            {{ role }}
          </n-tag>
        </div>
        <dl class="account-card__facts">
          <div>
            <dt>已开通课程</dt>
            <dd class="numeric">{{ catalog.myCourses.length }}</dd>
          </div>
          <div>
            <dt>登录设备</dt>
            <dd class="numeric">{{ auth.sessions.length }}</dd>
          </div>
        </dl>
        <n-button block quaternary @click="handleLogout">
          <template #icon>
            <n-icon :component="LogOutOutline" />
          </template>
          退出登录
        </n-button>
      </aside>

      <div class="me__main">
        <n-tabs v-model:value="tab" type="line" animated>
          <n-tab-pane name="courses" tab="我的课程">
            <div v-if="catalog.myLoading" class="me__loading">
              <LoadingSkeleton :rows="2" />
            </div>
            <StatePanel
              v-else-if="catalog.myError"
              variant="error"
              title="我的课程没有加载出来"
              :description="catalog.myError"
              action-label="重新加载"
              @action="catalog.loadMyCourses()"
            />
            <div v-else-if="catalog.myCourses.length" class="me__grid">
              <CourseCard
                v-for="course in catalog.myCourses"
                :key="course.id"
                :course="course"
                show-progress
                action-label="继续学习"
                :to="`/learn/${course.id}`"
              />
            </div>
            <StatePanel
              v-else
              title="还没有开通课程"
              description="如果你已经购买课程，请使用兑换码开通；也可以先去课程广场看看。"
              action-label="去兑换课程"
              @action="router.push('/redeem')"
            />
          </n-tab-pane>

          <n-tab-pane name="security" tab="账号安全">
            <div class="security">
              <div class="security__note">
                <n-icon :component="ShieldCheckmarkOutline" :size="20" />
                <div>
                  <strong>修改密码后需要重新登录</strong>
                  <p>为保护账号，修改密码会使当前所有登录会话失效。请使用新密码重新登录。</p>
                </div>
              </div>

              <n-alert v-if="passwordError" type="error" :bordered="false">
                {{ passwordError }}
              </n-alert>

              <n-form
                ref="passwordFormRef"
                :model="password"
                :rules="passwordRules"
                label-placement="top"
                class="security__form"
              >
                <n-form-item label="当前密码" path="old">
                  <n-input
                    v-model:value="password.old"
                    type="password"
                    show-password-on="click"
                    placeholder="请输入当前密码"
                    :input-props="{ autocomplete: 'current-password' }"
                  />
                </n-form-item>
                <n-form-item label="新密码" path="next">
                  <n-input
                    v-model:value="password.next"
                    type="password"
                    show-password-on="click"
                    placeholder="至少 6 位"
                    :input-props="{ autocomplete: 'new-password' }"
                  />
                </n-form-item>
                <n-form-item label="确认新密码" path="confirm">
                  <n-input
                    v-model:value="password.confirm"
                    type="password"
                    show-password-on="click"
                    placeholder="再次输入新密码"
                    :input-props="{ autocomplete: 'new-password' }"
                  />
                </n-form-item>
                <n-button type="primary" :loading="changing" @click="submitPassword">保存新密码</n-button>
              </n-form>
            </div>
          </n-tab-pane>

          <n-tab-pane name="sessions" tab="登录设备">
            <div class="sessions">
              <div class="sessions__head">
                <div>
                  <h3>当前登录设备</h3>
                  <p>如发现不认识的设备，建议立即撤销其他会话并修改密码。</p>
                </div>
                <n-button
                  secondary
                  type="warning"
                  :disabled="auth.sessions.length <= 1"
                  @click="confirmRevokeOthers"
                >
                  撤销其他设备
                </n-button>
              </div>

              <ul v-if="auth.sessions.length" class="session-list">
                <li v-for="session in auth.sessions" :key="session.id">
                  <span class="session-list__icon">
                    <n-icon :component="DesktopOutline" :size="18" />
                  </span>
                  <div class="session-list__body">
                    <div class="session-list__title">
                      <strong>{{ session.current ? '当前设备' : '其他设备' }}</strong>
                      <n-tag v-if="session.current" size="tiny" :bordered="false" type="success">正在使用</n-tag>
                    </div>
                    <small>
                      最近活跃 {{ relativeTime(session.last_seen_at) }} · 到期
                      {{ formatDateTime(session.expires_at) }}
                    </small>
                  </div>
                  <n-icon :component="TimeOutline" :size="16" class="session-list__time" />
                </li>
              </ul>
              <StatePanel v-else title="暂无登录记录" description="当前没有可显示的有效登录会话。" />
            </div>
          </n-tab-pane>
        </n-tabs>
      </div>
    </section>
  </div>
</template>

<style scoped>
.me-page {
  padding-bottom: var(--space-8);
}

.page-head {
  padding: 64px 0 36px;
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

.me {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 28px;
  align-items: start;
}

.account-card {
  position: sticky;
  top: 96px;
  padding: 24px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.account-card__top {
  display: flex;
  align-items: center;
  gap: 12px;
}

.account-card__avatar {
  display: grid;
  flex: none;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 14px;
  background: var(--brand-700);
  color: #fff;
  font-size: 18px;
  font-weight: 700;
}

.account-card__top div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.account-card__top strong {
  font-size: 15px;
}

.account-card__top small {
  color: var(--text-tertiary);
  font-size: 10px;
  letter-spacing: 0.06em;
}

.account-card__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 16px;
}

.account-card__facts {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1px;
  overflow: hidden;
  margin: 20px 0;
  border-radius: var(--radius-md);
  background: var(--border);
}

.account-card__facts div {
  padding: 14px;
  background: var(--surface-muted);
}

.account-card__facts dt {
  color: var(--text-tertiary);
  font-size: 11px;
}

.account-card__facts dd {
  margin: 4px 0 0;
  color: var(--brand-700);
  font-size: 22px;
  font-weight: 700;
}

.me__main {
  padding: 22px 26px 28px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.me__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  padding-top: 8px;
}

.me__loading {
  padding: 12px 0;
}

.security {
  display: grid;
  gap: 18px;
  max-width: 520px;
  padding-top: 8px;
}

.security__note {
  display: flex;
  gap: 12px;
  padding: 16px;
  border-radius: var(--radius-md);
  background: var(--brand-50);
  color: var(--brand-700);
}

.security__note strong {
  font-size: 13px;
}

.security__note p {
  margin-top: 4px;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.7;
}

.security__form :deep(.n-form-item) {
  margin-bottom: 4px;
}

.sessions {
  padding-top: 8px;
}

.sessions__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 18px;
}

.sessions__head h3 {
  font-size: 16px;
}

.sessions__head p {
  margin-top: 5px;
  color: var(--text-tertiary);
  font-size: 12px;
}

.session-list {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.session-list li {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.session-list__icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: var(--brand-100);
  color: var(--brand-700);
}

.session-list__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 5px;
}

.session-list__title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.session-list__title strong {
  font-size: 13px;
}

.session-list__body small {
  color: var(--text-tertiary);
  font-size: 11px;
}

.session-list__time {
  color: var(--text-tertiary);
}
</style>
