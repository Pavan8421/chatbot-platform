import { create } from 'zustand'

/**
 * Access token kept in memory; refresh token lives in httpOnly cookie.
 */
export const useAuthStore = create((set) => ({
  accessToken: null,
  user: null,
  /** false until bootstrap (refresh attempt) finishes */
  authReady: false,

  setSession: ({ accessToken, user }) =>
    set({
      accessToken,
      user,
      authReady: true,
    }),

  setAccessToken: (accessToken) => set({ accessToken }),
  setUser: (user) => set({ user }),

  clearAuth: () =>
    set({
      accessToken: null,
      user: null,
      authReady: true,
    }),

  setAuthReady: (authReady) => set({ authReady }),
}))
