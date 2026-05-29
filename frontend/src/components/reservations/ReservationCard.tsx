"use client";
import { useState } from "react";
import { format } from "date-fns";
import { es } from "date-fns/locale";
import type { Reservation, ReservationStatus } from "@/types";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { reservationsApi } from "@/lib/api";
import { useToast } from "@/components/shared/Toaster";

const NEXT_STATUS: Record<ReservationStatus, ReservationStatus | null> = {
  pending:   "confirmed",
  confirmed: "seated",
  seated:    "completed",
  completed: null,
  cancelled: null,
};

const NEXT_LABEL: Record<ReservationStatus, string> = {
  pending:   "Confirmar",
  confirmed: "Sentar",
  seated:    "Completar ✓",
  completed: "",
  cancelled: "",
};

interface Props {
  reservation: Reservation;
  onUpdated: (r: Reservation) => void;
}

export function ReservationCard({ reservation: r, onUpdated }: Props) {
  const [loading, setLoading] = useState(false);
  const toast = useToast((s) => s.add);

  async function advance() {
    const next = NEXT_STATUS[r.status as ReservationStatus];
    if (!next) return;
    setLoading(true);
    try {
      const { data } = await reservationsApi.updateStatus(r.id, next);
      onUpdated(data);
      if (next === "completed") {
        toast("Reserva completada — solicitud de reseña enviada 🌟", "success");
      }
    } catch {
      toast("Error al actualizar el estado", "error");
    } finally {
      setLoading(false);
    }
  }

  async function cancel() {
    if (!confirm(`¿Cancelar la reserva de ${r.customer_name}?`)) return;
    setLoading(true);
    try {
      await reservationsApi.cancel(r.id);
      onUpdated({ ...r, status: "cancelled" });
      toast("Reserva cancelada", "info");
    } catch {
      toast("Error al cancelar", "error");
    } finally {
      setLoading(false);
    }
  }

  const nextStatus = NEXT_STATUS[r.status as ReservationStatus];
  const time = format(new Date(r.reserved_at), "HH:mm");

  return (
    <div
      className={`card p-4 border-l-4 ${
        r.status === "seated"    ? "border-l-purple-400" :
        r.status === "completed" ? "border-l-green-400 opacity-70" :
        r.status === "cancelled" ? "border-l-red-300 opacity-50" :
                                   "border-l-brand-500"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-base font-semibold text-slate-900">{time}</span>
            <StatusBadge status={r.status as ReservationStatus} />
            {r.review_sent && (
              <span className="text-xs text-green-600 font-medium">⭐ Reseña enviada</span>
            )}
          </div>
          <p className="font-medium text-slate-800 mt-1 truncate">{r.customer_name}</p>
          <div className="flex items-center gap-3 mt-1 text-sm text-slate-500">
            <span>👥 {r.party_size} personas</span>
            {r.table_ref && <span>🪑 Mesa {r.table_ref}</span>}
            {r.customer_phone && (
              <span className="font-mono text-xs">{r.customer_phone}</span>
            )}
          </div>
          {r.notes && (
            <p className="mt-1.5 text-xs text-slate-500 bg-slate-50 px-2 py-1 rounded italic truncate">
              {r.notes}
            </p>
          )}
        </div>

        {r.status !== "completed" && r.status !== "cancelled" && (
          <div className="flex flex-col gap-1.5 shrink-0">
            {nextStatus && (
              <button
                onClick={advance}
                disabled={loading}
                className="btn-primary text-xs px-3 py-1.5"
              >
                {loading ? "..." : NEXT_LABEL[r.status as ReservationStatus]}
              </button>
            )}
            <button
              onClick={cancel}
              disabled={loading}
              className="text-xs text-red-500 hover:text-red-700 hover:underline"
            >
              Cancelar
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

/* ── Create Reservation Modal ──────────────────────────────────────────── */
interface ModalProps {
  onCreated: (r: Reservation) => void;
  onClose: () => void;
}

export function CreateReservationModal({ onCreated, onClose }: ModalProps) {
  const toast = useToast((s) => s.add);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    customer_name: "",
    customer_phone: "",
    party_size: 2,
    reserved_at: new Date().toISOString().slice(0, 16),
    notes: "",
    table_ref: "",
    source: "direct",
  });

  function set(key: string, value: string | number) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await reservationsApi.create({
        ...form,
        reserved_at: new Date(form.reserved_at).toISOString(),
        party_size: Number(form.party_size),
      });
      toast("Reserva creada correctamente", "success");
      onCreated(data);
      onClose();
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })
        ?.response?.data?.detail;
      toast(typeof msg === "string" ? msg : "Error al crear la reserva", "error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="card w-full max-w-lg p-6">
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-lg font-semibold text-slate-900">Nueva reserva</h2>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600 text-xl">✕</button>
        </div>

        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="col-span-2">
              <label className="label">Nombre del cliente *</label>
              <input
                className="input"
                value={form.customer_name}
                onChange={(e) => set("customer_name", e.target.value)}
                placeholder="María García"
                required
              />
            </div>
            <div>
              <label className="label">Teléfono</label>
              <input
                className="input"
                value={form.customer_phone}
                onChange={(e) => set("customer_phone", e.target.value)}
                placeholder="+34 612 345 678"
              />
            </div>
            <div>
              <label className="label">Personas *</label>
              <input
                type="number"
                className="input"
                value={form.party_size}
                onChange={(e) => set("party_size", Number(e.target.value))}
                min={1}
                max={50}
                required
              />
            </div>
            <div className="col-span-2">
              <label className="label">Fecha y hora *</label>
              <input
                type="datetime-local"
                className="input"
                value={form.reserved_at}
                onChange={(e) => set("reserved_at", e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label">Mesa</label>
              <input
                className="input"
                value={form.table_ref}
                onChange={(e) => set("table_ref", e.target.value)}
                placeholder="Ej: T5, Terraza 2"
              />
            </div>
            <div>
              <label className="label">Origen</label>
              <select
                className="input"
                value={form.source}
                onChange={(e) => set("source", e.target.value)}
              >
                <option value="direct">Directo</option>
                <option value="thefork">TheFork</option>
                <option value="phone">Teléfono</option>
                <option value="whatsapp">WhatsApp</option>
                <option value="email">Email</option>
              </select>
            </div>
            <div className="col-span-2">
              <label className="label">Notas</label>
              <textarea
                className="input resize-none"
                rows={2}
                value={form.notes}
                onChange={(e) => set("notes", e.target.value)}
                placeholder="Alergia a mariscos, cumpleaños..."
              />
            </div>
          </div>

          <div className="flex gap-3 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary flex-1">
              Cancelar
            </button>
            <button type="submit" disabled={loading} className="btn-primary flex-1">
              {loading ? "Creando..." : "Crear reserva"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
