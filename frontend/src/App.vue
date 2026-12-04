<script setup>
import { onMounted, watch } from 'vue'
import ComputeMemoryPanel from './components/ComputeMemoryPanel.vue'
import ContainersPanel from './components/ContainersPanel.vue'
import HeaderBar from './components/HeaderBar.vue'
import HostNetworkPanel from './components/HostNetworkPanel.vue'
import LoginView from './components/LoginView.vue'
import StoragePanel from './components/StoragePanel.vue'
import TopProcessesPanel from './components/TopProcessesPanel.vue'
import { useAuth } from './composables/useAuth'
import { useMetrics } from './composables/useMetrics'

const {
  checking,
  authenticated,
  username,
  authError,
  submitting,
  checkSession,
  login,
  logout,
  handleUnauthorized,
} = useAuth()

const {
  snapshot,
  status: streamStatus,
  errorMessage,
  cpuHistory,
  memoryHistory,
  connect,
  disconnect,
} = useMetrics(() => {
  handleUnauthorized()
})

watch(authenticated, (isAuth) => {
  if (isAuth) {
    connect()
  } else {
    disconnect()
  }
})

onMounted(async () => {
  await checkSession()
})

async function onLoginSubmit({ username: user, password }) {
  await login(user, password)
}

async function onLogout() {
  disconnect()
  await logout()
}
</script>

<template>
  <div v-if="checking" class="flex min-h-dvh items-center justify-center bg-[#111315] px-4">
    <main class="text-center">
      <p class="text-base font-semibold text-[#F2F4F7]">hryawatch</p>
      <p class="mt-1.5 text-sm text-[#B4BDC9]">Verifying operator session...</p>
    </main>
  </div>

  <LoginView
    v-else-if="!authenticated"
    :error="authError"
    :submitting="submitting"
    @submit="onLoginSubmit"
  />

  <div v-else class="flex min-h-dvh flex-col bg-[#111315]">
    <HeaderBar
      :hostname="snapshot?.hostname || 'hryalabs'"
      :connection-status="streamStatus"
      :timestamp="snapshot?.timestamp || ''"
      :uptime-seconds="snapshot?.host?.uptime_seconds ?? null"
      @logout="onLogout"
      @reconnect="connect"
    />

    <main class="mx-auto w-full max-w-6xl flex-1 space-y-5 px-4 py-5 sm:px-6 sm:py-6">
      <div
        v-if="errorMessage"
        role="alert"
        class="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#FBBF24]/50 bg-[#262015] px-4 py-3 text-sm text-[#FBBF24]"
      >
        <span>{{ errorMessage }}</span>
        <button
          type="button"
          class="min-h-[44px] rounded-md border border-[#FBBF24] bg-[#181B1F] px-3.5 text-xs font-medium text-[#FBBF24] transition-colors hover:bg-[#232830] active:bg-[#2B3139]"
          @click="connect"
        >
          Reconnect now
        </button>
      </div>

      <section
        v-if="!snapshot"
        aria-live="polite"
        class="rounded-md border border-[#2B3139] bg-[#181B1F] p-8 text-center"
      >
        <p class="text-sm font-medium text-[#F2F4F7]">Connecting to telemetry stream...</p>
        <p class="mt-1.5 text-xs text-[#B4BDC9]">
          Reading host CPU, memory, NAS storage, and Docker container metrics.
        </p>
      </section>

      <template v-else>
        <div class="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div class="min-w-0 lg:col-span-7">
            <ComputeMemoryPanel
              :host="snapshot.host"
              :cpu-history="cpuHistory"
              :memory-history="memoryHistory"
            />
          </div>
          <div class="min-w-0 lg:col-span-5">
            <StoragePanel :storage="snapshot.storage" class="h-full" />
          </div>
        </div>

        <div
          v-if="snapshot.host.network || (snapshot.host.top_processes && snapshot.host.top_processes.length > 0)"
          class="grid grid-cols-1 gap-5 lg:grid-cols-12"
        >
          <div v-if="snapshot.host.network" class="min-w-0 lg:col-span-5">
            <HostNetworkPanel :network="snapshot.host.network" />
          </div>
          <div
            v-if="snapshot.host.top_processes && snapshot.host.top_processes.length > 0"
            :class="['min-w-0', snapshot.host.network ? 'lg:col-span-7' : 'lg:col-span-12']"
          >
            <TopProcessesPanel :processes="snapshot.host.top_processes" />
          </div>
        </div>

        <ContainersPanel
          :docker="snapshot.docker"
          :host-memory-total-bytes="snapshot.host.memory.total_bytes"
        />
      </template>
    </main>

    <footer class="safe-area-bottom border-t border-[#2B3139] bg-[#14171B] px-4 py-3 text-xs text-[#95A0AF] sm:px-6">
      <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2">
        <span>
          Signed in as <span class="tabular-nums-mono text-[#B4BDC9]">{{ username }}</span>
        </span>
        <span class="tabular-nums-mono">
          Refresh every {{ snapshot?.poll_interval_seconds ?? 3 }}s via SSE
        </span>
      </div>
    </footer>
  </div>
</template>
