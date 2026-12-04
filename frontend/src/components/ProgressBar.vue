<script setup>
import { computed } from 'vue'

const props = defineProps({
  value: { type: Number, default: 0 },
  label: { type: String, required: true },
  warnAt: { type: Number, default: 75 },
  critAt: { type: Number, default: 90 },
  tone: { type: String, default: 'auto' },
  size: { type: String, default: 'md' },
})

const clamped = computed(() => Math.min(100, Math.max(0, Number(props.value) || 0)))

const fillClass = computed(() => {
  if (props.tone === 'accent') return 'bg-[#E5A93B]'
  if (clamped.value >= props.critAt) return 'bg-[#EF4444]'
  if (clamped.value >= props.warnAt) return 'bg-[#D97706]'
  return 'bg-[#E5A93B]'
})

const heightClass = computed(() => (props.size === 'sm' ? 'h-1.5' : 'h-2.5'))
</script>

<template>
  <div
    role="progressbar"
    :aria-label="label"
    aria-valuemin="0"
    aria-valuemax="100"
    :aria-valuenow="Math.round(clamped)"
    :class="['w-full rounded-sm bg-[#262C34] overflow-hidden', heightClass]"
  >
    <div
      :class="['h-full rounded-sm motion-safe:transition-[width] motion-safe:duration-300', fillClass]"
      :style="{ width: `${clamped}%` }"
    />
  </div>
</template>
