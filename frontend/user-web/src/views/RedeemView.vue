<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NForm,
  NFormItem,
  NIcon,
  NInput,
  useMessage
} from 'naive-ui'
import { ArrowForwardOutline, CheckmarkCircleOutline, KeyOutline } from '@vicons/ionicons5'
import { redeemCode } from '@/api/catalog'
import { errorMessage } from '@hw/shared/utils'

const router = useRouter()
const message = useMessage()

const formRef = ref<InstanceType<typeof NForm> | null>(null)
const code = ref('')
const submitting = ref(false)
const error = ref('')
const succeeded = ref<{ course_id: string } | null>(null)

const rules = {
  code: [
    { required: true, message: '请输入兑换码', trigger: ['input', 'blur'] },
    { min: 10, message: '兑换码长度不足，请核对后重试', trigger: ['input', 'blur'] }
  ]
}

async function submit() {
  error.value = ''
  try {
    await formRef.value?.validate()
  } catch {
    return
  }
  submitting.value = true
  try {
    const result = await redeemCode(code.value.trim())
    succeeded.value = result
    message.success('兑换成功，课程已开通')
  } catch (err) {
    error.value = errorMessage(err, '兑换失败，请核对兑换码后重试')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="redeem-page">
    <section class="page-head">
      <div class="container">
        <span class="eyebrow">Redeem a course</span>
        <h1>兑换课程</h1>
        <p>输入购买渠道交付的兑换码。兑换成功后，课程会进入「我的学习」，进度自动保存。</p>
      </div>
    </section>

    <section class="container redeem">
      <div class="redeem__card">
        <template v-if="!succeeded">
          <div class="redeem__icon">
            <n-icon :component="KeyOutline" :size="26" />
          </div>
          <h2>输入你的兑换码</h2>
          <p class="redeem__lead">
            兑换码通常以 <strong>HW-</strong> 开头，由运营人员在订单核验后交付。请勿在非官方渠道购买或转借。
          </p>

          <n-alert v-if="error" type="error" :bordered="false" class="redeem__alert">
            {{ error }}
          </n-alert>

          <n-form ref="formRef" :model="{ code }" :rules="rules" label-placement="top" @submit.prevent="submit">
            <n-form-item label="兑换码" path="code">
              <n-input
                v-model:value="code"
                size="large"
                placeholder="例如 HW-ABCDE-12345-FGHIJ-67890-KLMNO"
                :input-props="{ autocomplete: 'off', spellcheck: false }"
                @keyup.enter="submit"
              />
            </n-form-item>
            <n-button type="primary" size="large" block :loading="submitting" @click="submit">
              立即兑换
            </n-button>
          </n-form>

          <ul class="redeem__notes">
            <li>同一兑换码只能开通一次，已兑换会提示你前往我的课程。</li>
            <li>兑换前请确认登录的是本人账号，开通后权益与账号绑定。</li>
            <li>如提示订单不可用，请联系运营人员核对购买渠道与付款状态。</li>
          </ul>
        </template>

        <template v-else>
          <div class="redeem__success-icon">
            <n-icon :component="CheckmarkCircleOutline" :size="30" />
          </div>
          <h2>课程已开通</h2>
          <p class="redeem__lead">兑换成功。现在可以进入课程开始学习，进度会自动保存。</p>
          <div class="redeem__actions">
            <n-button
              type="primary"
              size="large"
              @click="router.push({ name: 'learn', params: { courseId: succeeded.course_id } })"
            >
              开始学习
              <template #icon>
                <n-icon :component="ArrowForwardOutline" />
              </template>
            </n-button>
            <n-button size="large" quaternary @click="router.push('/me')">查看我的课程</n-button>
          </div>
        </template>
      </div>

      <aside class="redeem__aside">
        <h3>兑换前请确认</h3>
        <ol>
          <li><span>01</span> 当前登录的是本人账号</li>
          <li><span>02</span> 兑换码来自已核验付款的订单</li>
          <li><span>03</span> 课程在架且课时已就绪</li>
        </ol>
        <div class="redeem__help">
          <strong>遇到问题？</strong>
          <p>记录页面提示与请求编号，联系运营人员核对订单、兑换码与权益记录。</p>
        </div>
      </aside>
    </section>
  </div>
</template>

<style scoped>
.redeem-page {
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
  max-width: 600px;
  margin-top: 14px;
  color: var(--text-secondary);
  font-size: 15px;
  line-height: 1.85;
}

.redeem {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 28px;
  align-items: start;
}

.redeem__card {
  padding: 40px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.redeem__icon,
.redeem__success-icon {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  border-radius: 16px;
  background: var(--brand-100);
  color: var(--brand-700);
}

.redeem__success-icon {
  background: #e8f2ff;
  color: var(--success-500);
}

.redeem__card h2 {
  margin-top: 18px;
  font-size: 26px;
}

.redeem__lead {
  margin-top: 10px;
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.85;
}

.redeem__lead strong {
  color: var(--brand-700);
}

.redeem__alert {
  margin-top: 18px;
}

.redeem__card :deep(.n-form) {
  margin-top: 24px;
}

.redeem__notes {
  display: grid;
  gap: 8px;
  margin: 24px 0 0;
  padding: 18px 0 0;
  border-top: 1px solid var(--border);
  list-style: none;
}

.redeem__notes li {
  position: relative;
  padding-left: 14px;
  color: var(--text-tertiary);
  font-size: 12px;
  line-height: 1.7;
}

.redeem__notes li::before {
  content: '';
  position: absolute;
  top: 8px;
  left: 0;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--accent-500);
}

.redeem__actions {
  display: flex;
  gap: 12px;
  margin-top: 24px;
}

.redeem__aside {
  padding: 28px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface-muted);
}

.redeem__aside h3 {
  font-size: 16px;
}

.redeem__aside ol {
  display: grid;
  gap: 14px;
  margin: 18px 0 0;
  padding: 0;
  list-style: none;
}

.redeem__aside li {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--text-secondary);
  font-size: 12px;
}

.redeem__aside li span {
  color: var(--accent-500);
  font-size: 10px;
  font-weight: 700;
}

.redeem__help {
  margin-top: 24px;
  padding-top: 18px;
  border-top: 1px solid var(--border);
}

.redeem__help strong {
  font-size: 12px;
}

.redeem__help p {
  margin-top: 6px;
  color: var(--text-tertiary);
  font-size: 12px;
  line-height: 1.75;
}
</style>
