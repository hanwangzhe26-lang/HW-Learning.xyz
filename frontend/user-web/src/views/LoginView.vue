<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NAlert, NButton, NForm, NFormItem, NIcon, NInput, useMessage } from 'naive-ui'
import type { FormInst, FormRules } from 'naive-ui'
import { LockClosedOutline, ShieldCheckmarkOutline, TimeOutline } from '@vicons/ionicons5'
import { useAuthStore } from '@/stores/auth'
import { errorMessage } from '@hw/shared/utils'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const message = useMessage()

const formRef = ref<FormInst | null>(null)
const form = reactive({
  username: String(route.query.username || ''),
  password: ''
})
const error = ref('')
const submitting = ref(false)

const rules: FormRules = {
  username: [
    { required: true, message: '请输入账号', trigger: ['input', 'blur'] },
    { min: 3, max: 160, message: '账号长度需为 3–160 位', trigger: ['input', 'blur'] }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: ['input', 'blur'] },
    { min: 6, max: 128, message: '密码长度需为 6–128 位', trigger: ['input', 'blur'] }
  ]
}

function safeRedirect(): string {
  const redirect = String(route.query.redirect || '/')
  return redirect.startsWith('/') && !redirect.startsWith('//') ? redirect : '/'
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
    await auth.signIn({ username: form.username.trim(), password: form.password })
    message.success('登录成功')
    router.replace(safeRedirect())
  } catch (err) {
    error.value = errorMessage(err, '登录失败，请核对账号和密码')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="auth-form">
    <span class="eyebrow">Welcome back</span>
    <h1>欢迎回来</h1>
    <p class="auth-form__lead">登录后继续你的课程。学习进度与账号绑定，换设备也能接着学。</p>

    <div class="auth-form__trust">
      <span><n-icon :component="LockClosedOutline" :size="13" /> 加密会话</span>
      <span><n-icon :component="TimeOutline" :size="13" /> 进度自动保存</span>
      <span><n-icon :component="ShieldCheckmarkOutline" :size="13" /> 设备可管理</span>
    </div>

    <n-alert v-if="error" type="error" :bordered="false" class="auth-form__alert">
      {{ error }}
    </n-alert>

    <n-form ref="formRef" :model="form" :rules="rules" label-placement="top" @submit.prevent="submit">
      <n-form-item label="账号" path="username">
        <n-input
          v-model:value="form.username"
          size="large"
          autofocus
          placeholder="用户名或邮箱"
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
          placeholder="请输入密码"
          :input-props="{ autocomplete: 'current-password' }"
          @keyup.enter="submit"
        />
      </n-form-item>
      <n-button class="auth-form__submit" type="primary" size="large" block :loading="submitting" @click="submit">
        登录并继续学习
      </n-button>
    </n-form>

    <p class="auth-form__switch">
      还没有账号？
      <router-link to="/auth/register">免费注册</router-link>
    </p>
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

.auth-form__trust {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  margin-top: 16px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--surface-muted);
}

.auth-form__trust span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--text-tertiary);
  font-size: 10px;
}

.auth-form__trust .n-icon {
  color: var(--brand-500);
}

.auth-form__alert {
  margin-top: 18px;
}

.auth-form :deep(.n-form) {
  margin-top: 22px;
}

.auth-form :deep(.n-form-item) {
  margin-bottom: 6px;
}

.auth-form__submit {
  height: 46px;
  margin-top: 8px;
  font-weight: 650;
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
</style>
