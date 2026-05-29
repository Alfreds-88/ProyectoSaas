"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { format } from "date-fns";
import { whatsappApi } from "@/lib/api";
import type { Conversation, WhatsAppMessage } from "@/types";
import { useToast } from "@/components/shared/Toaster";

export default function MessagesPage() {
  const toast = useToast((s) => s.add);
  const [selected, setSelected] = useState<Conversation | null>(null);
  const [sendText, setSendText] = useState("");
  const [sending, setSending] = useState(false);

  const { data: conversations = [], isLoading } = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => { const { data } = await whatsappApi.conversations({ limit: 50 }); return data; },
    refetchInterval: 15000,
  });

  const { data: messages = [], refetch: refetchMessages } = useQuery({
    queryKey: ["messages", selected?.customer_phone],
    queryFn: async () => {
      if (!selected) return [];
      const { data } = await whatsappApi.messages(selected.customer_phone, { limit: 100 });
      return data;
    },
    enabled: !!selected,
    refetchInterval: selected ? 10000 : false,
  });

  async function sendMessage() {
    if (!selected || !sendText.trim()) return;
    setSending(true);
    try {
      await whatsappApi.send({ to_phone: selected.customer_phone, body: sendText.trim() });
      setSendText(""); toast("Mensaje enviado", "success"); refetchMessages();
    } catch { toast("Error al enviar el mensaje", "error"); }
    finally { setSending(false); }
  }

  return (
    <div className="flex h-screen">
      <div className="w-72 border-r border-slate-200 bg-white flex flex-col">
        <div className="px-4 py-4 border-b border-slate-100">
          <h1 className="text-lg font-semibold">WhatsApp</h1>
          <p className="text-xs text-slate-500">{conversations.length} conversaciones</p>
        </div>
        {isLoading ? (
          <div className="flex items-center justify-center py-10">
            <div className="w-6 h-6 border-2 border-brand-500 border-t-transparent rounded-full animate-spin"/>
          </div>
        ) : conversations.length===0 ? (
          <div className="p-6 text-center text-slate-500"><p className="text-3xl mb-2">💬</p><p className="text-sm">Sin conversaciones aún</p></div>
        ) : (
          <div className="flex-1 overflow-y-auto">
            {conversations.map(conv=>(
              <button key={conv.customer_phone} onClick={()=>setSelected(conv)}
                className={`w-full text-left px-4 py-3.5 border-b border-slate-50 hover:bg-slate-50 transition-colors ${selected?.customer_phone===conv.customer_phone?"bg-brand-50 border-l-2 border-l-brand-500":""}`}>
                <div className="flex items-center justify-between mb-0.5">
                  <span className="font-medium text-sm truncate">{conv.customer_name||conv.customer_phone}</span>
                  {conv.last_message_at && <span className="text-xs text-slate-400 shrink-0 ml-2">{format(new Date(conv.last_message_at),"HH:mm")}</span>}
                </div>
                <p className="text-xs text-slate-500 truncate">{conv.last_message||"Sin mensajes"}</p>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="flex-1 flex flex-col bg-slate-50">
        {!selected ? (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <p className="text-5xl mb-3">💬</p>
              <p className="text-slate-600 font-medium">Selecciona una conversación</p>
              <p className="text-slate-400 text-sm mt-1">Los mensajes llegarán automáticamente</p>
            </div>
          </div>
        ) : (
          <>
            <div className="px-5 py-4 bg-white border-b border-slate-200 flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-brand-100 flex items-center justify-center text-brand-600 font-semibold">
                {(selected.customer_name||selected.customer_phone)[0]?.toUpperCase()}
              </div>
              <div>
                <p className="font-semibold">{selected.customer_name||"Cliente"}</p>
                <p className="text-xs text-slate-500 font-mono">{selected.customer_phone}</p>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-2">
              {messages.map((msg: WhatsAppMessage)=>(
                <div key={msg.id} className={`flex ${msg.direction==="outbound"?"justify-end":"justify-start"}`}>
                  <div className={`max-w-xs lg:max-w-md px-4 py-2.5 rounded-2xl text-sm ${msg.direction==="outbound"?"bg-brand-500 text-white rounded-br-sm":"bg-white text-slate-900 border border-slate-200 rounded-bl-sm shadow-sm"}`}>
                    <p className="whitespace-pre-wrap break-words">{msg.body}</p>
                    <p className={`text-xs mt-1 ${msg.direction==="outbound"?"text-blue-200":"text-slate-400"}`}>
                      {format(new Date(msg.sent_at),"HH:mm")}
                      {msg.direction==="outbound" && <span className="ml-1">{msg.status==="read"||msg.status==="delivered"?"✓✓":"✓"}</span>}
                    </p>
                  </div>
                </div>
              ))}
            </div>

            <div className="px-4 py-3 bg-white border-t border-slate-200">
              <div className="flex items-center gap-2">
                <input type="text" className="input flex-1" placeholder="Escribe un mensaje..." value={sendText}
                  onChange={e=>setSendText(e.target.value)} onKeyDown={e=>e.key==="Enter"&&!e.shiftKey&&sendMessage()}/>
                <button onClick={sendMessage} disabled={sending||!sendText.trim()} className="btn-primary px-4 py-2">
                  {sending?"...":"Enviar →"}
                </button>
              </div>
              <p className="text-xs text-slate-400 mt-1.5">Las respuestas automáticas se activan por palabras clave</p>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
