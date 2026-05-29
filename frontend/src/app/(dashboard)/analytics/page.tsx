"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend
} from "recharts";
import { analyticsApi } from "@/lib/api";
import { StatCard } from "@/components/analytics/StatCard";
import { format, subDays } from "date-fns";

function fmtDate(d: Date) { return d.toISOString().slice(0,10); }

export default function AnalyticsPage() {
  const today = new Date();
  const [range, setRange] = useState<"7"|"30"|"90">("30");

  const fromDate = fmtDate(subDays(today, Number(range)));
  const toDate   = fmtDate(today);

  const { data: overview, isLoading: loadingOv } = useQuery({
    queryKey: ["analytics-overview", fromDate, toDate],
    queryFn: async () => { const { data } = await analyticsApi.overview({ from_date: fromDate, to_date: toDate }); return data; },
  });

  const { data: resSeries = [] } = useQuery({
    queryKey: ["analytics-reservations", fromDate, toDate],
    queryFn: async () => { const { data } = await analyticsApi.reservations({ from_date: fromDate, to_date: toDate, group_by: range==="90"?"week":"day" }); return data; },
  });

  const { data: msgSeries } = useQuery({
    queryKey: ["analytics-messages", fromDate, toDate],
    queryFn: async () => { const { data } = await analyticsApi.messages({ from_date: fromDate, to_date: toDate }); return data; },
  });

  const { data: reviewStats } = useQuery({
    queryKey: ["analytics-reviews", fromDate, toDate],
    queryFn: async () => { const { data } = await analyticsApi.reviews({ from_date: fromDate, to_date: toDate }); return data; },
  });

  const { data: custStats } = useQuery({
    queryKey: ["analytics-customers", fromDate, toDate],
    queryFn: async () => { const { data } = await analyticsApi.customers({ from_date: fromDate, to_date: toDate }); return data; },
  });

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Analytics</h1>
          <p className="text-slate-500 text-sm mt-0.5">Métricas del negocio</p>
        </div>
        <div className="flex gap-1 bg-slate-100 rounded-lg p-1">
          {(["7","30","90"] as const).map(r=>(
            <button key={r} onClick={()=>setRange(r)}
              className={`px-3 py-1.5 rounded text-sm font-medium transition-colors ${range===r?"bg-white shadow text-slate-900":"text-slate-500"}`}>
              {r}d
            </button>
          ))}
        </div>
      </div>

      {/* KPI Row */}
      {loadingOv ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[...Array(4)].map((_,i)=><div key={i} className="card p-5 h-28 animate-pulse bg-slate-100"/>)}
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <StatCard label="Total reservas" value={overview?.total_reservations??0} icon="📅"
            sublabel={`${overview?.completed_reservations??0} completadas`} color="bg-blue-50 text-blue-600"/>
          <StatCard label="Reseñas enviadas" value={overview?.review_requests_sent??0} icon="⭐"
            sublabel={`~${Math.round((overview?.review_requests_sent??0)*0.18)} conseguidas`} color="bg-yellow-50 text-yellow-600"/>
          <StatCard label="Clientes nuevos" value={overview?.new_customers??0} icon="👤"
            sublabel={`${overview?.returning_customers??0} recurrentes`} color="bg-green-50 text-green-600"/>
          <StatCard label="Mensajes enviados" value={overview?.total_messages_sent??0} icon="💬"
            sublabel={`${overview?.total_messages_received??0} recibidos`} color="bg-purple-50 text-purple-600"/>
        </div>
      )}

      {/* Reservations chart */}
      <div className="card p-5">
        <h2 className="font-semibold text-slate-900 mb-4">Reservas por día</h2>
        <ResponsiveContainer width="100%" height={240}>
          <AreaChart data={resSeries}>
            <defs>
              <linearGradient id="grad1" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#1A56DB" stopOpacity={0.15}/>
                <stop offset="95%" stopColor="#1A56DB" stopOpacity={0}/>
              </linearGradient>
              <linearGradient id="grad2" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#059669" stopOpacity={0.15}/>
                <stop offset="95%" stopColor="#059669" stopOpacity={0}/>
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9"/>
            <XAxis dataKey="period" tick={{ fontSize: 11 }} tickFormatter={v=>v?.slice(5)||v}/>
            <YAxis tick={{ fontSize: 11 }}/>
            <Tooltip/>
            <Legend/>
            <Area type="monotone" dataKey="total" stroke="#1A56DB" fill="url(#grad1)" name="Total"/>
            <Area type="monotone" dataKey="completed" stroke="#059669" fill="url(#grad2)" name="Completadas"/>
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* Messages chart */}
        <div className="card p-5">
          <h2 className="font-semibold text-slate-900 mb-4">Mensajes WhatsApp</h2>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={msgSeries?.by_date||[]}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9"/>
              <XAxis dataKey="date" tick={{fontSize:11}} tickFormatter={v=>v?.slice(5)||v}/>
              <YAxis tick={{fontSize:11}}/>
              <Tooltip/>
              <Legend/>
              <Bar dataKey="outbound" fill="#1A56DB" name="Enviados" radius={[3,3,0,0]}/>
              <Bar dataKey="inbound" fill="#7C3AED" name="Recibidos" radius={[3,3,0,0]}/>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Reviews + Top customers */}
        <div className="space-y-4">
          <div className="card p-5">
            <h2 className="font-semibold text-slate-900 mb-3">Reseñas generadas</h2>
            <div className="flex items-center gap-4">
              <div className="text-center">
                <p className="text-3xl font-bold text-yellow-500">{reviewStats?.total_sent??0}</p>
                <p className="text-xs text-slate-500">Solicitudes enviadas</p>
              </div>
              <div className="w-px h-10 bg-slate-200"/>
              <div className="text-center">
                <p className="text-3xl font-bold text-green-600">{reviewStats?.estimated_completed??0}</p>
                <p className="text-xs text-slate-500">Reseñas estimadas</p>
              </div>
              <div className="flex-1 bg-slate-100 rounded-full h-2 ml-2">
                <div className="bg-yellow-400 h-2 rounded-full transition-all"
                  style={{width:`${reviewStats?.total_sent ? Math.min(100,Math.round(((reviewStats?.estimated_completed||0)/reviewStats.total_sent)*100)) : 0}%`}}/>
              </div>
            </div>
          </div>

          <div className="card p-5">
            <h2 className="font-semibold text-slate-900 mb-3">Top clientes</h2>
            <div className="space-y-2">
              {(custStats?.top_customers||[]).slice(0,5).map((c: {id:string;name:string|null;phone:string;visits:number}, i: number)=>(
                <div key={c.id} className="flex items-center gap-3">
                  <span className="text-sm font-bold text-slate-400 w-4">{i+1}</span>
                  <div className="w-7 h-7 rounded-full bg-brand-100 flex items-center justify-center text-brand-600 text-xs font-bold">
                    {(c.name||c.phone)[0]?.toUpperCase()}
                  </div>
                  <p className="flex-1 text-sm truncate">{c.name||c.phone}</p>
                  <span className="text-xs font-semibold text-brand-600 bg-brand-50 px-2 py-0.5 rounded-full">
                    {c.visits}v
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
