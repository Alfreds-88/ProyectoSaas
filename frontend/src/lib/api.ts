/**
 * lib/api.ts
 *
 * Axios instance with:
 *   - Automatic Authorization: Bearer header injection
 *   - 401 → silent refresh token exchange → retry original request
 *   - 403 → redirect to login
 */
import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";
import { useAuthStore } from "@/store/auth";
import type {
  Customer, CustomerListResponse,
  MeResponse, OverviewStats, Reservation,
  ReservationCreate, ReservationListResponse,
  TenantSettings, TokenPair, WhatsAppMessage, Conversation,
} from "@/types";

const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export const api = axios.create({
  baseURL: BASE_URL,
  headers: { "Content-Type": "application/json" },
  timeout: 15000,
});

// ─── Request interceptor: inject access token ────────────────────────────────
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = useAuthStore.getState().accessToken;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ─── Response interceptor: handle 401 → refresh ──────────────────────────────
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}> = [];

function processQueue(error: unknown, token: string | null = null) {
  failedQueue.forEach((p) => (error ? p.reject(error) : p.resolve(token!)));
  failedQueue = [];
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean;
    };

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        }).then((token) => {
          originalRequest.headers.Authorization = `Bearer ${token}`;
          return api(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      const refreshToken = useAuthStore.getState().refreshToken;
      if (!refreshToken) {
        useAuthStore.getState().logout();
        processQueue(error, null);
        isRefreshing = false;
        if (typeof window !== "undefined") window.location.href = "/login";
        return Promise.reject(error);
      }

      try {
        const { data } = await axios.post<{ access_token: string }>(
          `${BASE_URL}/auth/refresh`,
          { refresh_token: refreshToken }
        );
        useAuthStore.getState().setAccessToken(data.access_token);
        processQueue(null, data.access_token);
        originalRequest.headers.Authorization = `Bearer ${data.access_token}`;
        return api(originalRequest);
      } catch (refreshErr) {
        processQueue(refreshErr, null);
        useAuthStore.getState().logout();
        if (typeof window !== "undefined") window.location.href = "/login";
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

// ─── Auth ─────────────────────────────────────────────────────────────────────
export const authApi = {
  login: (email: string, password: string) =>
    api.post<TokenPair & { tenant: unknown }>("/auth/login", { email, password }),
  register: (data: {
    email: string; password: string; name: string; restaurant_name: string;
  }) => api.post("/auth/register", data),
  logout: () => api.post("/auth/logout"),
  me: () => api.get<MeResponse>("/auth/me"),
};

// ─── Reservations ─────────────────────────────────────────────────────────────
export const reservationsApi = {
  list: (params?: {
    date?: string; status?: string; page?: number; limit?: number;
  }) => api.get<ReservationListResponse>("/reservations", { params }),

  today: () => api.get<Reservation[]>("/reservations/today"),

  get: (id: string) => api.get<Reservation>(`/reservations/${id}`),

  create: (data: ReservationCreate) =>
    api.post<Reservation>("/reservations", data),

  update: (id: string, data: Partial<ReservationCreate>) =>
    api.patch<Reservation>(`/reservations/${id}`, data),

  updateStatus: (id: string, status: string) =>
    api.patch<Reservation>(`/reservations/${id}/status`, { status }),

  cancel: (id: string) => api.delete(`/reservations/${id}`),
};

// ─── Customers ────────────────────────────────────────────────────────────────
export const customersApi = {
  list: (params?: {
    search?: string; page?: number; limit?: number; sort_by?: string;
  }) => api.get<CustomerListResponse>("/customers", { params }),

  get: (id: string) => api.get<Customer>(`/customers/${id}`),

  create: (data: { phone: string; name?: string; email?: string; notes?: string }) =>
    api.post<Customer>("/customers", data),

  update: (id: string, data: Partial<Customer>) =>
    api.patch<Customer>(`/customers/${id}`, data),

  reservations: (id: string, params?: { page?: number; limit?: number }) =>
    api.get<Reservation[]>(`/customers/${id}/reservations`, { params }),

  optOut: (id: string) => api.post(`/customers/${id}/opt-out`),
};

// ─── WhatsApp ─────────────────────────────────────────────────────────────────
export const whatsappApi = {
  conversations: (params?: { page?: number; limit?: number }) =>
    api.get<Conversation[]>("/whatsapp/conversations", { params }),

  messages: (phone: string, params?: { limit?: number; before?: string }) =>
    api.get<WhatsAppMessage[]>(`/whatsapp/conversations/${phone}`, { params }),

  send: (data: {
    to_phone: string; message_type?: string; body?: string;
  }) => api.post<WhatsAppMessage>("/whatsapp/send", data),
};

// ─── Analytics ────────────────────────────────────────────────────────────────
export const analyticsApi = {
  overview: (params?: { from_date?: string; to_date?: string }) =>
    api.get<OverviewStats>("/analytics/overview", { params }),

  reservations: (params?: {
    from_date?: string; to_date?: string; group_by?: string;
  }) => api.get("/analytics/reservations", { params }),

  reviews: (params?: { from_date?: string; to_date?: string }) =>
    api.get("/analytics/reviews", { params }),

  messages: (params?: { from_date?: string; to_date?: string }) =>
    api.get("/analytics/messages", { params }),

  customers: (params?: { from_date?: string; to_date?: string }) =>
    api.get("/analytics/customers", { params }),
};

// ─── Settings ─────────────────────────────────────────────────────────────────
export const settingsApi = {
  get: () => api.get<TenantSettings>("/settings"),

  updateWhatsApp: (data: { phone_number_id: string; access_token: string }) =>
    api.put<TenantSettings>("/settings/whatsapp", data),

  updateEmail: (data: {
    email: string; password: string; imap_server?: string;
  }) => api.put<TenantSettings>("/settings/email", data),

  updateTemplates: (data: {
    review_message?: string;
    reminder_message?: string;
    keywords?: Record<string, string>;
    booking_link?: string;
    google_maps_url?: string;
  }) => api.put<TenantSettings>("/settings/templates", data),

  testWhatsApp: (phone: string) =>
    api.post("/settings/whatsapp/test", { phone }),
};
