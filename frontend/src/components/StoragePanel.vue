<script setup>
import { computed } from 'vue'
import { formatBytes } from '../utils/formatters'
import ProgressBar from './ProgressBar.vue'

const props = defineProps({
  storage: { type: Object, required: true },
})

const capacityTone = computed(() => {
  if (!props.storage.mounted) return { label: 'Unmounted', cls: 'text-[#F87171]', dot: 'bg-[#EF4444]' }
  if (props.storage.percent >= 90) return { label: 'Nearly full', cls: 'text-[#F87171]', dot: 'bg-[#EF4444]' }
  if (props.storage.percent >= 80) return { label: 'High usage', cls: 'text-[#FBBF24]', dot: 'bg-[#D97706]' }
  return { label: 'Mounted', cls: 'text-[#4ADE80]', dot: 'bg-[#22C55E]' }
})
</script>

<template>
  <section
    aria-labelledby="nas-storage-heading"
    class="flex flex-col justify-between rounded-md border border-[#2B3139] bg-[#181B1F] p-4 sm:p-5"
  >
    <div>
      <div class="mb-4 flex items-start justify-between gap-2 border-b border-[#2B3139] pb-3">
        <div class="min-w-0">
          <p class="tabular-nums-mono text-xs text-[#95A0AF]">02 / Storage volume</p>
          <h2 id="nas-storage-heading" class="mt-0.5 text-base font-semibold text-[#F2F4F7]">
            NAS storage
          </h2>
        </div>

        <span class="flex shrink-0 items-center gap-1.5 rounded-sm border border-[#2B3139] bg-[#14171A] px-2 py-1 text-xs">
          <span :class="['inline-block h-2 w-2 rounded-full', capacityTone.dot]" aria-hidden="true" />
          <span :class="['font-medium', capacityTone.cls]">{{ capacityTone.label }}</span>
        </span>
      </div>

      <div v-if="storage.total_bytes > 0" class="space-y-4">
        <div>
          <p class="text-xs text-[#B4BDC9]">Free capacity on <span class="tabular-nums-mono text-[#F2F4F7]">{{ storage.host_path }}</span></p>
          <p class="tabular-nums-mono fluid-metric mt-1 font-semibold text-[#F2F4F7]">
            {{ formatBytes(storage.free_bytes) }}
          </p>
        </div>

        <div class="space-y-2">
          <ProgressBar
            :value="storage.percent"
            :label="`NAS storage usage on ${storage.host_path}`"
            :warn-at="80"
            :crit-at="90"
          />
          <div class="flex items-baseline justify-between gap-2 text-xs">
            <span class="tabular-nums-mono text-[#B4BDC9]">
              {{ formatBytes(storage.used_bytes) }} used
            </span>
            <span class="tabular-nums-mono font-medium text-[#F2F4F7]">
              {{ storage.percent.toFixed(1) }}% of {{ formatBytes(storage.total_bytes) }}
            </span>
          </div>
        </div>
      </div>

      <div
        v-else
        role="status"
        class="rounded-sm border border-[#F87171]/50 bg-[#2A181A] p-3.5 text-sm text-[#F87171]"
      >
        <p class="font-medium">NAS volume is not readable</p>
        <p class="mt-1 text-xs text-[#F2F4F7]">
          {{ storage.error || `Verify that ${storage.host_path} is mounted read-only to ${storage.mount_point}.` }}
        </p>
      </div>
    </div>

    <div class="mt-5 space-y-3 border-t border-[#2B3139] pt-3.5 text-xs">
      <div v-if="storage.rootfs" class="space-y-1.5 rounded-sm border border-[#2B3139] bg-[#14171A] p-3">
        <div class="flex items-baseline justify-between gap-2">
          <span class="font-medium text-[#B4BDC9]">Root filesystem (/)</span>
          <span class="tabular-nums-mono text-[#F2F4F7]">
            {{ formatBytes(storage.rootfs.free_bytes) }} free
          </span>
        </div>
        <ProgressBar
          :value="storage.rootfs.percent"
          label="Host root filesystem usage"
          :warn-at="80"
          :crit-at="90"
          size="sm"
        />
        <div class="flex items-baseline justify-between gap-2 text-[#95A0AF]">
          <span class="tabular-nums-mono">{{ formatBytes(storage.rootfs.used_bytes) }} used</span>
          <span class="tabular-nums-mono">{{ storage.rootfs.percent.toFixed(1) }}% of {{ formatBytes(storage.rootfs.total_bytes) }}</span>
        </div>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2 text-[#95A0AF]">
        <span>Drive thermal</span>
        <span
          v-if="storage.drive_temps && storage.drive_temps.length > 0"
          class="tabular-nums-mono text-[#F2F4F7]"
        >
          {{ storage.drive_temps.map((d) => `${d.label}: ${d.temperature_c.toFixed(1)} °C`).join(', ') }}
        </span>
        <span v-else class="text-[#95A0AF]">Sensor unavailable</span>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2 text-[#95A0AF]">
        <span>Container mount</span>
        <span class="tabular-nums-mono text-[#B4BDC9]">{{ storage.mount_point }} (ro)</span>
      </div>
      <p v-if="storage.mounted === false && storage.total_bytes > 0 && storage.error" class="text-[#FBBF24]">
        {{ storage.error }}
      </p>
    </div>
  </section>
</template>
