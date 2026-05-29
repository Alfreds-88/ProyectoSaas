/**
 * store/auth.ts
 * Zustand store for authentication state.
 * Persists tokens to localStorage for page refresh survival.
 */
import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { User, Tenant } from "@/types";

interface AuthState {
  user: User | null;
  tenant: Tenant | null;
  permissions: string[];
  accessToken: string | null;
  refreshToken: string | null;

  setAuth: (data: {
    user: User;
    tenant: Tenant;
    permissions: string[];
    accessToken: string;
    refreshToken: string;
  }) => void;
  setAccessToken: (token: string) => void;
  updateTenant: (tenant: Tenant) => void;
  logout: () => void;
  isAuthenticated: () => boolean;
  hasPermission: (permission: string) => boolean;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      tenant: null,
      permissions: [],
      accessToken: null,
      refreshToken: null,

      setAuth: ({ user, tenant, permissions, accessToken, refreshToken }) =>
        set({ user, tenant, permissions, accessToken, refreshToken }),

      setAccessToken: (accessToken) => set({ accessToken }),

      updateTenant: (tenant) => set({ tenant }),

      logout: () =>
        set({
          user: null,
          tenant: null,
          permissions: [],
          accessToken: null,
          refreshToken: null,
        }),

      isAuthenticated: () => !!get().accessToken && !!get().user,

      hasPermission: (permission: string) =>
        get().permissions.includes(permission),
    }),
    {
      name: "restaurantos-auth",
      // Only persist tokens and minimal user info
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        user: state.user,
        tenant: state.tenant,
        permissions: state.permissions,
      }),
    }
  )
);
