<script setup>
import { formatBytes, formatThroughput } from '../utils/formatters'

defineProps({
  network: { type: Object, required: true },
})
</script>

<template>
  <section
    aria-labelledby="host-network-heading"
    class="flex h-full flex-col justify-between rounded-md border border-[#2B3139] bg-[#181B1F] p-4 sm:p-5"
  >
    <div>
      <div class="mb-4 flex items-baseline justify-between gap-2 border-b border-[#2B3139] pb-3">
        <div>
          <p class="tabular-nums-mono text-xs text-[#95A0AF]">03 / Network I/O</p>
          <h2 id="host-network-heading" class="mt-0.5 text-base font-semibold text-[#F2F4F7]">
            Interface traffic
          </h2>
        </div>
        <span class="tabular-nums-mono rounded-sm border border-[#2B3139] bg-[#14171A] px-2 py-1 text-xs text-[#B4BDC9]">
          {{ network.interface || 'No NIC' }}
        </span>
      </div>

      <dl class="grid grid-cols-2 gap-4">
        <div class="rounded-sm border border-[#2B3139] bg-[#14171A] p-3.5">
          <dt class="text-xs text-[#B4BDC9]">Download (RX)</dt>
          <dd class="tabular-nums-mono mt-1.5 text-xl font-semibold text-[#F2F4F7]">
            {{ formatThroughput(network.rx_bytes_per_sec) }}
          </dd>
          <dd class="tabular-nums-mono mt-1 text-xs text-[#95A0AF]">
            {{ formatBytes(network.rx_total_bytes) }} total
          </dd>
        </div>

        <div class="rounded-sm border border-[#2B3139] bg-[#14171A] p-3.5">
          <dt class="text-xs text-[#B4BDC9]">Upload (TX)</dt>
          <dd class="tabular-nums-mono mt-1.5 text-xl font-semibold text-[#F2F4F7]">
            {{ formatThroughput(network.tx_bytes_per_sec) }}
          </dd>
          <dd class="tabular-nums-mono mt-1 text-xs text-[#95A0AF]">
            {{ formatBytes(network.tx_total_bytes) }} total
          </dd>
        </div>
      </dl>
    </div>

    <p class="mt-4 border-t border-[#2B3139] pt-3 text-xs text-[#95A0AF]">
      Live rate sampled every 3s from container network counters.
    </p>
  </section>
</template>
