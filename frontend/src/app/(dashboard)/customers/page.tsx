"use client";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { format } from "date-fns";
import { customersApi } from "@/lib/api";
import type { Customer, Reservation } from "@/types";
import { StatusBadge } from "@/components/ui/StatusBadge";
import type { ReservationStatus } from "@/types";
import { useToast } from "@/components/shared/Toaster";

export default function CustomersPage() {
  const qc = useQueryClient();
  const toast = useToast((s) => s.add);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Customer | null>(null);
  const [debouncedSearch, setDebouncedSearch] = useState("");

  function handleSearch(v: string) {
    setSearch(v);
    clearTimeout((window as unknown as {_st?: ReturnType<typeof setTimeout>})._st);
    (window as unknown as {_st?: ReturnType<typeof setTimeout>})._st = setTimeout(() => setDebouncedSearch(v), 300);
  }

  const { data, isLoading } = useQuery({
    queryKey: ["customers", debouncedSearch, page],
    queryFn: async () => {
      const { data } = await customersApi.list({ search: debouncedSearch||undefined, page, limit: 25 });
      return data;
    },
  });

  const { data: custReservations = [] } = useQuery({
    queryKey: ["customer-reservations", selected?.id],
    queryFn: async () => {
      if (!selected) return [];
      const { data } = await customersApi.reservations(selected.id, { limit: 10 });
      return data;
    },
    enabled: !!selected,
  });

  async function handleOptOut(c: Customer) {
    if (!confirm(`¿Dar de baja a ${c.name||c.phone} de las notificaciones WhatsApp?`)) return;
    try {
      await customersApi.optOut(c.id);
      toast("Cliente dado de baja de WhatsApp", "info");
      qc.invalidateQueries({ queryKey: ["customers"] });
      if (selected?.id === c.id) setSelected({ ...c, opt_out_whatsapp: true });
    } catch { toast("Error al actualizar", "error"); }
  }

  return (
    <div className="flex h-screen overflow-hidden">
      {/* List */}
      <div className="w-96 border-r border-slate-200 bg-white flex flex-col">
        <div className="px-4 py-4 border-b border-slate-100 space-y-3">
          <h1 className="text-lg font-semibold">Clientes</h1>
          <input className="input" placeholder="Buscar por nombre, teléfono..." value={search}
            onChange={e=>handleSearch(e.target.value)}/>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-10">
            <div className="w-6 h-6 border-2 border-brand-500 border-t-transparent rounded-full animate-spin"/>
          </div>
        ) : (
          <div className="flex-1 overflow-y-auto divide-y divide-slate-50">
            {(data?.items||[]).map(c=>(
              <button key={c.id} onClick={()=>setSelected(c)}
                className={`w-full text-left px-4 py-3.5 hover:bg-slate-50 transition-colors ${selected?.id===c.id?"bg-brand-50 border-l-2 border-l-brand-500":""}`}>
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-full bg-slate-100 flex items-center justify-center text-slate-600 font-semibold text-sm shrink-0">
                    {(c.name||c.phone)[0]?.toUpperCase()}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="font-medium text-sm text-slate-900 truncate">{c.name||"Sin nombre"}</p>
                    <p className="text-xs text-slate-500 font-mono">{c.phone}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <p className="text-sm font-bold text-brand-600">{c.visit_count}v</p>
                    {c.opt_out_whatsapp && <span className="text-xs text-red-500">opt-out</span>}
                  </div>
                </div>
              </button>
            ))}
          </div>
        )}

        {/* Pagination */}
        {data && data.meta.total > 25 && (
          <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-sm">
            <span className="text-slate-500">{data.meta.total} clientes</span>
            <div className="flex gap-1">
              <button onClick={()=>setPage(p=>Math.max(1,p-1))} disabled={page===1} className="btn-secondary py-1 px-2 text-xs disabled:opacity-50">‹</button>
              <span className="px-2 py-1">{page}</span>
              <button onClick={()=>setPage(p=>p+1)} disabled={page>=(data.meta.total/25)} className="btn-secondary py-1 px-2 text-xs disabled:opacity-50">›</button>
            </div>
          </div>
        )}
      </div>

      {/* Detail */}
      <div className="flex-1 overflow-y-auto bg-slate-50 p-6">
        {!selected ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <p className="text-5xl mb-3">👥</p>
              <p className="text-slate-600 font-medium">Selecciona un cliente</p>
            </div>
          </div>
        ) : (
          <div className="max-w-2xl space-y-5">
            {/* Profile card */}
            <div className="card p-6">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-4">
                  <div className="w-14 h-14 rounded-full bg-brand-100 flex items-center justify-center text-brand-600 font-bold text-xl">
                    {(selected.name||selected.phone)[0]?.toUpperCase()}
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">{selected.name||"Sin nombre"}</h2>
                    <p className="text-slate-500 font-mono text-sm">{selected.phone}</p>
                    {selected.email && <p className="text-slate-500 text-sm">{selected.email}</p>}
                  </div>
                </div>
                {!selected.opt_out_whatsapp && (
                  <button onClick={()=>handleOptOut(selected)} className="text-xs text-red-500 hover:text-red-700 border border-red-200 px-2 py-1 rounded">
                    Dar de baja WA
                  </button>
                )}
              </div>

              <div className="grid grid-cols-3 gap-4 pt-4 border-t border-slate-100">
                <div className="text-center">
                  <p className="text-2xl font-bold text-brand-600">{selected.visit_count}</p>
                  <p className="text-xs text-slate-500">Visitas</p>
                </div>
                <div className="text-center">
                  <p className="text-sm font-semibold text-slate-700">
                    {selected.last_visit ? format(new Date(selected.last_visit),"dd/MM/yyyy") : "—"}
                  </p>
                  <p className="text-xs text-slate-500">Última visita</p>
                </div>
                <div className="text-center">
                  <p className="text-sm font-semibold">
                    {selected.opt_out_whatsapp
                      ? <span className="text-red-500">Baja</span>
                      : <span className="text-green-600">Activo</span>}
                  </p>
                  <p className="text-xs text-slate-500">WhatsApp</p>
                </div>
              </div>

              {selected.notes && (
                <div className="mt-4 p-3 bg-slate-50 rounded-lg">
                  <p className="text-xs text-slate-400 uppercase font-medium mb-1">Notas</p>
                  <p className="text-sm text-slate-700">{selected.notes}</p>
                </div>
              )}
            </div>

            {/* Reservation history */}
            <div className="card p-5">
              <h3 className="font-semibold text-slate-900 mb-3">Historial de reservas</h3>
              {custReservations.length===0 ? (
                <p className="text-sm text-slate-500">Sin reservas registradas</p>
              ) : (
                <div className="space-y-2">
                  {custReservations.map((r: Reservation)=>(
                    <div key={r.id} className="flex items-center justify-between py-2 border-b border-slate-50 last:border-0">
                      <div>
                        <p className="text-sm font-medium">{format(new Date(r.reserved_at),"dd/MM/yyyy HH:mm")}</p>
                        <p className="text-xs text-slate-500">{r.party_size} personas · {r.source||"directo"}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {r.review_sent && <span className="text-xs text-yellow-600">⭐</span>}
                        <StatusBadge status={r.status as ReservationStatus}/>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
