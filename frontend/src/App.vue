<script setup lang="ts">
import {onMounted,ref,provide} from 'vue'
import {useAuth} from './store'
import {api} from './api'
const preview=ref(false),auth=useAuth();provide('previewMode',preview);onMounted(()=>{auth.load().catch(()=>undefined);api('/health').then(d=>{preview.value=d.environment==='preview'}).catch(()=>undefined)})
</script>
<template><div v-if="preview" class="preview-notice" role="status">临时公网测试版 · 仅使用演示素材与订单，请勿输入真实客户信息</div><RouterView/></template>
