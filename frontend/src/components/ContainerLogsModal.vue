<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  container: { type: Object, required: true },
})

const emit = defineEmits(['close'])

const loading = ref(true)
const error = ref('')
const lines = ref([])
const logBox = ref(null)
const closeBtn = ref(null)

async function fetchLogs() {
  loading.value = true
  error.value = ''
  try {
    const resp = await fetch(`/api/containers/${encodeURIComponent(props.container.id)}/logs?tail=100`, {
      credentials: 'same-origin',
    })
    if (!resp.ok) {
      const body = await resp.json().catch(() => ({}))
      error.value = body.detail || `Failed to load logs (HTTP ${resp.status}).`
      return
    }
    const data = await resp.json()
    lines.value = Array.isArray(data.lines) ? data.lines : []
    await nextTick()
    if (logBox.value) {
      logBox.value.scrollTop = logBox.value.scrollHeight
    }
  } catch {
    error.value = 'Network error while fetching container logs.'
  } finally {
    loading.value = false
  }
}

function handleKeydown(event) {
  if (event.key === 'Escape') {
    event.preventDefault()
    emit('close')
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  closeBtn.value?.focus()
  fetchLogs()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})

watch(
  () => props.container?.id,
  () => {
    fetchLogs()
  }
)
</script>

<template>
  <div
    class="fixed inset-0 z-50 flex items-end justify-center bg-black/75 p-0 sm:items-center sm:p-4"
    @click.self="emit('close')"
  >
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="logs-modal-title"
      class="flex max-h-[88dvh] w-full max-w-4xl flex-col rounded-t-lg border border-[#2B3139] bg-[#181B1F] sm:rounded-md"
    >
      <div class="flex flex-wrap items-start justify-between gap-3 border-b border-[#2B3139] px-4 py-3.5 sm:px-5">
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <h3 id="logs-modal-title" class="truncate text-base font-semibold text-[#F2F4F7]">
              {{ container.display_name || container.name }}
            </h3>
            <span
              v-if="container.project_name"
              class="rounded-sm border border-[#2B3139] bg-[#14171A] px-2 py-0.5 text-[11px] text-[#B4BDC9]"
            >
              {{ container.project_name }}
            </span>
          </div>
          <p class="tabular-nums-mono mt-0.5 truncate text-xs text-[#95A0AF]">
            {{ container.name }} ({{ container.id }})
          </p>
          <p class="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[#B4BDC9]">
            <span>Status: <strong class="font-medium text-[#F2F4F7]">{{ container.status }}</strong></span>
            <span v-if="container.health">
              Health: <strong class="font-medium text-[#F2F4F7]">{{ container.health }}</strong>
            </span>
            <span>
              Restarts: <strong class="tabular-nums-mono font-medium text-[#F2F4F7]">{{ container.restart_count ?? 0 }}</strong>
            </span>
          </p>
        </div>

        <div class="flex shrink-0 items-center gap-2">
          <button
            type="button"
            :disabled="loading"
            class="min-h-[44px] rounded-md border border-[#6B7583] bg-[#14171A] px-3.5 text-xs font-medium text-[#F2F4F7] transition-colors hover:bg-[#232830] active:bg-[#2B3139] disabled:opacity-50"
            @click="fetchLogs"
          >
            {{ loading ? 'Loading...' : 'Refresh' }}
          </button>
          <button
            ref="closeBtn"
            type="button"
            aria-label="Close container logs dialog"
            class="min-h-[44px] min-w-[44px] rounded-md border border-[#6B7583] bg-[#14171A] px-3.5 text-xs font-medium text-[#F2F4F7] transition-colors hover:bg-[#232830] active:bg-[#2B3139]"
            @click="emit('close')"
          >
            Close
          </button>
        </div>
      </div>

      <div class="min-h-0 flex-1 overflow-hidden p-4 sm:p-5">
        <div
          v-if="loading && lines.length === 0"
          class="flex h-56 items-center justify-center rounded-sm border border-[#2B3139] bg-[#111315] text-xs text-[#B4BDC9]"
        >
          Loading last 100 log lines...
        </div>

        <div
          v-else-if="error"
          role="alert"
          class="rounded-sm border border-[#F87171]/60 bg-[#2A181A] p-4 text-sm text-[#F87171]"
        >
          <p class="font-medium">Could not load container logs</p>
          <p class="mt-1 text-xs text-[#F2F4F7]">{{ error }}</p>
        </div>

        <div
          v-else-if="lines.length === 0"
          class="flex h-56 items-center justify-center rounded-sm border border-[#2B3139] bg-[#111315] text-xs text-[#95A0AF]"
        >
          No log output captured in the last 100 lines.
        </div>

        <pre
          v-else
          ref="logBox"
          class="tabular-nums-mono h-[52dvh] overflow-auto rounded-sm border border-[#2B3139] bg-[#111315] p-3 text-[11px] leading-relaxed text-[#D8DEE6] sm:text-xs"
        >{{ lines.join('\n') }}</pre>
      </div>
    </div>
  </div>
</template>
