import { onBeforeUnmount, ref } from 'vue'

export function useMetrics(onUnauthorized) {
  const snapshot = ref(null)
  const status = ref('idle')
  const errorMessage = ref('')
  const cpuHistory = ref([])
  const memoryHistory = ref([])

  let eventSource = null
  let reconnectTimer = null

  function clearTimers() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
  }

  function closeStream() {
    clearTimers()
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }
  }

  function applySnapshot(data) {
    snapshot.value = data
    if (Array.isArray(data.history) && data.history.length > 0) {
      cpuHistory.value = data.history.map((point) => point.cpu_percent)
      memoryHistory.value = data.history.map((point) => point.memory_percent)
    } else if (data?.host?.cpu) {
      cpuHistory.value = [...cpuHistory.value.slice(-29), data.host.cpu.percent]
      if (data?.host?.memory) {
        memoryHistory.value = [...memoryHistory.value.slice(-29), data.host.memory.percent]
      }
    }
    status.value = 'connected'
    errorMessage.value = ''
  }

  async function fetchOnce() {
    try {
      const resp = await fetch('/api/metrics', { credentials: 'same-origin' })
      if (resp.status === 401) {
        closeStream()
        onUnauthorized?.()
        return false
      }
      if (!resp.ok) {
        errorMessage.value = `Server returned HTTP ${resp.status} while reading metrics.`
        status.value = 'error'
        return false
      }
      const data = await resp.json()
      applySnapshot(data)
      return true
    } catch {
      errorMessage.value = 'Connection to hryalabs metrics endpoint was interrupted.'
      status.value = 'error'
      return false
    }
  }

  async function connect() {
    closeStream()
    status.value = snapshot.value ? 'reconnecting' : 'connecting'
    errorMessage.value = ''

    const ok = await fetchOnce()
    if (!ok) {
      scheduleReconnect()
      return
    }

    eventSource = new EventSource('/api/stream', { withCredentials: true })

    eventSource.addEventListener('metrics', (event) => {
      try {
        const parsed = JSON.parse(event.data)
        applySnapshot(parsed)
      } catch {
        errorMessage.value = 'Received malformed telemetry payload.'
      }
    })

    eventSource.onerror = async () => {
      closeStream()
      // Distinguish expired session (401) from temporary network drop.
      const check = await fetch('/api/auth/me', { credentials: 'same-origin' }).catch(() => null)
      if (check && check.status === 401) {
        onUnauthorized?.()
        return
      }
      status.value = 'reconnecting'
      errorMessage.value = 'Live stream disconnected. Reconnecting automatically.'
      scheduleReconnect()
    }
  }

  function scheduleReconnect() {
    clearTimers()
    reconnectTimer = setTimeout(() => {
      connect()
    }, 3000)
  }

  function disconnect() {
    closeStream()
    status.value = 'idle'
    snapshot.value = null
    cpuHistory.value = []
    memoryHistory.value = []
    errorMessage.value = ''
  }

  onBeforeUnmount(() => {
    closeStream()
  })

  return {
    snapshot,
    status,
    errorMessage,
    cpuHistory,
    memoryHistory,
    connect,
    disconnect,
    fetchOnce,
  }
}
