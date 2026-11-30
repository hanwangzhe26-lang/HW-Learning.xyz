<script setup lang="ts">
defineProps<{compact?:boolean;emblem?:boolean}>()
</script>
<template><span class="brand-lockup" :class="{'brand-compact':compact,'brand-emblem':emblem}" role="img" aria-label="弘文寰宇 HONGWEN HUANYU"><svg class="brand-symbol" viewBox="820 340 410 410" aria-hidden="true"><image href="/brand/hongwen-logo.jpg" width="2048" height="1330"/></svg><svg v-if="!emblem" class="brand-wordmark" viewBox="670 745 710 240" aria-hidden="true"><image href="/brand/hongwen-logo.jpg" width="2048" height="1330"/></svg></span></template>
