# Lista de Onboarding — Primer Restaurante
## Guía para el equipo de RestaurantOS

Tiempo estimado: **45–60 minutos** en local con el cliente.

---

## Antes de la visita

- [ ] Preparar demo con datos reales del restaurante (nombre, logo, fotos)
- [ ] Traer número de teléfono prepago si el cliente no tiene uno disponible
- [ ] Confirmar que tienes acceso al router/wifi del local (para configurar webhook)
- [ ] Llevar laptop con entorno funcionando: `make dev`

---

## Durante la visita — Configuración (30 min)

### 1. Crear la cuenta (5 min)
- [ ] Ir a `http://tu-instancia.com/login`
- [ ] Hacer clic en "Crear cuenta gratis"
- [ ] Nombre del restaurante, email del propietario, contraseña
- [ ] Guardar credenciales en gestor de contraseñas del cliente

### 2. Configurar WhatsApp (15 min)
- [ ] Seguir `docs/whatsapp-setup.md` paso a paso
- [ ] Usar número de prueba sandbox de Meta si el número real no está aprobado
- [ ] Enviar mensaje de prueba al móvil del propietario
- [ ] **Verificar que el mensaje llega** antes de continuar

### 3. Configurar email de reservas (5 min)
- [ ] Ir a Configuración → Email
- [ ] Introducir el email donde llegan las reservas de TheFork/Covermanager
- [ ] Para Gmail: crear contraseña de aplicación (guía en pantalla)
- [ ] Guardar y esperar 5 min para verificar que el polling funciona

### 4. Configurar mensajes automáticos (10 min)
- [ ] Ir a Configuración → Mensajes
- [ ] Personalizar mensaje de reseña con el nombre del restaurante
- [ ] Añadir link de Google Maps (pedir al propietario que lo busque)
- [ ] Añadir link de TheFork como booking_link
- [ ] Personalizar keywords según el idioma del restaurante (español/catalán/inglés)
- [ ] Guardar y mostrar preview del mensaje de reseña

---

## Demostración en vivo (15 min)

### Flujo A — WhatsApp automático
- [ ] Enviar "reserva" al número desde el móvil del propietario
- [ ] Mostrar que llega la respuesta automática en segundos
- [ ] Mostrar la conversación en el dashboard (Mensajes)

### Flujo B — Reserva desde email
- [ ] Si hay una reserva reciente de TheFork en el email, mostrarla en Reservas
- [ ] Si no, crear una reserva manual de demo
- [ ] Mostrar la vista del día con la reserva

### Flujo C — Solicitud de reseña
- [ ] En la reserva de demo, hacer clic en "Completar ✓"
- [ ] En segundos, llega WhatsApp con la solicitud de reseña al teléfono del propietario
- [ ] Mostrar el link de Google Maps funcionando
- [ ] **Este es el momento "wow"** — dejar que el propietario lo vea

---

## Tareas post-visita

- [ ] Enviar email de bienvenida con credenciales y guías
- [ ] Añadir en calendario: check-in de 1 semana para resolver dudas
- [ ] Pedir testimonio/reseña a las 2 semanas si todo va bien
- [ ] Enviar factura del plan elegido

---

## Métricas de éxito del onboarding

| Métrica | Objetivo |
|---------|----------|
| Tiempo hasta primer mensaje de prueba | < 30 min |
| Tiempo hasta primera reserva en dashboard | < 45 min |
| Tiempo hasta primera reseña enviada | < 60 min |
| NPS del propietario al final de la visita | ≥ 8/10 |

---

## Preguntas frecuentes de los clientes

**"¿Mis clientes sabrán que es un bot?"**
> Los mensajes son de tu número de WhatsApp, con tu nombre. No hay ninguna marca de "bot". El cliente recibe el mensaje exactamente como si lo escribieras tú.

**"¿Qué pasa si el cliente responde algo que no entiendo?"**
> Las keywords solo responden a palabras específicas. Si el cliente escribe algo diferente, no hay respuesta automática (o puedes añadir una respuesta por defecto). Tú siempre puedes responder manualmente desde el dashboard.

**"¿Puedo cambiar los mensajes yo mismo?"**
> Sí, desde Configuración → Mensajes puedes cambiar cualquier texto en cualquier momento. Los cambios se aplican inmediatamente.

**"¿Se puede usar en varios idiomas?"**
> Sí. Añade keywords en los idiomas que necesites (ej: "reservation" en inglés además de "reserva").
