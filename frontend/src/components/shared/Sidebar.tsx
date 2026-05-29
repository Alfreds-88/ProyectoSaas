"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuthStore } from "@/store/auth";
import { authApi } from "@/lib/api";

const NAV = [
  { href: "/reservations", icon: "📅", label: "Reservas" },
  { href: "/messages",     icon: "💬", label: "WhatsApp" },
  { href: "/customers",    icon: "👥", label: "Clientes" },
  { href: "/analytics",    icon: "📊", label: "Analytics" },
  { href: "/settings",     icon: "⚙️",  label: "Configuración" },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { tenant, user, logout } = useAuthStore();

  async function handleLogout() {
    try { await authApi.logout(); } catch {}
    logout();
    router.push("/login");
  }

  return (
    <aside className="w-60 min-h-screen bg-white border-r border-slate-200 flex flex-col">
      {/* Logo */}
      <div className="px-5 py-5 border-b border-slate-100">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-brand-500 rounded-lg flex items-center justify-center text-white text-lg font-bold">
            🍽️
          </div>
          <div className="min-w-0">
            <p className="font-semibold text-slate-900 text-sm truncate">
              {tenant?.name ?? "RestaurantOS"}
            </p>
            <span className="text-xs font-medium px-1.5 py-0.5 rounded bg-brand-50 text-brand-600 capitalize">
              {tenant?.plan ?? "trial"}
            </span>
          </div>
        </div>
      </div>

      {/* Nav links */}
      <nav className="flex-1 px-3 py-4 space-y-0.5">
        {NAV.map(({ href, icon, label }) => {
          const active = pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? "bg-brand-50 text-brand-600"
                  : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
              }`}
            >
              <span className="text-base">{icon}</span>
              {label}
            </Link>
          );
        })}
      </nav>

      {/* User footer */}
      <div className="px-3 py-4 border-t border-slate-100">
        <div className="flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-slate-50 cursor-pointer group">
          <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center text-brand-600 font-semibold text-sm">
            {user?.name?.[0]?.toUpperCase() ?? user?.email?.[0]?.toUpperCase() ?? "?"}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-slate-900 truncate">
              {user?.name ?? user?.email}
            </p>
            <p className="text-xs text-slate-500 capitalize">{user?.role}</p>
          </div>
          <button
            onClick={handleLogout}
            title="Cerrar sesión"
            className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-red-500 transition-all text-sm"
          >
            ↩
          </button>
        </div>
      </div>
    </aside>
  );
}
