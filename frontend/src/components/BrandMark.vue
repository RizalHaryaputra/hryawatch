<script setup>
defineProps({
  size: { type: Number, default: 28 },
})
</script>

<template>
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 64 64"
    :width="size"
    :height="size"
    aria-hidden="true"
    class="shrink-0"
  >
    <rect x="2" y="2" width="60" height="60" rx="12" fill="#181B1F" stroke="#2B3139" stroke-width="2.5" />
    <line x1="14" y1="3.2" x2="50" y2="3.2" stroke="#3A424D" stroke-width="1" />
    <path
      d="M20 32 H25.5 L29.2 21.5 L34.8 42.5 L38.5 32 H44"
      fill="none"
      stroke="#E5A93B"
      stroke-width="4.6"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
    <rect x="15" y="15" width="7.2" height="34" rx="1.6" fill="#F2F4F7" />
    <rect x="41.8" y="15" width="7.2" height="34" rx="1.6" fill="#F2F4F7" />
  </svg>
</template>
