import { ref } from 'vue'

export function useAuth() {
  const checking = ref(true)
  const authenticated = ref(false)
  const username = ref('')
  const authError = ref('')
  const submitting = ref(false)

  async function checkSession() {
    checking.value = true
    authError.value = ''
    try {
      const response = await fetch('/api/auth/me', {
        credentials: 'same-origin',
      })
      if (response.ok) {
        const data = await response.json()
        authenticated.value = Boolean(data.authenticated)
        username.value = data.username || ''
      } else {
        authenticated.value = false
        username.value = ''
      }
    } catch {
      authenticated.value = false
      username.value = ''
    } finally {
      checking.value = false
    }
  }

  async function login(user, pass) {
    submitting.value = true
    authError.value = ''
    try {
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: user, password: pass }),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({}))
        authError.value = body.detail || 'Sign-in failed. Verify your credentials and try again.'
        return false
      }
      const data = await response.json()
      authenticated.value = true
      username.value = data.username || user
      return true
    } catch {
      authError.value = 'Could not reach the hryawatch server. Check that the container is running.'
      return false
    } finally {
      submitting.value = false
    }
  }

  async function logout() {
    try {
      await fetch('/api/auth/logout', {
        method: 'POST',
        credentials: 'same-origin',
      })
    } finally {
      authenticated.value = false
      username.value = ''
    }
  }

  function handleUnauthorized() {
    authenticated.value = false
    username.value = ''
  }

  return {
    checking,
    authenticated,
    username,
    authError,
    submitting,
    checkSession,
    login,
    logout,
    handleUnauthorized,
  }
}
