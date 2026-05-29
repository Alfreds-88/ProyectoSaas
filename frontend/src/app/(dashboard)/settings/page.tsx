"use client";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { settingsApi } from "@/lib/api";
import type { TenantSettings } from "@/types";
import { useToast } from "@/components/shared/Toaster";

export default function SettingsPage() {
  const qc = useQueryClient();
  const toast = useToast((s) => s.add);
  const [activeTab, setActiveTab] = useState<"whatsapp"|"email"|"templates">("whatsapp");
  const [saving, setSaving] = useState(false);

  const { data: settings, isLoading } = useQuery({
    queryKey: ["settings"],
    queryFn: async () => { const { data } = await settingsApi.get(); return data; },
  });

  // WhatsApp form
  const [waPhoneId, setWaPhoneId] = useState("");
  const [waToken, setWaToken] = useState("");
  const [testPhone, setTestPhone] = useState("");

  // Email form
  const [emailAddr, setEmailAddr] = useState("");
  const [emailPass, setEmailPass] = useState("");
  const [imapServer, setImapServer] = useState("imap.gmail.com");

  // Templates form
  const [reviewMsg, setReviewMsg] = useState("");
  const [reminderMsg, setReminderMsg] = useState("");
  const [bookingLink, setBookingLink] = useState("");
  const [googleMapsUrl, setGoogleMapsUrl] = useState("");
  const [keywords, setKeywords] = useState("{}");

  // Populate form when settings load
  if (settings && reviewMsg === "") {
    setReviewMsg(settings.review_message_template || "");
    setReminderMsg(settings.reminder_message_template || "");
    setBookingLink(settings.booking_link || "");
    setGoogleMapsUrl(settings.google_maps_url || "");
    setKeywords(JSON.stringify(settings.keywords, null, 2));
    setEmailAddr(settings.email_address || "");
    setImapServer(settings.imap_server || "imap.gmail.com");
    setWaPhoneId(settings.whatsapp_phone_id || "");
  }

  async function saveWhatsApp(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await settingsApi.updateWhatsApp({ phone_number_id: waPhoneId, access_token: waToken });
      toast("Configuración de WhatsApp guardada", "success");
      qc.invalidateQueries({ queryKey: ["settings"] });
    } catch { toast("Error al guardar", "error"); }
    finally { setSaving(false); }
  }

  async function testWhatsApp() {
    if (!testPhone) return;
    setSaving(true);
    try {
      await settingsApi.testWhatsApp(testPhone);
      toast(`Mensaje de prueba enviado a ${testPhone}`, "success");
    } catch { toast("Error al enviar el mensaje de prueba", "error"); }
    finally { setSaving(false); }
  }

  async function saveEmail(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await settingsApi.updateEmail({ email: emailAddr, password: emailPass, imap_server: imapServer });
      toast("Configuración de email guardada", "success");
      qc.invalidateQueries({ queryKey: ["settings"] });
    } catch { toast("Error al guardar", "error"); }
    finally { setSaving(false); }
  }

  async function saveTemplates(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      let parsedKeywords = {};
      try { parsedKeywords = JSON.parse(keywords); } catch { toast("El JSON de palabras clave no es válido", "error"); setSaving(false); return; }
      await settingsApi.updateTemplates({
        review_message: reviewMsg, reminder_message: reminderMsg,
        keywords: parsedKeywords, booking_link: bookingLink, google_maps_url: googleMapsUrl,
      });
      toast("Plantillas guardadas correctamente", "success");
      qc.invalidateQueries({ queryKey: ["settings"] });
    } catch { toast("Error al guardar", "error"); }
    finally { setSaving(false); }
  }

  const TABS = [
    { id: "whatsapp", label: "💬 WhatsApp" },
    { id: "email",    label: "📧 Email" },
    { id: "templates",label: "✉️ Mensajes" },
  ] as const;

  if (isLoading) return (
    <div className="flex items-center justify-center py-20">
      <div className="w-8 h-8 border-4 border-brand-500 border-t-transparent rounded-full animate-spin"/>
    </div>
  );

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Configuración</h1>
        <p className="text-slate-500 text-sm mt-0.5">Configura tu integración de WhatsApp, email y mensajes automáticos</p>
      </div>

      {/* Status bar */}
      <div className="card p-4 mb-6">
        <div className="flex flex-wrap gap-4">
          <div className="flex items-center gap-2">
            <div className={`w-2.5 h-2.5 rounded-full ${settings?.whatsapp_phone_id ? "bg-green-500" : "bg-red-400"}`}/>
            <span className="text-sm text-slate-600">
              WhatsApp {settings?.whatsapp_phone_id ? `configurado (${settings.whatsapp_phone_id})` : "no configurado"}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <div className={`w-2.5 h-2.5 rounded-full ${settings?.email_address ? "bg-green-500" : "bg-red-400"}`}/>
            <span className="text-sm text-slate-600">
              Email {settings?.email_address || "no configurado"}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <div className={`w-2.5 h-2.5 rounded-full ${settings?.google_maps_url ? "bg-green-500" : "bg-yellow-400"}`}/>
            <span className="text-sm text-slate-600">
              Google Maps {settings?.google_maps_url ? "configurado" : "no configurado"}
            </span>
          </div>
        </div>
      </div>

      {/* Tab bar */}
      <div className="flex gap-1 bg-slate-100 rounded-xl p-1 mb-6">
        {TABS.map(t=>(
          <button key={t.id} onClick={()=>setActiveTab(t.id)}
            className={`flex-1 py-2 text-sm font-medium rounded-lg transition-all ${activeTab===t.id?"bg-white shadow text-slate-900":"text-slate-500 hover:text-slate-700"}`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* WhatsApp tab */}
      {activeTab==="whatsapp" && (
        <form onSubmit={saveWhatsApp} className="card p-6 space-y-5">
          <div>
            <h2 className="font-semibold text-slate-900 mb-1">WhatsApp Cloud API</h2>
            <p className="text-sm text-slate-500">Obtén estos datos desde <a href="https://developers.facebook.com" target="_blank" className="text-brand-500 underline">Meta for Developers</a> → Tu app → WhatsApp → API Setup</p>
          </div>
          <div>
            <label className="label">Phone Number ID</label>
            <input className="input font-mono" value={waPhoneId} onChange={e=>setWaPhoneId(e.target.value)}
              placeholder="123456789012345" required/>
            <p className="text-xs text-slate-400 mt-1">El ID numérico de tu número de WhatsApp Business</p>
          </div>
          <div>
            <label className="label">Access Token (permanente)</label>
            <input className="input font-mono" type="password" value={waToken} onChange={e=>setWaToken(e.target.value)}
              placeholder="EAAxxxxx... (se encripta con AES-256)"/>
            <p className="text-xs text-slate-400 mt-1">El token se almacena encriptado. Deja vacío para mantener el actual.</p>
          </div>
          <div className="flex gap-3">
            <button type="submit" disabled={saving} className="btn-primary">
              {saving?"Guardando...":"Guardar configuración"}
            </button>
          </div>

          {settings?.whatsapp_phone_id && (
            <div className="pt-4 border-t border-slate-100">
              <h3 className="text-sm font-medium text-slate-700 mb-3">Enviar mensaje de prueba</h3>
              <div className="flex gap-2">
                <input className="input flex-1" placeholder="+34 612 345 678" value={testPhone}
                  onChange={e=>setTestPhone(e.target.value)}/>
                <button type="button" onClick={testWhatsApp} disabled={saving||!testPhone} className="btn-secondary">
                  Probar →
                </button>
              </div>
            </div>
          )}
        </form>
      )}

      {/* Email tab */}
      {activeTab==="email" && (
        <form onSubmit={saveEmail} className="card p-6 space-y-5">
          <div>
            <h2 className="font-semibold text-slate-900 mb-1">Cuenta de email para reservas</h2>
            <p className="text-sm text-slate-500">Configura el email donde llegan las confirmaciones de TheFork y otras plataformas. Se revisa cada 5 minutos.</p>
          </div>
          <div>
            <label className="label">Email</label>
            <input type="email" className="input" value={emailAddr} onChange={e=>setEmailAddr(e.target.value)}
              placeholder="reservas@mirestaurante.com" required/>
          </div>
          <div>
            <label className="label">Contraseña de aplicación</label>
            <input type="password" className="input" value={emailPass} onChange={e=>setEmailPass(e.target.value)}
              placeholder="Se almacena encriptada con AES-256"/>
            <p className="text-xs text-slate-400 mt-1">Para Gmail: usa una <a href="https://myaccount.google.com/apppasswords" target="_blank" className="text-brand-500 underline">contraseña de aplicación</a>, no la contraseña normal</p>
          </div>
          <div>
            <label className="label">Servidor IMAP</label>
            <input className="input font-mono" value={imapServer} onChange={e=>setImapServer(e.target.value)}
              placeholder="imap.gmail.com"/>
          </div>
          <button type="submit" disabled={saving} className="btn-primary">
            {saving?"Guardando...":"Guardar configuración"}
          </button>
        </form>
      )}

      {/* Templates tab */}
      {activeTab==="templates" && (
        <form onSubmit={saveTemplates} className="card p-6 space-y-5">
          <div>
            <h2 className="font-semibold text-slate-900 mb-1">Mensajes automáticos</h2>
            <p className="text-sm text-slate-500">Variables disponibles: {"{customer_name}"}, {"{review_link}"}, {"{booking_link}"}, {"{party_size}"}, {"{date}"}, {"{time}"}</p>
          </div>
          <div>
            <label className="label">URL de Google Maps (para reseñas)</label>
            <input className="input" value={googleMapsUrl} onChange={e=>setGoogleMapsUrl(e.target.value)}
              placeholder="https://g.page/r/TU_PLACE_ID/review"/>
            <p className="text-xs text-slate-400 mt-1">En Google Maps → Tu ficha → Obtener más reseñas → Copiar enlace</p>
          </div>
          <div>
            <label className="label">Mensaje de solicitud de reseña</label>
            <textarea className="input resize-none" rows={3} value={reviewMsg} onChange={e=>setReviewMsg(e.target.value)}
              placeholder="¡Gracias por visitarnos, {customer_name}! 🍽️ Tu opinión nos ayuda. Déjanos tu reseña: {review_link}"/>
          </div>
          <div>
            <label className="label">Mensaje de recordatorio (48h antes)</label>
            <textarea className="input resize-none" rows={3} value={reminderMsg} onChange={e=>setReminderMsg(e.target.value)}
              placeholder="¡Hola {customer_name}! Te recordamos tu reserva para {party_size} personas el {date} a las {time}. ¡Te esperamos!"/>
          </div>
          <div>
            <label className="label">Link de reservas (TheFork u otro)</label>
            <input className="input" value={bookingLink} onChange={e=>setBookingLink(e.target.value)}
              placeholder="https://www.thefork.es/restaurante/mi-restaurante"/>
          </div>
          <div>
            <label className="label">Palabras clave → respuestas automáticas (JSON)</label>
            <textarea className="input font-mono text-xs resize-none" rows={6} value={keywords} onChange={e=>setKeywords(e.target.value)}
              placeholder='{"reserva": "¡Hola! Puedes reservar aquí: {booking_link}", "menu": "Consulta nuestro menú en: {menu_link}"}'/>
            <p className="text-xs text-slate-400 mt-1">Formato: clave (texto que detecta) → valor (respuesta automática)</p>
          </div>
          <button type="submit" disabled={saving} className="btn-primary">
            {saving?"Guardando...":"Guardar plantillas"}
          </button>
        </form>
      )}
    </div>
  );
}
