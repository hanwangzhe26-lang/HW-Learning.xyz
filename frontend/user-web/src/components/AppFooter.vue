<script setup lang="ts">
import BrandMark from '@/components/BrandMark.vue'
</script>

<template>
  <footer class="site-footer">
    <div class="site-footer__inner">
      <div class="site-footer__brand">
        <BrandMark size="sm" inverted />
        <p>把课堂之外的时间，变成可持续的成长。</p>
      </div>
      <div class="site-footer__columns">
        <div>
          <h4>学习</h4>
          <router-link to="/courses">课程广场</router-link>
          <router-link to="/redeem">兑换课程</router-link>
          <router-link to="/me">我的学习</router-link>
        </div>
        <div>
          <h4>支持</h4>
          <router-link to="/courses">课程咨询</router-link>
          <router-link to="/auth/login">账号登录</router-link>
          <router-link to="/auth/register">注册账号</router-link>
        </div>
        <div>
          <h4>说明</h4>
          <span>课程内容以实际发布为准</span>
          <span>兑换码由购买渠道交付</span>
          <span>学习进度自动保存</span>
        </div>
      </div>
    </div>
    <div class="site-footer__bottom">
      <span>© 2026 弘文寰宇 HW Learning</span>
      <span>认真学习，也记得抬头看看校园。</span>
    </div>
  </footer>
</template>

<style scoped>
.site-footer {
  margin-top: var(--space-8);
  background: var(--brand-900);
  color: rgba(255, 255, 255, 0.72);
}

.site-footer__inner {
  display: flex;
  justify-content: space-between;
  gap: var(--space-8);
  max-width: var(--container);
  margin: 0 auto;
  padding: 56px var(--space-6) 40px;
}

.site-footer__brand {
  max-width: 300px;
}

.site-footer__brand p {
  margin-top: var(--space-4);
  color: rgba(255, 255, 255, 0.58);
  font-size: 13px;
  line-height: 1.8;
}

.site-footer__columns {
  display: flex;
  gap: 72px;
}

.site-footer__columns > div {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.site-footer__columns h4 {
  margin-bottom: 6px;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.site-footer__columns a,
.site-footer__columns span {
  color: rgba(255, 255, 255, 0.58);
  font-size: 13px;
  transition: color 160ms ease;
}

.site-footer__columns a:hover {
  color: #fff;
}

.site-footer__bottom {
  display: flex;
  justify-content: space-between;
  max-width: var(--container);
  margin: 0 auto;
  padding: 18px var(--space-6) 26px;
  border-top: 1px solid rgba(255, 255, 255, 0.09);
  color: rgba(255, 255, 255, 0.42);
  font-size: 12px;
}
</style>
