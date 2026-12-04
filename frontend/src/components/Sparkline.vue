<script setup>
import { computed } from 'vue'

const props = defineProps({
  values: { type: Array, default: () => [] },
  title: { type: String, default: 'CPU utilization, last 90s' },
  strokeColor: { type: String, default: '#E5A93B' },
})

const width = 260
const height = 54
const padY = 4

const normalized = computed(() => {
  const arr = props.values.length > 0 ? props.values : [0]
  return arr.map((v) => Math.min(100, Math.max(0, Number(v) || 0)))
})

const points = computed(() => {
  const arr = normalized.value
  if (arr.length === 1) {
    const y = height - padY - (arr[0] / 100) * (height - padY * 2)
    return `0,${y.toFixed(1)} ${width},${y.toFixed(1)}`
  }
  const step = width / (arr.length - 1)
  return arr
    .map((val, idx) => {
      const x = idx * step
      const y = height - padY - (val / 100) * (height - padY * 2)
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
})

const peak = computed(() => Math.max(...normalized.value).toFixed(1))
const latest = computed(() => normalized.value[normalized.value.length - 1].toFixed(1))
</script>

<template>
  <div class="min-w-0">
    <div class="mb-1.5 flex items-baseline justify-between gap-2 text-xs">
      <span class="text-[#B4BDC9]">{{ title }}</span>
      <span class="tabular-nums-mono text-[#95A0AF]">Peak {{ peak }}%</span>
    </div>
    <svg
      :viewBox="`0 0 ${width} ${height}`"
      class="block h-14 w-full rounded-sm border border-[#2B3139] bg-[#14171A]"
      role="img"
      :aria-label="`${title}: current ${latest} percent, peak ${peak} percent`"
      preserveAspectRatio="none"
    >
      <line x1="0" :y1="height / 2" :x2="width" :y2="height / 2" stroke="#252B33" stroke-width="1" />
      <polyline
        fill="none"
        :stroke="strokeColor"
        stroke-width="2"
        stroke-linejoin="round"
        stroke-linecap="round"
        :points="points"
      />
    </svg>
  </div>
</template>
