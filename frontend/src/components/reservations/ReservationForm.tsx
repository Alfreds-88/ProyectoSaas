"use client";
import { useState } from "react";
import { reservationsApi } from "@/lib/api";
import { useToast } from "@/components/shared/Toaster";
import type { Reservation, ReservationCreate } from "@/types";

interface Props {
  existing?: Reservation;
  onSuccess: () => void;
  onCancel: () => void;
}

export function ReservationForm({ existing, onSuccess, onCancel }: Props) {
  const toast = useToast((s) => s.add);
  const [loading, setLoading] = useState(false);

  const toLocalInput = (iso?: string) => {
    if (!iso) return "";
    const d = new Date(iso);
    return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
      .toISOString()
      .slice(0, 16);
  };

  const [form, setForm] = useState({
    customer_name: existing?.customer_name ?? "",
    customer_phone: existing?.customer_phone ?? "",
    party_size: existing?.party_size ?? 2,
    reserved_at: toLocalInput(existing?.reserved_at),
    notes: existing?.notes ?? "",
    table_ref: existing?.table_ref ?? "",
    source: existing?.source ?? "direct",
  });

  function set(field: string, value: string | number) {
    setForm((f) => ({ ...f, [field]: value }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const payload: ReservationCreate = {
        customer_name: form.customer_name,
        customer_phone: form.customer_phone || undefined,
        party_size: Number(form.party_size),
        reserved_at: new Date(form.reserved_at).toISOString(),
        notes: form.notes || undefined,
        table_ref: form.table_ref || undefined,
        source: form.source,
      };
      if (existing) {
        await reservationsApi.update(existing.id, payload);
        toast("Reserva actualizada", "success");
      } else {
        await reservationsApi.create(payload);
        toast("Reserva creada correctamente", "success");
      }
      onSuccess();
    } catch {
      toast("Error al guardar la reserva", "error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div className="col-span-2">
          <label className="label">Nombre del cliente *</label>
          <input className="input" value={form.customer_name}
            onChange={(e) => set("customer_name", e.target.value)}
            placeholder="María García" required />
        </div>
        <div>
          <label className="label">Teléfono (WhatsApp)</label>
          <input className="input" value={form.customer_phone}
            onChange={(e) => set("customer_phone", e.target.value)}
            placeholder="+34 612 345 678" />
        </div>
        <div>
          <label className="label">Personas *</label>
          <input type="number" className="input" min={1} max={50}
            value={form.party_size}
            onChange={(e) => set("party_size", e.target.value)} required />
        </div>
        <div className="col-span-2">
          <label className="label">Fecha y hora *</label>
          <input type="datetime-local" className="input" value={form.reserved_at}
            onChange={(e) => set("reserved_at", e.target.value)} required />
        </div>
        <div>
          <label className="label">Mesa</label>
          <input className="input" value={form.table_ref}
            onChange={(e) => set("table_ref", e.target.value)}
            placeholder="Mesa 5" />
        </div>
        <div>
          <label className="label">Origen</label>
          <select className="input" value={form.source}
            onChange={(e) => set("source", e.target.value)}>
            <option value="direct">Directo</option>
            <option value="thefork">TheFork</option>
            <option value="phone">Teléfono</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="email">Email</option>
          </select>
        </div>
        <div className="col-span-2">
          <label className="label">Notas</label>
          <textarea className="input min-h-[80px] resize-none"
            value={form.notes}
            onChange={(e) => set("notes", e.target.value)}
            placeholder="Alergias, peticiones especiales..." />
        </div>
      </div>
      <div className="flex gap-3 pt-2">
        <button type="button" onClick={onCancel} className="btn-secondary flex-1">Cancelar</button>
        <button type="submit" disabled={loading} className="btn-primary flex-1">
          {loading ? "Guardando..." : existing ? "Guardar cambios" : "Crear reserva"}
        </button>
      </div>
    </form>
  );
}
