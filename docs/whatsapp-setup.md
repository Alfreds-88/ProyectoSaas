# Guía de Configuración de WhatsApp Business API
## Para restaurantes — Paso a paso (sin conocimientos técnicos)

---

## ¿Qué necesitas antes de empezar?

- Una cuenta de Facebook/Meta (personal o de empresa)
- Un número de teléfono dedicado para el restaurante **que no esté ya en WhatsApp**
  - Puede ser una línea nueva de prepago (€5–10/mes)
  - O un número fijo VoIP (Twilio, Vonage, etc.)
- 15–30 minutos de tu tiempo

---

## PASO 1 — Crear tu cuenta de Meta for Developers

1. Ve a [developers.facebook.com](https://developers.facebook.com)
2. Haz clic en **"Mis Apps"** → **"Crear App"**
3. Elige el tipo: **"Negocios"**
4. Nombre de la app: `RestaurantOS - [Nombre tu restaurante]`
5. Email de contacto: tu email
6. Haz clic en **"Crear App"**

---

## PASO 2 — Añadir el producto WhatsApp

1. En el panel de tu app, busca **"Añadir productos a tu app"**
2. Encuentra **"WhatsApp"** y haz clic en **"Configurar"**
3. Acepta las condiciones del servicio de WhatsApp Business

---

## PASO 3 — Configurar tu número de teléfono

1. En el menú izquierdo: **WhatsApp → Configuración de la API**
2. Haz clic en **"Añadir número de teléfono"**
3. Introduce tu número (el que no está en WhatsApp)
4. Verifica con SMS o llamada
5. Espera la aprobación (**puede tardar 1–3 días hábiles**)

> ⚠️ **Importante:** Mientras esperas la aprobación, Meta te da un número de prueba gratuito para testear. Úsalo para configurar RestaurantOS.

---

## PASO 4 — Obtener tus credenciales

Una vez aprobado:

1. Ve a **WhatsApp → Configuración de la API**
2. Anota estos dos valores:

**Phone Number ID** (ejemplo: `123456789012345`)
```
Lo encuentras en: "De" → Panel de prueba de API
```

**Access Token permanente** (empieza por `EAAG...`)
```
Ve a: Configuración → Avanzada → Tokens de acceso del sistema
Crea un token permanente con permisos: whatsapp_business_messaging
```

---

## PASO 5 — Configurar el webhook en Meta

El webhook es la URL donde Meta enviará los mensajes de tus clientes.

1. En **WhatsApp → Configuración**, busca **"Webhooks"**
2. Haz clic en **"Editar"**
3. Introduce:
   - **URL de devolución de llamada:** `https://tudominio.com/api/v1/whatsapp/webhook`
   - **Token de verificación:** El que pusiste en `.env` como `WHATSAPP_VERIFY_TOKEN`
4. Haz clic en **"Verificar y guardar"**
5. Suscríbete al campo: **`messages`**

---

## PASO 6 — Configurarlo en RestaurantOS

1. Abre el dashboard: `http://localhost:3000`
2. Ve a **Configuración → WhatsApp**
3. Introduce:
   - **Phone Number ID** (del paso 4)
   - **Access Token** (del paso 4)
4. Haz clic en **"Guardar configuración"**
5. Introduce tu teléfono personal y haz clic en **"Probar"**
6. Deberías recibir: `✅ RestaurantOS: Tu configuración de WhatsApp funciona correctamente!`

---

## PASO 7 — Configurar palabras clave automáticas

Ve a **Configuración → Mensajes** y personaliza las respuestas:

| Cuando el cliente escriba... | Responde automáticamente con... |
|------------------------------|----------------------------------|
| `reserva` | `¡Hola! Puedes hacer tu reserva aquí: [tu link de TheFork]` |
| `menu` | `Consulta nuestro menú en: [tu web]` |
| `horario` | `Nuestro horario es de lunes a domingo de 13:00 a 23:00.` |

---

## PASO 8 — Configurar el link de reseñas de Google

Este es el paso **más importante** para el retorno de inversión.

1. Ve a [Google Maps](https://maps.google.com)
2. Busca tu restaurante
3. Haz clic en **"Más opciones"** → **"Compartir"** → **"Copiar enlace"**

   O más directo:
4. En Google My Business → **"Obtener más reseñas"** → Copia el enlace directo
5. Pégalo en **Configuración → Mensajes → URL de Google Maps**

---

## Tier gratuito de WhatsApp Business API

Meta ofrece un tier gratuito muy generoso para empezar:
- **1.000 conversaciones gratuitas al mes** por número
- Una "conversación" = todos los mensajes en una ventana de 24 horas con un cliente
- Precio después del tier gratuito: ~0.05€–0.08€ por conversación

Un restaurante con 30 reservas diarias raramente supera las 1.000 conversaciones/mes.

---

## Solución de problemas frecuentes

**"El webhook no se verifica"**
- Confirma que tu servidor está accesible desde internet (no localhost)
- En desarrollo, usa [ngrok](https://ngrok.com): `ngrok http 8000` → usa la URL de ngrok

**"Los mensajes no llegan"**
- Verifica que el webhook está suscrito al campo `messages`
- Comprueba que el `WHATSAPP_VERIFY_TOKEN` en `.env` coincide con el de Meta

**"El número tarda en aprobarse"**
- Normal, puede ser 1–5 días hábiles
- Meta puede pedir información adicional sobre tu negocio
- Usa el número de prueba de sandbox mientras tanto

**"Error 190 - Token expired"**
- El access token expiró. Genera uno nuevo (permanente) desde Meta → Configuración avanzada

---

## Soporte

Si necesitas ayuda configurando WhatsApp, contacta a tu partner RestaurantOS o
consulta la [documentación oficial de Meta](https://developers.facebook.com/docs/whatsapp/cloud-api).
