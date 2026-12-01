<script setup lang="ts">
import {onMounted,ref,provide,inject} from 'vue'
import {useAuth} from './store'
import {api} from './api'
import {routeFeedbackKey} from './route-feedback'
const feedback=inject(routeFeedbackKey)
const preview=ref(false),auth=useAuth();provide('previewMode',preview)
onMounted(()=>{auth.load().catch(()=>undefined);api('/health').then(d=>{preview.value=['preview','lan'].includes(d.environment)}).catch(()=>undefined)})
</script>
<template>
  <div v-if="preview" class="preview-notice" role="status">临时测试版 · 仅使用演示素材与订单，请勿输入真实客户信息</div>
  <main v-if="feedback&&feedback.state.phase!=='ready'" class="route-feedback" :role="feedback.state.phase==='failed'?'alert':'status'" aria-live="polite">
    <h1>{{feedback.state.phase==='failed'?'页面加载失败':feedback.state.phase==='slow'?'页面加载较慢':'正在打开学习平台'}}</h1>
    <p>{{feedback.state.phase==='failed'?'页面资源未能加载，请检查网络后重试。':feedback.state.phase==='slow'?'仍在等待页面资源，你可以继续等待或重新加载。':'正在加载页面，请稍候。'}}</p>
    <button v-if="feedback.state.phase!=='loading'" type="button" @click="feedback.retry">重新加载页面</button>
  </main>
  <div v-show="!feedback||feedback.state.phase==='ready'"><RouterView/></div>
</template>
<style>
.route-feedback{box-sizing:border-box;max-width:560px;margin:12vh auto;padding:28px 22px;text-align:center;color:#244b3e;font-family:system-ui,sans-serif}
.route-feedback h1{font-size:24px;line-height:1.5}.route-feedback p{line-height:1.8;color:#62766d}
.route-feedback button{padding:12px 22px;border:0;border-radius:8px;background:#20584a;color:white;font:inherit;cursor:pointer}
</style>
