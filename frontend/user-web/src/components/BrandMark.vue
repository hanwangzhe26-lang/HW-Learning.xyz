<script setup lang="ts">
import markColor from '@/assets/brand/hongwen-mark.jpg'

withDefaults(defineProps<{ size?: 'sm' | 'md' | 'lg'; inverted?: boolean }>(), {
  size: 'md',
  inverted: false
})
</script>

<template>
  <div class="brand" :class="[`brand--${size}`, { 'brand--inverted': inverted }]">
    <span class="brand__mark" aria-hidden="true">
      <img :src="markColor" alt="" />
    </span>
    <span class="brand__text">
      <strong>弘文寰宇</strong>
      <small>HW LEARNING</small>
    </span>
  </div>
</template>

<style scoped>
.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: var(--brand-800);
}

.brand__mark {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  overflow: hidden;
  border-radius: 12px;
  background: transparent;
}

.brand__mark img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.brand__text {
  display: flex;
  flex-direction: column;
  line-height: 1.1;
}

.brand__text strong {
  font-size: 16px;
  font-weight: 750;
  letter-spacing: 0.06em;
}

.brand__text small {
  margin-top: 4px;
  color: var(--text-tertiary);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.18em;
}

.brand--sm .brand__mark {
  width: 32px;
  height: 32px;
  border-radius: 10px;
}

.brand--sm .brand__text strong {
  font-size: 14px;
}

.brand--lg .brand__mark {
  width: 46px;
  height: 46px;
  border-radius: 14px;
}

.brand--lg .brand__text strong {
  font-size: 19px;
}

.brand--inverted .brand__mark {
  padding: 2px;
  border-radius: 10px;
  background: #fff;
}

.brand--inverted {
  color: #fff;
}

.brand--inverted .brand__text small {
  color: rgba(255, 255, 255, 0.55);
}
</style>
