"use client";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { reservationsApi } from "@/lib/api";
import type { Reservation, ReservationStatus } from "@/types";
import { ReservationCard, CreateReservationModal } from "@/components/reservations/ReservationCard";
import { StatusBadge } from "@/components/ui/StatusBadge";

const STATUS_ORDER: ReservationStatus[] = ["pending","confirmed","seated","completed","cancelled"];

export default function ReservationsPage() {
  const qc = useQueryClient();
  const [selectedDate, setSelectedDate] = useState(new Date().toISOString().slice(0,10));
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [showCreate, setShowCreate] = useState(false);
  const [view, setView] = useState<"list"|"board">("list");
  const isToday = selectedDate === new Date().toISOString().slice(0,10);

  const { data: reservations=[], isLoading } = useQuery({
    queryKey: ["reservations", selectedDate, statusFilter],
    queryFn: async () => {
      if (isToday && statusFilter==="all") {
        const { data } = await reservationsApi.today();
        return data;
      }
      const { data } = await reservationsApi.list({
        date: selectedDate,
        status: statusFilter!=="all" ? statusFilter : undefined,
        limit: 100,
      });
      return data.items;
    },
    refetchInterval: isToday ? 30000 : false,
  });

  function handleUpdated(updated: Reservation) {
    qc.setQueryData(["reservations", selectedDate, statusFilter],
      (old: Reservation[]|undefined) => (old??[]).map(r => r.id===updated.id ? updated : r));
  }

  function handleCreated(r: Reservation) {
    qc.setQueryData(["reservations", selectedDate, statusFilter],
      (old: Reservation[]|undefined) => [r, ...(old??[])]);
  }

  const counts = reservations.reduce((acc, r) => {
    acc[r.status] = (acc[r.status]??0)+1; return acc;
  }, {} as Record<string,number>);

  const totalCovers = reservations.filter(r=>r.status!=="cancelled").reduce((s,r)=>s+r.party_size,0);

  const byStatus = STATUS_ORDER.reduce((acc,s) => {
    acc[s] = reservations.filter(r=>r.status===s); return acc;
  }, {} as Record<ReservationStatus, Reservation[]>);

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reservas</h1>
          <p className="text-slate-500 text-sm mt-0.5">
            {isLoading ? "Cargando..." : `${reservations.length} reservas · ${totalCovers} comensales`}
          </p>
        </div>
        <button onClick={()=>setShowCreate(true)} className="btn-primary flex items-center gap-2">
          <span>+</span> Nueva reserva
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        {[
          { label:"Confirmadas", status:"confirmed" },
          { label:"En mesa",     status:"seated" },
          { label:"Completadas", status:"completed" },
          { label:"Canceladas",  status:"cancelled" },
        ].map(({ label, status }) => (
          <div key={status}
            className={`card p-4 cursor-pointer hover:shadow-md transition-all ${statusFilter===status?"ring-2 ring-brand-500":""}`}
            onClick={()=>setStatusFilter(statusFilter===status?"all":status)}>
            <p className="text-2xl font-bold">{counts[status]??0}</p>
            <p className="text-sm text-slate-500 mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3 mb-5">
        <input type="date" className="input w-auto" value={selectedDate}
          onChange={e=>setSelectedDate(e.target.value)} />
        <select className="input w-auto" value={statusFilter}
          onChange={e=>setStatusFilter(e.target.value)}>
          <option value="all">Todos los estados</option>
          {STATUS_ORDER.map(s=><option key={s} value={s}>{s}</option>)}
        </select>
        <div className="ml-auto flex gap-1 bg-slate-100 rounded-lg p-1">
          {(["list","board"] as const).map(v=>(
            <button key={v} onClick={()=>setView(v)}
              className={`px-3 py-1.5 rounded text-sm font-medium transition-colors ${view===v?"bg-white shadow text-slate-900":"text-slate-500"}`}>
              {v==="list"?"📋 Lista":"🗂️ Tablero"}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-20">
          <div className="w-8 h-8 border-4 border-brand-500 border-t-transparent rounded-full animate-spin"/>
        </div>
      ) : reservations.length===0 ? (
        <div className="card p-12 text-center">
          <p className="text-4xl mb-3">📅</p>
          <p className="text-slate-600 font-medium">No hay reservas para este día</p>
          <button onClick={()=>setShowCreate(true)} className="btn-primary mt-4">Crear la primera</button>
        </div>
      ) : view==="list" ? (
        <div className="space-y-3">
          {reservations.map(r=><ReservationCard key={r.id} reservation={r} onUpdated={handleUpdated}/>)}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(["confirmed","seated","completed"] as ReservationStatus[]).map(status=>(
            <div key={status} className="bg-slate-100/70 rounded-xl p-3">
              <div className="flex items-center gap-2 mb-3 px-1">
                <StatusBadge status={status}/>
                <span className="text-sm text-slate-500">{byStatus[status]?.length??0}</span>
              </div>
              <div className="space-y-2">
                {(byStatus[status]??[]).map(r=>(
                  <ReservationCard key={r.id} reservation={r} onUpdated={handleUpdated}/>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {showCreate && <CreateReservationModal onCreated={handleCreated} onClose={()=>setShowCreate(false)}/>}
    </div>
  );
}
