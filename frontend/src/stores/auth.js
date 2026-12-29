import { defineStore } from 'pinia'
import { api, clearAuth, getToken, getUser, setToken, setUser } from '../api'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: getToken(),
    user: getUser(),
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token),
    isAdmin: (state) => state.user?.role === 'admin',
    canEdit: (state) => ['admin', 'editor'].includes(state.user?.role),
  },
  actions: {
    applyAuth(data) {
      this.token = data.access_token
      this.user = data.user
      setToken(data.access_token)
      setUser(data.user)
      return data
    },
    async login(username, password) {
      const data = await api('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      })
      return this.applyAuth(data)
    },
    async setup(payload) {
      const data = await api('/auth/setup', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
      return this.applyAuth(data)
    },
    logout() {
      this.token = ''
      this.user = null
      clearAuth()
    },
  },
})
