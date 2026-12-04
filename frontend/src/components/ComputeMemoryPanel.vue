<script setup>
import { computed } from 'vue'
import { formatBytes, formatDuration, formatThroughput, thermalStatus } from '../utils/formatters'
import ProgressBar from './ProgressBar.vue'
import Sparkline from './Sparkline.vue'

const props = defineProps({
  host: { type: Object, required: true },
  cpuHistory: { type: Array, default: () => [] },
  memoryHistory: { type: Array, default: () => [] },
})

const thermal = computed(() => thermalStatus(props.host.cpu.temperature_c))

const thermalToneClass = computed(() => {
  if (thermal.value.tone === 'crit') return 'text-[#F87171]'
  if (thermal.value.tone === 'warn') return 'text-[#FBBF24]'
  if (thermal.value.tone === 'ok') return 'text-[#4ADE80]'
  return 'text-[#95A0AF]'
})

const ramStatusLabel = computed(() => {
  const pct = props.host.memory.percent
  if (pct >= 90) return { text: 'Critical pressure', cls: 'text-[#F87171]' }
  if (pct >= 75) return { text: 'Elevated', cls: 'text-[#FBBF24]' }
  return { text: 'Healthy headroom', cls: 'text-[#4ADE80]' }
})
</script>

<template>
  <section
    aria-labelledby="compute-memory-heading"
    class="rounded-md border border-[#2B3139] bg-[#181B1F] p-4 sm:p-5"
  >
    <div class="mb-4 flex flex-wrap items-baseline justify-between gap-2 border-b border-[#2B3139] pb-3">
      <div>
        <p class="tabular-nums-mono text-xs text-[#95A0AF]">01 / Host telemetry</p>
        <h2 id="compute-memory-heading" class="mt-0.5 text-base font-semibold text-[#F2F4F7]">
          Compute and memory pressure
        </h2>
      </div>
      <p class="text-xs text-[#B4BDC9] md:hidden">
        Uptime <span class="tabular-nums-mono text-[#F2F4F7]">{{ formatDuration(host.uptime_seconds) }}</span>
      </p>
    </div>

    <div class="grid grid-cols-1 gap-5 sm:grid-cols-2">
      <div class="min-w-0 space-y-3">
        <div class="flex items-end justify-between gap-3">
          <div>
            <p class="text-xs text-[#B4BDC9]">CPU load ({{ host.cpu.cores }} threads)</p>
            <p class="tabular-nums-mono fluid-metric mt-1 font-semibold text-[#F2F4F7]">
              {{ host.cpu.percent.toFixed(1) }}%
            </p>
          </div>
          <div class="text-right">
            <p class="text-xs text-[#B4BDC9]">CPU temperature</p>
            <p class="tabular-nums-mono mt-1 text-lg font-semibold text-[#F2F4F7]">
              <template v-if="host.cpu.temperature_c !== null">
                {{ host.cpu.temperature_c.toFixed(1) }} °C
              </template>
              <template v-else>N/A</template>
            </p>
            <p :class="['text-xs font-medium', thermalToneClass]">
              {{ thermal.label }}
              <span v-if="host.cpu.temp_source" class="tabular-nums-mono text-[#95A0AF]">
                ({{ host.cpu.temp_source }})
              </span>
            </p>
          </div>
        </div>

        <Sparkline :values="cpuHistory" title="CPU utilization, last 90s" />

        <dl class="grid grid-cols-3 gap-2 rounded-sm border border-[#2B3139] bg-[#14171A] px-3 py-2 text-xs">
          <div>
            <dt class="text-[#95A0AF]">Load 1m</dt>
            <dd class="tabular-nums-mono mt-0.5 font-medium text-[#F2F4F7]">
              {{ host.cpu.load_avg['1m'].toFixed(2) }}
            </dd>
          </div>
          <div>
            <dt class="text-[#95A0AF]">Load 5m</dt>
            <dd class="tabular-nums-mono mt-0.5 font-medium text-[#F2F4F7]">
              {{ host.cpu.load_avg['5m'].toFixed(2) }}
            </dd>
          </div>
          <div>
            <dt class="text-[#95A0AF]">Load 15m</dt>
            <dd class="tabular-nums-mono mt-0.5 font-medium text-[#F2F4F7]">
              {{ host.cpu.load_avg['15m'].toFixed(2) }}
            </dd>
          </div>
        </dl>
      </div>

      <div class="flex min-w-0 flex-col justify-between gap-4 border-t border-[#2B3139] pt-4 sm:border-t-0 sm:border-l sm:pt-0 sm:pl-5">
        <div class="space-y-2.5">
          <div class="flex items-baseline justify-between gap-2">
            <div>
              <p class="text-xs text-[#B4BDC9]">Host RAM</p>
              <p class="tabular-nums-mono fluid-metric mt-1 font-semibold text-[#F2F4F7]">
                {{ host.memory.percent.toFixed(1) }}%
              </p>
            </div>
            <p :class="['text-xs font-medium', ramStatusLabel.cls]">
              {{ ramStatusLabel.text }}
            </p>
          </div>

          <ProgressBar
            :value="host.memory.percent"
            label="Host RAM usage"
            :warn-at="75"
            :crit-at="90"
          />

          <div class="flex flex-wrap items-baseline justify-between gap-2 text-xs text-[#B4BDC9]">
            <span class="tabular-nums-mono">
              {{ formatBytes(host.memory.used_bytes) }} / {{ formatBytes(host.memory.total_bytes) }}
            </span>
            <span class="tabular-nums-mono text-[#95A0AF]">
              {{ formatBytes(host.memory.available_bytes) }} free
            </span>
          </div>
        </div>

        <Sparkline :values="memoryHistory" title="RAM utilization, last 90s" stroke-color="#B4BDC9" />

        <div class="space-y-2 rounded-sm border border-[#2B3139] bg-[#14171A] p-3">
          <div class="flex items-baseline justify-between gap-2 text-xs">
            <span class="text-[#B4BDC9]">Swap space</span>
            <span class="tabular-nums-mono text-[#F2F4F7]">
              <template v-if="host.swap.total_bytes > 0">
                {{ formatBytes(host.swap.used_bytes) }} / {{ formatBytes(host.swap.total_bytes) }}
                ({{ host.swap.percent.toFixed(1) }}%)
              </template>
              <template v-else>Not configured</template>
            </span>
          </div>
          <ProgressBar
            :value="host.swap.percent"
            label="Host swap usage"
            :warn-at="60"
            :crit-at="85"
            size="sm"
          />
        </div>
      </div>
    </div>

    <div
      v-if="host.network || (host.top_processes && host.top_processes.length > 0)"
      class="mt-5 grid grid-cols-1 gap-4 border-t border-[#2B3139] pt-4 sm:grid-cols-2"
    >
      <div v-if="host.network" class="min-w-0 rounded-sm border border-[#2B3139] bg-[#14171A] p-3">
        <div class="flex items-baseline justify-between gap-2 text-xs">
          <span class="font-medium text-[#B4BDC9]">Host network</span>
          <span class="tabular-nums-mono text-[#95A0AF]">
            {{ host.network.interface || 'No NIC' }}
          </span>
        </div>
        <dl class="mt-2.5 grid grid-cols-2 gap-3 text-xs">
          <div>
            <dt class="text-[#95A0AF]">Download (RX)</dt>
            <dd class="tabular-nums-mono mt-0.5 text-sm font-semibold text-[#F2F4F7]">
              {{ formatThroughput(host.network.rx_bytes_per_sec) }}
            </dd>
            <dd class="tabular-nums-mono mt-0.5 text-[11px] text-[#95A0AF]">
              {{ formatBytes(host.network.rx_total_bytes) }} total
            </dd>
          </div>
          <div>
            <dt class="text-[#95A0AF]">Upload (TX)</dt>
            <dd class="tabular-nums-mono mt-0.5 text-sm font-semibold text-[#F2F4F7]">
              {{ formatThroughput(host.network.tx_bytes_per_sec) }}
            </dd>
            <dd class="tabular-nums-mono mt-0.5 text-[11px] text-[#95A0AF]">
              {{ formatBytes(host.network.tx_total_bytes) }} total
            </dd>
          </div>
        </dl>
      </div>

      <div
        v-if="host.top_processes && host.top_processes.length > 0"
        class="min-w-0 rounded-sm border border-[#2B3139] bg-[#14171A] p-3"
      >
        <div class="flex items-baseline justify-between gap-2 text-xs">
          <span class="font-medium text-[#B4BDC9]">Top host processes</span>
          <span class="tabular-nums-mono text-[#95A0AF]">By RSS</span>
        </div>
        <ul class="mt-2 space-y-1.5 text-xs" aria-label="Top 5 host processes by memory">
          <li
            v-for="proc in host.top_processes"
            :key="proc.pid"
            class="flex items-baseline justify-between gap-2"
          >
            <span class="min-w-0 truncate text-[#F2F4F7]">
              {{ proc.name }}
              <span class="tabular-nums-mono text-[#95A0AF]">({{ proc.pid }})</span>
            </span>
            <span class="tabular-nums-mono shrink-0 text-[#B4BDC9]">
              {{ formatBytes(proc.memory_bytes) }}
            </span>
          </li>
        </ul>
      </div>
    </div>
  </section>
</template>
