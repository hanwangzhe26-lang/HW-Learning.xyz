<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NButton, NForm, NFormItem, NInput, useMessage } from 'naive-ui'
import type { FormInst, FormRules } from 'naive-ui'
import { useAuthStore } from '@/stores/auth'
import { errorMessage } from '@hw/shared/utils'

const router = useRouter()
const auth = useAuthStore()
const message = useMessage()

const formRef = ref<FormInst | null>(null)
const form = reactive({ username: '', password: '', confirm: '' })
const error = ref('')
const submitting = ref(false)

const rules: FormRules = {
  username: [
    { required: true, message: '请输入账号', trigger: ['input', 'blur'] },
    { min: 3, max: 160, message: '账号长度需为 3–160 位', trigger: ['input', 'blur'] },
    {
      pattern: /^[a-zA-Z0-9_@.\-]+$/,
      message: '只能使用字母、数字、下划线、@、点和短横线',
      trigger: ['input', 'blur']
    }
  ],
  password: [
    { required: true, message: '请设置密码', trigger: ['input', 'blur'] },
    { min: 6, max: 128, message: '密码长度需为 6–128 位', trigger: ['input', 'blur'] }
  ],
  confirm: [
    { required: true, message: '请再次输入密码', trigger: ['input', 'blur'] },
    {
      validator: (_rule, value: string) => Boolean(value) && value === form.password,
      message: '两次输入的密码不一致',
      trigger: ['input', 'blur']
    }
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
    await auth.signUp({ username: form.username.trim(), password: form.password })
    message.success('注册成功，请使用新账号登录')
    router.push({ name: 'login', query: { username: form.username.trim() } })
  } catch (err) {
    error.value = errorMessage(err, '注册失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="auth-form">
    <span class="eyebrow">Create account</span>
    <h1>创建学习账号</h1>
    <p class="auth-form__lead">
      账号用于绑定课程权益与学习进度。用户名注册后不可重复，请使用常用、易记的名称。
    </p>

    <n-alert v-if="error" type="error" :bordered="false" class="auth-form__alert">
      {{ error }}
    </n-alert>

    <n-form ref="formRef" :model="form" :rules="rules" label-placement="top" @submit.prevent="submit">
      <n-form-item label="账号" path="username">
        <n-input
          v-model:value="form.username"
          size="large"
          placeholder="至少 3 位，例如 linxue2026"
          :input-props="{ autocomplete: 'username', spellcheck: false }"
          @keyup.enter="submit"
        />
      </n-form-item>
      <n-form-item label="密码" path="password">
        <n-input
          v-model:value="form.password"
          size="large"
          type="password"
          show-password-on="click"
          placeholder="至少 6 位"
          :input-props="{ autocomplete: 'new-password' }"
          @keyup.enter="submit"
        />
      </n-form-item>
      <n-form-item label="确认密码" path="confirm">
        <n-input
          v-model:value="form.confirm"
          size="large"
          type="password"
          show-password-on="click"
          placeholder="再次输入密码"
          :input-props="{ autocomplete: 'new-password' }"
          @keyup.enter="submit"
        />
      </n-form-item>
      <n-button type="primary" size="large" block :loading="submitting" @click="submit">
        注册
      </n-button>
    </n-form>

    <p class="auth-form__switch">
      已经有账号？
      <router-link to="/auth/login">直接登录</router-link>
    </p>

    <ul class="auth-form__notes">
      <li>账号注册后即用于课程权益绑定，请勿与他人共用。</li>
      <li>本站不会通过聊天工具索要密码或兑换码。</li>
      <li>如忘记密码，请联系运营人员核对账号信息。</li>
    </ul>
  </div>
</template>

<style scoped>
.auth-form h1 {
  margin-top: 14px;
  font-size: 34px;
  font-weight: 720;
  letter-spacing: -0.03em;
}

.auth-form__lead {
  margin-top: 10px;
  color: var(--text-secondary);
  font-size: 13px;
  line-height: 1.8;
}

.auth-form__alert {
  margin-top: 18px;
}

.auth-form :deep(.n-form) {
  margin-top: 24px;
}

.auth-form :deep(.n-form-item) {
  margin-bottom: 4px;
}

.auth-form__switch {
  margin-top: 20px;
  color: var(--text-secondary);
  font-size: 13px;
  text-align: center;
}

.auth-form__switch a {
  color: var(--brand-700);
  font-weight: 650;
}

.auth-form__notes {
  display: grid;
  gap: 6px;
  margin: 24px 0 0;
  padding: 16px 0 0;
  border-top: 1px solid var(--border);
  list-style: none;
}

.auth-form__notes li {
  position: relative;
  padding-left: 13px;
  color: var(--text-tertiary);
  font-size: 11px;
  line-height: 1.7;
}

.auth-form__notes li::before {
  content: '';
  position: absolute;
  top: 7px;
  left: 0;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--accent-500);
}
</style>
