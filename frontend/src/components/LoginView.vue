<script setup>
import { ref } from 'vue'
import BrandMark from './BrandMark.vue'

const props = defineProps({
  error: { type: String, default: '' },
  submitting: { type: Boolean, default: false },
})

const emit = defineEmits(['submit'])

const username = ref('')
const password = ref('')
const validationError = ref('')

function handleSubmit() {
  validationError.value = ''
  const trimmedUser = username.value.trim()
  if (!trimmedUser || !password.value) {
    validationError.value = 'Enter both your username and password.'
    return
  }
  emit('submit', { username: trimmedUser, password: password.value })
}
</script>

<template>
  <div class="flex min-h-dvh flex-col justify-center bg-[#111315] px-4 py-10 sm:px-6">
    <main class="mx-auto w-full max-w-sm">
      <div class="mb-6">
        <div class="flex items-center gap-3">
          <BrandMark :size="40" />
          <div>
            <p class="tabular-nums-mono text-xs text-[#95A0AF]">Self-hosted telemetry</p>
            <h1 class="text-2xl font-semibold tracking-tight text-[#F2F4F7]">hryawatch</h1>
          </div>
        </div>
        <p class="mt-2.5 text-sm text-[#B4BDC9]">
          Sign in to inspect host health, NAS capacity, and Docker containers.
        </p>
      </div>

      <section
        aria-label="Operator sign in"
        class="rounded-md border border-[#2B3139] bg-[#181B1F] p-5 sm:p-6"
      >
        <form class="space-y-4" novalidate @submit.prevent="handleSubmit">
          <div>
            <label for="login-username" class="mb-1.5 block text-sm font-medium text-[#F2F4F7]">
              Username
            </label>
            <input
              id="login-username"
              v-model="username"
              type="text"
              autocomplete="username"
              placeholder="admin"
              :disabled="submitting"
              class="min-h-[44px] w-full rounded-md border border-[#6B7583] bg-[#111315] px-3 text-sm text-[#F2F4F7] placeholder-[#95A0AF] focus:border-[#E5A93B]"
            />
          </div>

          <div>
            <label for="login-password" class="mb-1.5 block text-sm font-medium text-[#F2F4F7]">
              Password
            </label>
            <input
              id="login-password"
              v-model="password"
              type="password"
              autocomplete="current-password"
              placeholder="Enter admin password"
              :disabled="submitting"
              class="min-h-[44px] w-full rounded-md border border-[#6B7583] bg-[#111315] px-3 text-sm text-[#F2F4F7] placeholder-[#95A0AF] focus:border-[#E5A93B]"
            />
          </div>

          <div
            v-if="validationError || error"
            role="alert"
            class="rounded-md border border-[#F87171]/60 bg-[#2A181A] px-3 py-2.5 text-sm text-[#F87171]"
          >
            {{ validationError || error }}
          </div>

          <button
            type="submit"
            :disabled="submitting"
            class="min-h-[44px] w-full rounded-md bg-[#E5A93B] px-4 text-sm font-semibold text-[#111315] transition-colors hover:bg-[#F0BC56] active:bg-[#D19428] disabled:opacity-60"
          >
            {{ submitting ? 'Signing in...' : 'Sign in to dashboard' }}
          </button>
        </form>
      </section>
    </main>
  </div>
</template>
