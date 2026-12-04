<script setup>
import { formatBytes } from '../utils/formatters'
import ProgressBar from './ProgressBar.vue'

defineProps({
  processes: { type: Array, default: () => [] },
})
</script>

<template>
  <section
    aria-labelledby="top-processes-heading"
    class="h-full rounded-md border border-[#2B3139] bg-[#181B1F] p-4 sm:p-5"
  >
    <div class="mb-3 flex items-baseline justify-between gap-2 border-b border-[#2B3139] pb-3">
      <div>
        <p class="tabular-nums-mono text-xs text-[#95A0AF]">04 / Host processes</p>
        <h2 id="top-processes-heading" class="mt-0.5 text-base font-semibold text-[#F2F4F7]">
          Top memory consumers
        </h2>
      </div>
      <span class="tabular-nums-mono text-xs text-[#95A0AF]">By RSS</span>
    </div>

    <p v-if="processes.length === 0" class="py-6 text-center text-xs text-[#95A0AF]">
      No host process telemetry available.
    </p>

    <ul v-else class="divide-y divide-[#232830]" aria-label="Top 5 host processes by RSS memory">
      <li
        v-for="proc in processes"
        :key="proc.pid"
        class="grid grid-cols-12 items-center gap-3 py-2.5 text-xs first:pt-1 last:pb-0"
      >
        <div class="col-span-6 min-w-0 sm:col-span-5">
          <p class="truncate font-medium text-[#F2F4F7]">{{ proc.name }}</p>
          <p class="tabular-nums-mono text-[11px] text-[#95A0AF]">PID {{ proc.pid }}</p>
        </div>

        <div class="hidden sm:col-span-4 sm:block">
          <ProgressBar
            :value="proc.memory_percent"
            :label="`Memory share for ${proc.name}`"
            :warn-at="50"
            :crit-at="80"
            size="sm"
          />
        </div>

        <div class="col-span-6 text-right sm:col-span-3">
          <p class="tabular-nums-mono font-medium text-[#F2F4F7]">{{ formatBytes(proc.memory_bytes) }}</p>
          <p class="tabular-nums-mono text-[11px] text-[#95A0AF]">{{ proc.memory_percent.toFixed(1) }}%</p>
        </div>
      </li>
    </ul>
  </section>
</template>
