import { create } from 'zustand'

/**
 * Access token kept in memory (Phase 1 wires refresh cookie / login).
 */
export const useAuthStore = create((set) => ({
  accessToken: null,
  user: null,
  setAccessToken: (accessToken) => set({ accessToken }),
  setUser: (user) => set({ user }),
  clearAuth: () => set({ accessToken: null, user: null }),
}))
