<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { courseInitial } from '@hw/shared/utils'
import { COURSE_COVER_IMAGES } from '@hw/shared/constants'

const props = defineProps<{
  title: string
  cover?: string
  size?: 'sm' | 'md' | 'lg'
  eager?: boolean
}>()

const FALLBACK_TONES = ['#0071e3', '#5e5ce6', '#1d1d1f', '#86868b']

const remoteFailed = ref(false)
const allFailed = ref(false)

function hash(input: string): number {
  let value = 0
  for (let index = 0; index < input.length; index += 1) {
    value = (value * 31 + input.charCodeAt(index)) >>> 0
  }
  return value
}

const isRemote = computed(() => Boolean(props.cover && /^(https?:\/\/|\/)/.test(props.cover)))
const fallbackImage = computed(
  () => COURSE_COVER_IMAGES[hash(props.title) % COURSE_COVER_IMAGES.length]
)
const imageSrc = computed(() => {
  if (allFailed.value) return ''
  if (isRemote.value && props.cover && !remoteFailed.value) return props.cover
  return fallbackImage.value
})
const tone = computed(() => {
  if (props.cover && /^#[0-9a-f]{6}$/i.test(props.cover)) return props.cover
  return FALLBACK_TONES[hash(props.title) % FALLBACK_TONES.length]
})

function onImageError() {
  if (isRemote.value && props.cover && !remoteFailed.value) {
    remoteFailed.value = true
    return
  }
  allFailed.value = true
}

watch(
  () => [props.cover, props.title],
  () => {
    remoteFailed.value = false
    allFailed.value = false
  }
)
</script>

<template>
  <div class="course-cover" :class="`course-cover--${size || 'md'}`">
    <img
      v-if="imageSrc"
      :src="imageSrc"
      :alt="title"
      :loading="eager ? 'eager' : 'lazy'"
      :fetchpriority="eager ? 'high' : 'auto'"
      decoding="async"
      referrerpolicy="no-referrer"
      @error="onImageError"
    />
    <div v-else class="course-cover__fallback" :style="{ background: tone }">
      <span class="course-cover__ring" aria-hidden="true"></span>
      <span class="course-cover__grid" aria-hidden="true"></span>
      <strong>{{ courseInitial(title) }}</strong>
      <small>HW LEARNING</small>
    </div>
  </div>
</template>

<style scoped>
.course-cover {
  position: relative;
  overflow: hidden;
  width: 100%;
  border-radius: var(--radius-md);
  background:
    linear-gradient(90deg, #eef1f5 25%, #f7f8fa 37%, #eef1f5 63%),
    var(--brand-100);
  background-size: 400% 100%;
  animation: cover-shimmer 1.4s ease infinite;
}

.course-cover img {
  position: relative;
  z-index: 1;
  width: 100%;
  height: 100%;
  object-fit: cover;
  animation: cover-fade 220ms ease-out both;
}

@keyframes cover-shimmer {
  0% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0 50%;
  }
}

@keyframes cover-fade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

.course-cover--sm {
  aspect-ratio: 16 / 10;
}

.course-cover--md {
  aspect-ratio: 16 / 10;
}

.course-cover--lg {
  aspect-ratio: 16 / 9;
  border-radius: var(--radius-lg);
}

.course-cover__fallback {
  position: relative;
  display: flex;
  height: 100%;
  flex-direction: column;
  justify-content: flex-end;
  padding: 18px;
  color: #fff;
  isolation: isolate;
}

.course-cover__fallback::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(145deg, rgba(255, 255, 255, 0.16), transparent 46%, rgba(0, 0, 0, 0.24));
  z-index: -1;
}

.course-cover__fallback strong {
  font-size: 34px;
  font-weight: 750;
  line-height: 1;
  letter-spacing: -0.04em;
}

.course-cover__fallback small {
  margin-top: 6px;
  color: rgba(255, 255, 255, 0.62);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.2em;
}

.course-cover__ring {
  position: absolute;
  top: -34%;
  right: -12%;
  width: 62%;
  aspect-ratio: 1;
  border: 1px solid rgba(255, 255, 255, 0.22);
  border-radius: 50%;
  box-shadow: 0 0 0 26px rgba(255, 255, 255, 0.06), 0 0 0 52px rgba(255, 255, 255, 0.03);
}

.course-cover__grid {
  position: absolute;
  inset: 0;
  background-image: linear-gradient(rgba(255, 255, 255, 0.06) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.06) 1px, transparent 1px);
  background-size: 28px 28px;
  mask-image: linear-gradient(180deg, rgba(0, 0, 0, 0.9), transparent 70%);
}
</style>
