<script setup>
import { computed } from 'vue'
import { formatClockTime, formatDuration } from '../utils/formatters'
import BrandMark from './BrandMark.vue'

const props = defineProps({
  hostname: { type: String, default: 'hryalabs' },
  connectionStatus: { type: String, default: 'connecting' },
  timestamp: { type: String, default: '' },
  uptimeSeconds: { type: Number, default: null },
})

const emit = defineEmits(['logout', 'reconnect'])

const statusMeta = computed(() => {
  if (props.connectionStatus === 'connected') {
    return { label: 'Live stream', dot: 'bg-[#22C55E]', text: 'text-[#4ADE80]' }
  }
  if (props.connectionStatus === 'reconnecting' || props.connectionStatus === 'connecting') {
    return { label: 'Connecting', dot: 'bg-[#D97706]', text: 'text-[#FBBF24]' }
  }
  return { label: 'Offline', dot: 'bg-[#EF4444]', text: 'text-[#F87171]' }
})
</script>

<template>
  <header class="safe-area-top border-b border-[#2B3139] bg-[#14171B]">
    <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-2.5 px-4 py-3 sm:px-6">
      <div class="flex min-w-0 items-center gap-2.5">
        <BrandMark :size="28" />
        <div class="flex min-w-0 items-baseline gap-2.5">
          <h1 class="fluid-title font-semibold tracking-tight text-[#F2F4F7]">hryawatch</h1>
          <span class="text-[#6B7583]" aria-hidden="true">/</span>
          <span class="tabular-nums-mono truncate text-sm text-[#B4BDC9]">{{ hostname }}</span>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2 sm:gap-3">
        <div
          class="flex items-center gap-2 rounded-sm border border-[#2B3139] bg-[#181B1F] px-2.5 py-1.5 text-xs"
          aria-live="polite"
        >
          <span :class="['inline-block h-2 w-2 shrink-0 rounded-full', statusMeta.dot]" aria-hidden="true" />
          <span :class="['font-medium', statusMeta.text]">{{ statusMeta.label }}</span>
          <span class="tabular-nums-mono hidden text-[#95A0AF] sm:inline">
            {{ formatClockTime(timestamp) }}
          </span>
        </div>

        <div
          v-if="uptimeSeconds !== null"
          class="hidden rounded-sm border border-[#2B3139] bg-[#181B1F] px-2.5 py-1.5 text-xs text-[#B4BDC9] md:block"
        >
          Uptime <span class="tabular-nums-mono text-[#F2F4F7]">{{ formatDuration(uptimeSeconds) }}</span>
        </div>

        <button
          v-if="connectionStatus === 'error' || connectionStatus === 'reconnecting'"
          type="button"
          class="min-h-[44px] rounded-md border border-[#E5A93B] bg-[#181B1F] px-3 text-xs font-medium text-[#E5A93B] transition-colors hover:bg-[#232830] active:bg-[#2B3139]"
          @click="emit('reconnect')"
        >
          Reconnect
        </button>

        <button
          type="button"
          class="min-h-[44px] rounded-md border border-[#6B7583] bg-[#181B1F] px-3.5 text-xs font-medium text-[#F2F4F7] transition-colors hover:bg-[#232830] active:bg-[#2B3139]"
          @click="emit('logout')"
        >
          Sign out
        </button>
      </div>
    </div>
  </header>
</template>
