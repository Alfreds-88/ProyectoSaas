# 🍽️ RestaurantOS MVP

SaaS multi-tenant para automatización de restaurantes:
reservas · WhatsApp · reseñas Google.

## Stack

| Capa | Tecnología |
|------|-----------|
| Backend API | Python 3.11 · FastAPI · SQLAlchemy 2 (async) |
| Base de datos | PostgreSQL 16 con Row-Level Security |
| Cola de tareas | Redis 7 · Celery 5 · Celery Beat |
| Frontend | Next.js 14 · React 18 · TypeScript · Tailwind |
| Mensajería | WhatsApp Cloud API (Meta) |
| Infraestructura | Docker Compose · DigitalOcean App Platform |

---

## Inicio rápido

### 1. Clonar y configurar variables de entorno

```bash
git clone https://github.com/tu-org/restaurantos.git
cd restaurantos

cp .env.example .env
# Editar .env — obligatorio: DATABASE_URL, SECRET_KEY, ENCRYPTION_KEY
```

Generar claves seguras:
```bash
# SECRET_KEY
openssl rand -hex 32

# ENCRYPTION_KEY (Fernet — debe ser base64 de 32 bytes)
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 2. Levantar servicios de infraestructura

```bash
docker-compose up -d db redis
# Esperar a que PostgreSQL esté listo (~5s)
```

### 3. Ejecutar migraciones

```bash
cd backend
export DATABASE_URL_SYNC=postgresql://restaurantos:restaurantos_dev@localhost:5432/restaurantos
alembic upgrade head
```

### 4. Levantar toda la aplicación

```bash
# Desde la raíz del proyecto
docker-compose up

# Servicios disponibles:
#   Backend API:    http://localhost:8000
#   API Docs:       http://localhost:8000/docs
#   Frontend:       http://localhost:3000
```

### 5. Crear primer restaurante

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "owner@mirestaurante.com",
    "password": "mipassword123",
    "name": "Carlos García",
    "restaurant_name": "Restaurante El Olivo"
  }'
```

---

## Arquitectura de los 3 flujos principales

### Flujo A: WhatsApp → Auto-respuesta

```
Cliente envía WhatsApp
  → POST /api/v1/whatsapp/webhook  [HMAC-SHA256 verificado]
  → Responde 200 OK inmediatamente  (Meta exige < 5s)
  → process_inbound_message.delay() [Celery worker]
      → Busca/crea Customer por phone
      → Guarda mensaje en DB (direction: inbound)
      → Carga keywords del tenant
      → Si match → send_whatsapp_message.delay()
          → Llama Graph API v18.0
          → Guarda respuesta en DB (direction: outbound)
```

### Flujo B: Email → Reserva

```
Celery Beat (cada 5 min)
  → poll_reservation_emails
  → Por cada tenant con IMAP configurado:
      → Conecta IMAP (credenciales AES-256 desencriptadas)
      → Busca emails UNSEEN
      → Para cada email:
          → parse_email(subject, body, message_id)
              → Estrategia 1: regex TheFork
              → Estrategia 2: regex genérico
              → Estrategia 3: spaCy NLP
          → create_from_email() [idempotente por raw_email_id]
          → schedule_reminder.apply_async(eta=reserved_at - 48h)
          → Marca email como leído
```

### Flujo C: Reserva completada → Reseña

```
Staff marca PATCH /reservations/{id}/status {status: "completed"}
  → complete_reservation()
      → Actualiza status en DB
      → Verifica: review_sent=false AND NOT opt_out
      → send_review_request.delay(reservation_id)
          → Carga review_message_template del tenant
          → Renderiza: {customer_name}, {review_link}
          → Llama Graph API → envía WhatsApp
          → Crea ReviewRequest en DB
          → Marca reservation.review_sent = true
```

---

## Seguridad

- **JWT** RS256: access token (30min) + refresh token (30 días, almacenado en Redis)
- **AES-256** (Fernet): tokens WhatsApp y contraseñas IMAP encriptadas en `tenant_settings`
- **RLS** PostgreSQL: `SET LOCAL app.current_tenant_id` en cada transacción + políticas en 5 tablas
- **HMAC-SHA256**: verificación de firma en webhook de WhatsApp
- **Rate limiting**: slowapi, 60 req/min por IP
- Los tokens encriptados **nunca** aparecen en respuestas de API

---

## Tests

```bash
cd backend
pip install -r requirements.txt
pytest tests/ -v

# Test específico
pytest tests/test_main.py::test_webhook_inbound_message_enqueues_task -v
```

Tests incluidos:
- Auth: register, login, token inválido, me con token
- Reservas: create, list, status flow (confirmed→seated→completed)
- Flujo A: webhook GET (verificación), POST (encola tarea), token incorrecto
- Flujo B: parser TheFork, idempotencia, campos faltantes
- Seguridad: AES-256 round-trip, tokens en respuesta

---

## Comandos útiles

```bash
# Ver logs de todos los servicios
docker-compose logs -f

# Ver solo workers de Celery
docker-compose logs -f celery_worker celery_beat

# Ejecutar tarea manualmente
docker-compose exec celery_worker celery -A app.workers.celery_app call \
  app.workers.reminder_tasks.poll_reservation_emails

# Conectar a la base de datos
docker-compose exec db psql -U restaurantos

# Crear migración nueva
cd backend && alembic revision --autogenerate -m "descripcion_cambio"

# Revertir última migración
cd backend && alembic downgrade -1
```

---

## Estructura del proyecto

```
restaurantos/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app + CORS + rate limiting
│   │   ├── config.py            # Pydantic Settings
│   │   ├── database.py          # SQLAlchemy async + RLS
│   │   ├── security.py          # JWT + AES-256 + HMAC
│   │   ├── dependencies.py      # get_current_user, tenant context
│   │   ├── models/              # 6 tablas SQLAlchemy
│   │   ├── schemas/             # Pydantic schemas
│   │   ├── routers/             # 6 módulos API (30+ endpoints)
│   │   ├── services/            # Lógica de negocio
│   │   └── workers/             # Celery tasks (3 flujos)
│   ├── migrations/              # Alembic
│   └── tests/
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── (auth)/login/    # Login + registro
│       │   └── (dashboard)/     # 5 páginas protegidas
│       ├── components/          # UI reutilizable
│       ├── lib/api.ts           # Cliente axios + auto-refresh
│       ├── store/auth.ts        # Zustand + localStorage
│       └── types/               # TypeScript types
├── docker-compose.yml
└── .env.example
```

---

## Roadmap de monetización

| Plan | Precio | Reservas/mes |
|------|--------|-------------|
| Básico | €49/mes | 300 |
| Profesional | €99/mes | 1.000 |
| Empresarial | €199/mes | Ilimitadas |

Break-even operativo: ~25 clientes en plan Básico.
