<script setup>
import { computed, ref } from 'vue'
import { formatDuration, formatMegabytes } from '../utils/formatters'
import ContainerLogsModal from './ContainerLogsModal.vue'
import ProgressBar from './ProgressBar.vue'

const props = defineProps({
  docker: { type: Object, required: true },
  hostMemoryTotalBytes: { type: Number, default: 0 },
})

const statusFilter = ref('all')
const searchQuery = ref('')
const selectedContainer = ref(null)
let lastTriggerEl = null

function openLogs(container, event) {
  lastTriggerEl = event?.currentTarget || null
  selectedContainer.value = container
}

function closeLogs() {
  selectedContainer.value = null
  lastTriggerEl?.focus?.()
  lastTriggerEl = null
}

const filters = [
  { id: 'all', label: 'All' },
  { id: 'running', label: 'Running' },
  { id: 'stopped', label: 'Stopped' },
]

const filteredContainers = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  return (props.docker.containers || []).filter((container) => {
    const isRunning = container.status === 'running'
    if (statusFilter.value === 'running' && !isRunning) return false
    if (statusFilter.value === 'stopped' && isRunning) return false
    if (query) {
      const hay = `${container.display_name || ''} ${container.name} ${container.project_name || ''} ${container.image} ${container.status}`.toLowerCase()
      if (!hay.includes(query)) return false
    }
    return true
  })
})

const hasActiveFilters = computed(
  () => statusFilter.value !== 'all' || searchQuery.value.trim().length > 0
)

function resetFilters() {
  statusFilter.value = 'all'
  searchQuery.value = ''
}

function statusBadge(status) {
  if (status === 'running') {
    return { dot: 'bg-[#22C55E]', text: 'text-[#4ADE80]', label: 'running' }
  }
  if (status === 'restarting' || status === 'paused') {
    return { dot: 'bg-[#D97706]', text: 'text-[#FBBF24]', label: status }
  }
  return { dot: 'bg-[#EF4444]', text: 'text-[#F87171]', label: status || 'exited' }
}

function healthTone(health) {
  if (health === 'healthy') return 'text-[#4ADE80]'
  if (health === 'unhealthy') return 'text-[#F87171]'
  if (health === 'starting') return 'text-[#FBBF24]'
  return 'text-[#95A0AF]'
}

function containerRamPercent(container) {
  if (!container.memory_bytes) return 0
  const denom = container.memory_limit_bytes || props.hostMemoryTotalBytes
  if (!denom) return 0
  return Math.min(100, (container.memory_bytes / denom) * 100)
}
</script>

