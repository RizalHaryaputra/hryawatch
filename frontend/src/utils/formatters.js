export function formatBytes(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) {
    return 'N/A'
  }
  if (bytes === 0) {
    return '0 B'
  }
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let value = bytes
  let idx = 0
  while (value >= 1024 && idx < units.length - 1) {
    value /= 1024
    idx += 1
  }
  const decimals = idx >= 3 ? 2 : idx === 2 ? 1 : 0
  return `${value.toFixed(decimals)} ${units[idx]}`
}

export function formatMegabytes(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) {
    return 'N/A'
  }
  const mb = bytes / (1024 * 1024)
  if (mb >= 1024) {
    return `${(mb / 1024).toFixed(2)} GB`
  }
  return `${mb.toFixed(mb >= 100 ? 0 : 1)} MB`
}

export function formatDuration(seconds) {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) {
    return 'N/A'
  }
  const total = Math.max(0, Math.floor(seconds))
  const days = Math.floor(total / 86400)
  const hours = Math.floor((total % 86400) / 3600)
  const minutes = Math.floor((total % 3600) / 60)

  if (days > 0) {
    return `${days}d ${hours}h`
  }
  if (hours > 0) {
    return `${hours}h ${minutes}m`
  }
  if (minutes > 0) {
    return `${minutes}m`
  }
  return `${total}s`
}

export function formatClockTime(isoTimestamp) {
  if (!isoTimestamp) {
    return 'Waiting'
  }
  const date = new Date(isoTimestamp)
  if (Number.isNaN(date.getTime())) {
    return 'Waiting'
  }
  return date.toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

export function formatThroughput(bytesPerSec) {
  if (bytesPerSec === null || bytesPerSec === undefined || Number.isNaN(bytesPerSec)) {
    return '0 B/s'
  }
  if (bytesPerSec < 1024) {
    return `${Math.round(bytesPerSec)} B/s`
  }
  const kb = bytesPerSec / 1024
  if (kb < 1024) {
    return `${kb.toFixed(kb >= 100 ? 0 : 1)} KB/s`
  }
  const mb = kb / 1024
  return `${mb.toFixed(mb >= 100 ? 0 : 2)} MB/s`
}

export function thermalStatus(tempC) {
  if (tempC === null || tempC === undefined) {
    return { label: 'Sensor unavailable', tone: 'muted' }
  }
  if (tempC >= 80) {
    return { label: 'Hot', tone: 'crit' }
  }
  if (tempC >= 65) {
    return { label: 'Warm', tone: 'warn' }
  }
  return { label: 'Nominal', tone: 'ok' }
}
