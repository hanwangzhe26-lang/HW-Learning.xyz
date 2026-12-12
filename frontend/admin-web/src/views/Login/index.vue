<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { useUserStore } from '@/store/modules/user'
import { usePermissionStore } from '@/store/modules/permission'
import { errorMessage } from '@hw/shared/utils'
import logoColor from '@/assets/imgs/hongwen-mark.jpg'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const permissionStore = usePermissionStore()

const formRef = ref<FormInstance>()
const form = reactive({ username: '', password: '' })
const error = ref('')
const submitting = ref(false)

const rules: FormRules = {
  username: [
    { required: true, message: '请输入管理员账号', trigger: ['input', 'blur'] },
    { min: 3, max: 160, message: '账号长度需为 3–160 位', trigger: ['input', 'blur'] }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: ['input', 'blur'] },
    { min: 6, max: 128, message: '密码长度需为 6–128 位', trigger: ['input', 'blur'] }
  ]
}

function redirectTarget(): string {
  const value = String(route.query.redirect || '/dashboard')
  return value.startsWith('/') && !value.startsWith('//') ? value : '/dashboard'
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
    await userStore.signIn({ username: form.username.trim(), password: form.password })
    permissionStore.setIsAddRouters(false)
    ElMessage.success('登录成功')
    router.replace(redirectTarget())
  } catch (err) {
    error.value = errorMessage(err, '登录失败，请核对账号与密码')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <aside class="login-brand">
      <div class="login-brand__top">
        <img class="login-brand__logo" :src="logoColor" alt="" />
        <div>
          <strong>弘文寰宇</strong>
          <small>HW LEARNING · OPERATIONS</small>
        </div>
      </div>

      <div class="login-brand__body">
        <span class="login-brand__eyebrow">Operations console</span>
        <h1>把课程交付，<br />做得更稳一点。</h1>
        <p>
          课程、视频资产、订单核验、兑换码与学习权限集中管理。所有关键操作留痕，退款与撤权按订单行处理。
        </p>
        <ul>
          <li><span>01</span> 课程发布前检查视频资产是否就绪</li>
          <li><span>02</span> 订单核验后再发码，明文只展示一次</li>
          <li><span>03</span> 角色与操作记录可追溯</li>
        </ul>
      </div>

      <footer class="login-brand__foot">仅限授权运营人员使用 · 请勿共享账号</footer>
    </aside>

    <main class="login-main">
      <div class="login-card">
        <span class="login-card__eyebrow">Admin sign in</span>
        <h2>登录运营后台</h2>
        <p class="login-card__lead">使用已分配后台角色的账号登录。学员账号无法进入后台。</p>

        <el-alert
          v-if="error"
          :title="error"
          type="error"
          :closable="false"
          show-icon
          class="login-card__alert"
        />

        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="submit">
          <el-form-item label="账号" prop="username">
            <el-input
              v-model="form.username"
              size="large"
              placeholder="请输入管理员账号"
              autocomplete="username"
              @keyup.enter="submit"
            />
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              size="large"
              type="password"
              show-password
              placeholder="请输入密码"
              autocomplete="current-password"
              @keyup.enter="submit"
            />
          </el-form-item>
          <el-button
            type="primary"
            size="large"
            class="login-card__submit"
            :loading="submitting"
            @click="submit"
          >
            登录后台
          </el-button>
        </el-form>

        <p class="login-card__notice">
          登录遇到问题？请联系系统管理员确认账号状态与角色配置。
        </p>
      </div>
    </main>
  </div>
</template>

<style scoped>
.login-page {
  display: grid;
  grid-template-columns: minmax(420px, 0.95fr) 1.05fr;
  min-height: 100vh;
  background: #fff;
}

.login-brand {
  position: relative;
  display: flex;
  overflow: hidden;
  flex-direction: column;
  padding: 40px 52px;
  background:
    radial-gradient(circle at 86% 12%, rgba(0, 113, 227, 0.24), transparent 30%),
    radial-gradient(circle at 10% 88%, rgba(0, 113, 227, 0.42), transparent 36%),
    #1d1d1f;
  color: #fff;
}

.login-brand::after {
  content: '';
  position: absolute;
  right: -120px;
  bottom: -160px;
  width: 420px;
  height: 420px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 50%;
  box-shadow: 0 0 0 54px rgba(255, 255, 255, 0.03), 0 0 0 108px rgba(255, 255, 255, 0.02);
}

.login-brand__top {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 12px;
}

.login-brand__logo {
  width: 44px;
  height: 44px;
  padding: 3px;
  border-radius: 10px;
  background: #fff;
  object-fit: contain;
}

.login-brand__top div {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.login-brand__top strong {
  font-size: 15px;
  letter-spacing: 0.08em;
}

.login-brand__top small {
  color: rgba(255, 255, 255, 0.46);
  font-size: 9px;
  letter-spacing: 0.16em;
}

.login-brand__body {
  position: relative;
  z-index: 1;
  max-width: 440px;
  margin: auto 0;
}

.login-brand__eyebrow {
  color: rgba(255, 255, 255, 0.54);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.login-brand__body h1 {
  margin-top: 16px;
  color: #fff;
  font-size: 40px;
  font-weight: 680;
  line-height: 1.32;
  letter-spacing: -0.02em;
}

.login-brand__body p {
  margin-top: 20px;
  color: rgba(255, 255, 255, 0.62);
  font-size: 13px;
  line-height: 1.95;
}

.login-brand__body ul {
  display: grid;
  gap: 12px;
  margin: 28px 0 0;
  padding: 0;
  list-style: none;
}

.login-brand__body li {
  display: flex;
  align-items: center;
  gap: 10px;
  color: rgba(255, 255, 255, 0.76);
  font-size: 12px;
}

.login-brand__body li span {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 7px;
  color: #0071e3;
  font-size: 9px;
  font-weight: 700;
}

.login-brand__foot {
  position: relative;
  z-index: 1;
  color: rgba(255, 255, 255, 0.34);
  font-size: 10px;
  letter-spacing: 0.06em;
}

.login-main {
  display: grid;
  place-items: center;
  padding: 40px;
  background: linear-gradient(180deg, #fff, #f5f5f7);
}

.login-card {
  width: 100%;
  max-width: 400px;
  padding: 36px;
  border: 1px solid #d2d2d7;
  border-radius: 20px;
  background: #fff;
  box-shadow: 0 2px 4px rgba(29, 29, 31, 0.04), 0 18px 44px rgba(29, 29, 31, 0.08);
}

.login-card__eyebrow {
  color: #0071e3;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.login-card h2 {
  margin-top: 12px;
  color: #1d1d1f;
  font-size: 28px;
  letter-spacing: -0.02em;
}

.login-card__lead {
  margin-top: 8px;
  color: #6e6e73;
  font-size: 12px;
  line-height: 1.8;
}

.login-card__alert {
  margin-top: 18px;
}

.login-card :deep(.el-form) {
  margin-top: 22px;
}

.login-card__submit {
  width: 100%;
  margin-top: 4px;
}

.login-card__notice {
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px solid #e8e8ed;
  color: #86868b;
  font-size: 10px;
  line-height: 1.7;
}
</style>