<template>
  <section
    aria-labelledby="docker-containers-heading"
    class="rounded-md border border-[#2B3139] bg-[#181B1F] p-4 sm:p-5"
  >
    <div class="flex flex-col gap-3 border-b border-[#2B3139] pb-4 lg:flex-row lg:items-end lg:justify-between">
      <div>
        <p class="tabular-nums-mono text-xs text-[#95A0AF]">05 / Container runtime</p>
        <div class="mt-0.5 flex flex-wrap items-baseline gap-3">
          <h2 id="docker-containers-heading" class="text-base font-semibold text-[#F2F4F7]">
            Docker containers
          </h2>
          <p v-if="docker.available" class="tabular-nums-mono text-xs text-[#B4BDC9]">
            <span class="text-[#4ADE80]">{{ docker.summary.running }} running</span>
            <span class="mx-1.5 text-[#6B7583]">/</span>
            <span :class="docker.summary.stopped > 0 ? 'text-[#F87171]' : 'text-[#95A0AF]'">
              {{ docker.summary.stopped }} stopped
            </span>
            <span class="mx-1.5 text-[#6B7583]">/</span>
            <span>{{ docker.summary.total }} total</span>
          </p>
        </div>
      </div>

      <div v-if="docker.available" class="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div role="group" aria-label="Filter containers by status" class="flex gap-2">
          <button
            v-for="item in filters"
            :key="item.id"
            type="button"
            :aria-pressed="statusFilter === item.id"
            :class="[
              'min-h-[44px] min-w-[44px] rounded-md border px-3.5 text-xs font-medium transition-colors',
              statusFilter === item.id
                ? 'border-[#E5A93B] bg-[#E5A93B] text-[#111315]'
                : 'border-[#6B7583] bg-[#14171A] text-[#F2F4F7] hover:bg-[#20242A] active:bg-[#2B3139]',
            ]"
            @click="statusFilter = item.id"
          >
            {{ item.label }}
          </button>
        </div>

        <div class="min-w-0 sm:w-56">
          <label for="container-search" class="mb-1 block text-xs font-medium text-[#B4BDC9]">
            Search containers
          </label>
          <input
            id="container-search"
            v-model="searchQuery"
            type="search"
            placeholder="Name or image"
            class="min-h-[44px] w-full rounded-md border border-[#6B7583] bg-[#14171A] px-3 text-sm text-[#F2F4F7] placeholder-[#95A0AF] focus:border-[#E5A93B]"
          />
        </div>
      </div>
    </div>

    <div
      v-if="!docker.available"
      role="status"
      class="mt-4 rounded-sm border border-[#FBBF24]/50 bg-[#262015] p-4 text-sm text-[#FBBF24]"
    >
      <p class="font-medium">Docker socket unavailable</p>
      <p class="mt-1 text-xs text-[#F2F4F7]">
        {{ docker.error || 'Mount /var/run/docker.sock read-only into the container to inspect host services.' }}
      </p>
    </div>

    <div
      v-else-if="docker.containers.length === 0"
      class="mt-4 rounded-sm border border-[#2B3139] bg-[#14171A] p-6 text-center"
    >
      <p class="text-sm font-medium text-[#F2F4F7]">No containers reported by Docker</p>
      <p class="mt-1 text-xs text-[#B4BDC9]">
        Start a service on the host and it will appear here on the next 3-second poll.
      </p>
    </div>

    <div
      v-else-if="filteredContainers.length === 0"
      class="mt-4 rounded-sm border border-[#2B3139] bg-[#14171A] p-6 text-center"
    >
      <p class="text-sm font-medium text-[#F2F4F7]">No containers match the current filter</p>
      <p class="mt-1 text-xs text-[#B4BDC9]">
        Adjust the search text or switch back to all container statuses.
      </p>
      <button
        v-if="hasActiveFilters"
        type="button"
        class="mt-3 min-h-[44px] rounded-md border border-[#6B7583] bg-[#181B1F] px-4 text-xs font-medium text-[#F2F4F7] transition-colors hover:bg-[#232830] active:bg-[#2B3139]"
        @click="resetFilters"
      >
        Reset filters
      </button>
    </div>

    <div v-else class="mt-4">
      <ul class="space-y-2.5 md:hidden" aria-label="Container list">
        <li
          v-for="container in filteredContainers"
          :key="container.id"
          class="rounded-sm border border-[#2B3139] bg-[#14171A] p-3.5"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <button
                type="button"
                :title="container.name"
                :aria-label="`Inspect logs for ${container.display_name || container.name}`"
                class="min-h-[44px] max-w-full text-left font-semibold text-[#F2F4F7] underline decoration-[#6B7583] underline-offset-4 hover:text-[#E5A93B] hover:decoration-[#E5A93B]"
                @click="openLogs(container, $event)"
              >
                <span class="block truncate text-sm">{{ container.display_name || container.name }}</span>
                <span
                  v-if="container.display_name && container.display_name !== container.name"
                  class="tabular-nums-mono block truncate text-[11px] font-normal text-[#95A0AF]"
                >
                  {{ container.name }}
                </span>
              </button>
              <p class="tabular-nums-mono truncate text-xs text-[#95A0AF]">
                {{ container.image }}
              </p>
            </div>
            <div class="flex shrink-0 flex-col items-end gap-1">
              <span class="flex items-center gap-1.5 rounded-sm border border-[#2B3139] bg-[#181B1F] px-2 py-0.5 text-xs">
                <span :class="['inline-block h-1.5 w-1.5 rounded-full', statusBadge(container.status).dot]" aria-hidden="true" />
                <span :class="['tabular-nums-mono font-medium', statusBadge(container.status).text]">
                  {{ statusBadge(container.status).label }}
                </span>
              </span>
              <span v-if="container.health" :class="['tabular-nums-mono text-[11px]', healthTone(container.health)]">
                {{ container.health }}
              </span>
            </div>
          </div>

          <div class="mt-3 grid grid-cols-3 gap-2 border-t border-[#2B3139] pt-2.5 text-xs">
            <div>
              <p class="text-[#95A0AF]">Memory</p>
              <p class="tabular-nums-mono mt-0.5 font-medium text-[#F2F4F7]">
                {{ formatMegabytes(container.memory_bytes) }}
              </p>
            </div>
            <div>
              <p class="text-[#95A0AF]">Uptime</p>
              <p class="tabular-nums-mono mt-0.5 font-medium text-[#F2F4F7]">
                {{ container.uptime_seconds !== null ? formatDuration(container.uptime_seconds) : 'Stopped' }}
              </p>
            </div>
            <div class="text-right">
              <p class="text-[#95A0AF]">Restarts</p>
              <p
                :class="[
                  'tabular-nums-mono mt-0.5 font-medium',
                  (container.restart_count || 0) > 0 ? 'text-[#FBBF24]' : 'text-[#B4BDC9]',
                ]"
              >
                {{ container.restart_count ?? 0 }}
              </p>
            </div>
          </div>
        </li>
      </ul>

      <div class="hidden overflow-x-auto md:block">
        <table class="w-full border-collapse text-left text-sm">
          <thead>
            <tr class="border-b border-[#2B3139] text-xs font-medium text-[#95A0AF]">
              <th scope="col" class="py-2.5 pr-4">Container</th>
              <th scope="col" class="py-2.5 pr-4">Status / Health</th>
              <th scope="col" class="py-2.5 pr-4">Memory</th>
              <th scope="col" class="py-2.5 pr-4 text-right">Restarts</th>
              <th scope="col" class="py-2.5 text-right">Uptime</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[#232830]">
            <tr
              v-for="container in filteredContainers"
              :key="container.id"
              class="transition-colors hover:bg-[#1E2228]"
            >
              <td class="max-w-xs py-3 pr-4">
                <button
                  type="button"
                  :title="container.name"
                  :aria-label="`Inspect logs for ${container.display_name || container.name}`"
                  class="min-h-[44px] max-w-full text-left font-medium text-[#F2F4F7] underline decoration-[#6B7583] underline-offset-4 hover:text-[#E5A93B] hover:decoration-[#E5A93B]"
                  @click="openLogs(container, $event)"
                >
                  <span class="block truncate">{{ container.display_name || container.name }}</span>
                </button>
                <p class="tabular-nums-mono truncate text-xs text-[#95A0AF]" :title="container.name">
                  {{ container.image }}
                </p>
              </td>
              <td class="py-3 pr-4 whitespace-nowrap">
                <div class="flex items-center gap-2">
                  <span class="inline-flex items-center gap-1.5 rounded-sm border border-[#2B3139] bg-[#14171A] px-2 py-1 text-xs">
                    <span
                      :class="['inline-block h-1.5 w-1.5 rounded-full', statusBadge(container.status).dot]"
                      aria-hidden="true"
                    />
                    <span :class="['tabular-nums-mono font-medium', statusBadge(container.status).text]">
                      {{ statusBadge(container.status).label }}
                    </span>
                  </span>
                  <span
                    v-if="container.health"
                    :class="['tabular-nums-mono text-xs', healthTone(container.health)]"
                  >
                    {{ container.health }}
                  </span>
                </div>
              </td>
              <td class="w-48 py-3 pr-4">
                <div class="flex items-baseline justify-between gap-2 text-xs">
                  <span class="tabular-nums-mono font-medium text-[#F2F4F7]">
                    {{ formatMegabytes(container.memory_bytes) }}
                  </span>
                  <span
                    v-if="container.memory_bytes !== null"
                    class="tabular-nums-mono text-[#95A0AF]"
                  >
                    {{ containerRamPercent(container).toFixed(1) }}%
                  </span>
                </div>
                <div v-if="container.memory_bytes !== null" class="mt-1.5">
                  <ProgressBar
                    :value="containerRamPercent(container)"
                    :label="`Memory usage for ${container.display_name || container.name}`"
                    :warn-at="70"
                    :crit-at="88"
                    size="sm"
                  />
                </div>
              </td>
              <td class="tabular-nums-mono py-3 pr-4 text-right text-xs whitespace-nowrap">
                <span :class="(container.restart_count || 0) > 0 ? 'text-[#FBBF24]' : 'text-[#95A0AF]'">
                  {{ container.restart_count ?? 0 }}
                </span>
              </td>
              <td class="tabular-nums-mono py-3 text-right text-xs text-[#B4BDC9] whitespace-nowrap">
                {{ container.uptime_seconds !== null ? formatDuration(container.uptime_seconds) : 'Stopped' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <ContainerLogsModal
    v-if="selectedContainer"
    :container="selectedContainer"
    @close="closeLogs"
  />
</template>
