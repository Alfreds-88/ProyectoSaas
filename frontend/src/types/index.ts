// ─── Auth ──────────────────────────────────────────────────────────────────
export interface Tenant {
  id: string;
  name: string;
  slug: string;
  plan: "trial" | "basic" | "pro" | "enterprise";
  status: "active" | "suspended" | "trial";
  created_at: string;
}

export interface User {
  id: string;
  tenant_id: string;
  email: string;
  role: "owner" | "manager" | "staff";
  name: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface MeResponse {
  user: User;
  tenant: Tenant;
  permissions: string[];
}

// ─── Reservations ──────────────────────────────────────────────────────────
export type ReservationStatus =
  | "pending"
  | "confirmed"
  | "seated"
  | "completed"
  | "cancelled";

export interface Reservation {
  id: string;
  tenant_id: string;
  customer_id: string | null;
  customer_name: string;
  customer_phone: string | null;
  party_size: number;
  reserved_at: string;
  status: ReservationStatus;
  source: string | null;
  table_ref: string | null;
  notes: string | null;
  reminder_sent: boolean;
  review_sent: boolean;
  created_at: string;
  updated_at: string;
  customer?: Customer | null;
}

export interface ReservationListResponse {
  items: Reservation[];
  meta: { total: number; page: number; limit: number; pages: number };
}

export interface ReservationCreate {
  customer_name: string;
  customer_phone?: string;
  party_size: number;
  reserved_at: string;
  notes?: string;
  table_ref?: string;
  source?: string;
}

// ─── Customers ──────────────────────────────────────────────────────────────
export interface Customer {
  id: string;
  tenant_id: string;
  phone: string;
  name: string | null;
  email: string | null;
  visit_count: number;
  last_visit: string | null;
  last_contact_at: string | null;
  opt_out_whatsapp: boolean;
  notes: string | null;
  created_at: string;
}

export interface CustomerListResponse {
  items: Customer[];
  meta: { total: number; page: number; limit: number };
}

// ─── WhatsApp ───────────────────────────────────────────────────────────────
export interface WhatsAppMessage {
  id: string;
  tenant_id: string;
  customer_id: string | null;
  wamid: string | null;
  direction: "inbound" | "outbound";
  from_phone: string;
  to_phone: string;
  message_type: string;
  body: string | null;
  status: string;
  sent_at: string;
}

export interface Conversation {
  customer_id: string | null;
  customer_name: string | null;
  customer_phone: string;
  last_message: string | null;
  last_message_at: string | null;
  unread_count: number;
  messages?: WhatsAppMessage[];
}

// ─── Analytics ──────────────────────────────────────────────────────────────
export interface OverviewStats {
  period_start: string;
  period_end: string;
  total_reservations: number;
  completed_reservations: number;
  cancelled_reservations: number;
  review_requests_sent: number;
  new_customers: number;
  returning_customers: number;
  total_messages_sent: number;
  total_messages_received: number;
}

export interface TenantSettings {
  tenant_id: string;
  whatsapp_phone_id: string | null;
  email_address: string | null;
  imap_server: string | null;
  google_maps_url: string | null;
  review_message_template: string | null;
  reminder_message_template: string | null;
  auto_reply_enabled: boolean;
  keywords: Record<string, string>;
  booking_link: string | null;
  timezone: string;
  updated_at: string;
}

// ─── API Errors ─────────────────────────────────────────────────────────────
export interface ApiError {
  detail: string | { msg: string; type: string }[];
}
