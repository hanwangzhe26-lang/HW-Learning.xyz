<script setup lang="ts">
import { RouterView } from 'vue-router'
import BrandMark from '@/components/BrandMark.vue'
</script>

<template>
  <div class="auth-layout">
    <aside class="auth-layout__aside">
      <router-link to="/" class="auth-layout__brand">
        <BrandMark size="md" inverted />
      </router-link>
      <div class="auth-layout__story">
        <span class="eyebrow auth-layout__eyebrow">Learn with clarity</span>
        <h1>把每一次学习，<br />都变成看得见的进步。</h1>
        <p>
          课程、练习与复盘放在同一个学习空间里。兑换课程后即可开始，进度会自动保存，下次从上次停下的地方继续。
        </p>
        <ul>
          <li><span>01</span> 清晰的课程目录与课时节奏</li>
          <li><span>02</span> 学习进度自动记录</li>
          <li><span>03</span> 账号与登录设备可随时管理</li>
        </ul>
        <div class="auth-layout__stats">
          <div>
            <strong>精选</strong>
            <span>在架课程持续更新</span>
          </div>
          <div>
            <strong class="numeric">95%</strong>
            <span>观看即记录完成</span>
          </div>
          <div>
            <strong class="numeric">1:1</strong>
            <span>账号与权益绑定</span>
          </div>
        </div>
      </div>
      <footer class="auth-layout__foot">弘文寰宇 HW Learning · 面向大学生的成长课程</footer>
    </aside>
    <main class="auth-layout__main">
      <router-link to="/" class="auth-layout__back">← 返回首页</router-link>
      <div class="auth-layout__panel">
        <router-view />
      </div>
      <p class="auth-layout__notice">登录即表示你同意合理使用课程内容，账号仅限本人使用。</p>
    </main>
  </div>
</template>

<style scoped>
.auth-layout {
  display: grid;
  grid-template-columns: minmax(420px, 0.92fr) 1.08fr;
  min-height: 100vh;
  background: var(--surface);
}

.auth-layout__aside {
  position: relative;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  padding: 40px 56px;
  background:
    radial-gradient(circle at 86% 12%, rgba(0, 113, 227, 0.24), transparent 30%),
    radial-gradient(circle at 12% 88%, rgba(0, 113, 227, 0.42), transparent 34%),
    var(--brand-900);
  color: #fff;
}

.auth-layout__aside::after {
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

.auth-layout__brand {
  position: relative;
  z-index: 1;
}

.auth-layout__story {
  position: relative;
  z-index: 1;
  margin: auto 0;
  max-width: 460px;
}

.auth-layout__eyebrow {
  color: rgba(255, 255, 255, 0.68);
}

.auth-layout__eyebrow::before {
  background: var(--accent-500);
}

.auth-layout__story h1 {
  margin-top: var(--space-4);
  color: #fff;
  font-size: 40px;
  font-weight: 680;
  line-height: 1.3;
  letter-spacing: -0.02em;
}

.auth-layout__story p {
  margin-top: var(--space-5);
  color: rgba(255, 255, 255, 0.66);
  font-size: 14px;
  line-height: 1.9;
}

.auth-layout__story ul {
  display: grid;
  gap: 12px;
  margin: var(--space-6) 0 0;
  padding: 0;
  list-style: none;
}

.auth-layout__stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  max-width: 430px;
  margin-top: 30px;
  padding-top: 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
}

.auth-layout__stats div {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.auth-layout__stats strong {
  color: #fff;
  font-size: 21px;
  font-weight: 700;
}

.auth-layout__stats span {
  color: rgba(255, 255, 255, 0.42);
  font-size: 10px;
  line-height: 1.5;
}

.auth-layout__story li {
  display: flex;
  align-items: center;
  gap: 12px;
  color: rgba(255, 255, 255, 0.8);
  font-size: 13px;
}

.auth-layout__story li span {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  border-radius: 8px;
  color: var(--accent-500);
  font-size: 10px;
  font-weight: 700;
}

.auth-layout__foot {
  position: relative;
  z-index: 1;
  color: rgba(255, 255, 255, 0.36);
  font-size: 11px;
  letter-spacing: 0.06em;
}

.auth-layout__main {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 48px 6vw;
  background:
    radial-gradient(circle at 88% 16%, rgba(0, 113, 227, 0.08), transparent 30%),
    radial-gradient(circle at 10% 90%, rgba(0, 113, 227, 0.08), transparent 28%),
    linear-gradient(180deg, #fff 0%, var(--bg) 100%);
}

.auth-layout__main::before {
  content: '';
  position: absolute;
  top: 12%;
  right: 8%;
  width: 180px;
  height: 180px;
  border: 1px solid rgba(0, 113, 227, 0.06);
  border-radius: 50%;
  box-shadow: 0 0 0 32px rgba(0, 113, 227, 0.025), 0 0 0 64px rgba(0, 113, 227, 0.015);
  pointer-events: none;
}

.auth-layout__back {
  position: absolute;
  top: 30px;
  left: 6vw;
  z-index: 1;
  color: var(--text-secondary);
  font-size: 13px;
  transition: color 160ms ease;
}

.auth-layout__back:hover {
  color: var(--brand-700);
}

.auth-layout__panel {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 480px;
  margin: 0 auto;
  padding: 38px 40px 32px;
  border: 1px solid var(--border);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow: 0 2px 4px rgba(29, 29, 31, 0.03), 0 24px 60px rgba(29, 29, 31, 0.09);
  animation: rise-in 420ms cubic-bezier(0.22, 0.61, 0.36, 1) both;
}

.auth-layout__notice {
  position: relative;
  z-index: 1;
  margin-top: 18px;
  color: var(--text-tertiary);
  font-size: 11px;
  text-align: center;
}
</style>
