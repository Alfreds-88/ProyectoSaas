import type { ReservationStatus } from "@/types";

const cfg: Record<ReservationStatus, { label: string; className: string }> = {
  pending:   { label: "Pendiente",  className: "bg-yellow-100 text-yellow-800 border-yellow-200" },
  confirmed: { label: "Confirmada", className: "bg-blue-100 text-blue-800 border-blue-200" },
  seated:    { label: "En mesa",    className: "bg-purple-100 text-purple-800 border-purple-200" },
  completed: { label: "Completada", className: "bg-green-100 text-green-800 border-green-200" },
  cancelled: { label: "Cancelada",  className: "bg-red-100 text-red-800 border-red-200" },
};

export function StatusBadge({ status }: { status: ReservationStatus }) {
  const { label, className } = cfg[status] ?? {
    label: status, className: "bg-slate-100 text-slate-700 border-slate-200",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border ${className}`}>
      {label}
    </span>
  );
}
