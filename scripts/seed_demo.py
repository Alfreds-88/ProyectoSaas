#!/usr/bin/env python3
"""
scripts/seed_demo.py

Populates a fresh RestaurantOS database with realistic demo data:
  - 1 demo tenant: "Restaurante El Olivo"
  - 1 owner user
  - 12 sample customers
  - 30 reservations across the past 2 weeks + today
  - WhatsApp message history
  - Review requests

Usage:
    cd backend
    python ../scripts/seed_demo.py

    # Or with custom DB URL:
    DATABASE_URL_SYNC=postgresql://... python ../scripts/seed_demo.py
"""
import os
import sys
import random
from datetime import datetime, timedelta
from uuid import uuid4

# Allow running from /scripts or /backend
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://restaurantos:restaurantos_dev@localhost:5432/restaurantos")
os.environ.setdefault("DATABASE_URL_SYNC", "postgresql://restaurantos:restaurantos_dev@localhost:5432/restaurantos")
os.environ.setdefault("SECRET_KEY", "demo-secret-key-not-for-production-use-ok")
os.environ.setdefault("ENCRYPTION_KEY", "dGVzdC1lbmNyeXB0aW9uLWtleS0zMmJ5dGVzISE=")
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("ALLOWED_ORIGINS", "http://localhost:3000")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.models.tenant import Tenant, TenantSettings
from app.models.user import User
from app.models.customer import Customer
from app.models.reservation import Reservation
from app.models.message import WhatsAppMessage
from app.models.analytics import ReviewRequest
from app.security import hash_password

settings = get_settings()
engine = create_engine(settings.database_url_sync)
Session = sessionmaker(bind=engine)

# ─── Sample data ──────────────────────────────────────────────────────────────

CUSTOMER_NAMES = [
    ("María García", "+34612111001"),
    ("Carlos López", "+34612111002"),
    ("Ana Martínez", "+34612111003"),
    ("José Rodríguez", "+34612111004"),
    ("Laura Sánchez", "+34612111005"),
    ("Miguel Fernández", "+34612111006"),
    ("Isabel Gómez", "+34612111007"),
    ("David Díaz", "+34612111008"),
    ("Carmen Torres", "+34612111009"),
    ("Pablo Ruiz", "+34612111010"),
    ("Sofía Moreno", "+34612111011"),
    ("Antonio Jiménez", "+34612111012"),
]

SOURCES = ["thefork", "direct", "phone", "whatsapp", "email"]
NOTES = [
    "Alergia a los mariscos",
    "Celebración de cumpleaños",
    "Mesa junto a la ventana",
    "Aniversario de bodas",
    None, None, None, None,  # Most have no notes
]

INBOUND_MESSAGES = [
    "Hola, ¿tenéis mesa para esta noche?",
    "Reserva para mañana por favor",
    "¿Cuál es el horario?",
    "Queremos hacer una reserva para 4 personas el sábado",
    "¿Están abiertos el domingo?",
    "Menu del día?",
    "Tengo una reserva a las 20:30, ¿podéis confirmar?",
]

AUTO_REPLIES = [
    "¡Hola! Puedes hacer tu reserva aquí: https://thefork.es/restaurante/el-olivo",
    "¡Buenas! Nuestro horario es de lunes a domingo de 13:00 a 23:00. ¿Te podemos ayudar con algo más?",
]

REVIEW_MESSAGE = "¡Gracias por visitarnos, {name}! 🍽️ Tu opinión nos ayuda a mejorar. Déjanos tu reseña en Google: https://g.page/r/demo/review"


def seed():
    db = Session()
    try:
        # ── Check if already seeded ───────────────────────────────────────────
        existing = db.query(Tenant).filter(Tenant.slug == "el-olivo-demo").first()
        if existing:
            print("⚠️  Demo data already exists (tenant slug: el-olivo-demo)")
            print("   Delete it first: DELETE FROM tenants WHERE slug = 'el-olivo-demo';")
            return

        print("🌱 Seeding demo data...")

        # ── Tenant ────────────────────────────────────────────────────────────
        tenant = Tenant(
            id=uuid4(),
            name="Restaurante El Olivo",
            slug="el-olivo-demo",
            plan="pro",
            status="active",
        )
        db.add(tenant)
        db.flush()
        print(f"   ✅ Tenant: {tenant.name} (id: {tenant.id})")

        # ── Owner user ────────────────────────────────────────────────────────
        owner = User(
            id=uuid4(),
            tenant_id=tenant.id,
            email="demo@restauranteos.com",
            password_hash=hash_password("demo1234"),
            role="owner",
            name="Carlos Propietario",
            is_active=True,
        )
        db.add(owner)
        print(f"   ✅ User: {owner.email} / password: demo1234")

        # ── Tenant settings ───────────────────────────────────────────────────
        t_settings = TenantSettings(
            tenant_id=tenant.id,
            google_maps_url="https://g.page/r/demo/review",
            booking_link="https://thefork.es/restaurante/el-olivo",
            review_message_template=REVIEW_MESSAGE.replace("{name}", "{customer_name}"),
            reminder_message_template="¡Hola {customer_name}! Te recordamos tu reserva para {party_size} personas el {date} a las {time}. ¡Te esperamos! 🍽️",
            auto_reply_enabled=True,
            keywords={
                "reserva": "¡Hola! Puedes hacer tu reserva aquí: {booking_link}",
                "menu": "Consulta nuestro menú en nuestra web: https://restauranteelolivo.es/menu",
                "horario": "Nuestro horario es de lunes a domingo de 13:00 a 23:00.",
            },
            timezone="Europe/Madrid",
        )
        db.add(t_settings)

        # ── Customers ─────────────────────────────────────────────────────────
        customers = []
        for name, phone in CUSTOMER_NAMES:
            visit_count = random.randint(1, 8)
            c = Customer(
                id=uuid4(),
                tenant_id=tenant.id,
                name=name,
                phone=phone,
                visit_count=visit_count,
                last_visit=datetime.utcnow() - timedelta(days=random.randint(0, 60)),
            )
            db.add(c)
            customers.append(c)
        db.flush()
        print(f"   ✅ {len(customers)} customers created")

        # ── Reservations ──────────────────────────────────────────────────────
        reservations = []
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

        # Past reservations (last 14 days) — mix of completed and cancelled
        for i in range(22):
            customer = random.choice(customers)
            days_ago = random.randint(1, 14)
            hour = random.choice([13, 14, 20, 21, 22])
            status = random.choices(
                ["completed", "completed", "completed", "cancelled"],
                weights=[7, 7, 7, 3],
            )[0]
            r = Reservation(
                id=uuid4(),
                tenant_id=tenant.id,
                customer_id=customer.id,
                customer_name=customer.name,
                customer_phone=customer.phone,
                party_size=random.randint(2, 6),
                reserved_at=today - timedelta(days=days_ago, hours=-hour),
                status=status,
                source=random.choice(SOURCES),
                notes=random.choice(NOTES),
                reminder_sent=True,
                review_sent=(status == "completed" and random.random() > 0.2),
            )
            db.add(r)
            reservations.append(r)

        # Today's reservations — mix of confirmed, seated, pending
        today_slots = [
            (13, 30), (14, 0), (14, 30), (20, 0), (20, 30), (21, 0), (21, 30), (22, 0),
        ]
        for hour, minute in today_slots:
            customer = random.choice(customers)
            status_choices = ["confirmed", "confirmed", "seated", "pending"]
            r = Reservation(
                id=uuid4(),
                tenant_id=tenant.id,
                customer_id=customer.id,
                customer_name=customer.name,
                customer_phone=customer.phone,
                party_size=random.randint(2, 8),
                reserved_at=today.replace(hour=hour, minute=minute),
                status=random.choice(status_choices),
                source=random.choice(SOURCES),
                notes=random.choice(NOTES),
                reminder_sent=hour < 14,
                review_sent=False,
            )
            db.add(r)
            reservations.append(r)

        db.flush()
        print(f"   ✅ {len(reservations)} reservations created")

        # ── WhatsApp messages ─────────────────────────────────────────────────
        msg_count = 0
        for customer in customers[:6]:  # 6 customers with chat history
            num_exchanges = random.randint(1, 4)
            for _ in range(num_exchanges):
                inbound_body = random.choice(INBOUND_MESSAGES)
                inbound = WhatsAppMessage(
                    id=uuid4(),
                    tenant_id=tenant.id,
                    customer_id=customer.id,
                    wamid=f"wamid.demo_{uuid4().hex[:12]}",
                    direction="inbound",
                    from_phone=customer.phone,
                    to_phone="15550001234",
                    body=inbound_body,
                    status="received",
                    sent_at=datetime.utcnow() - timedelta(hours=random.randint(1, 168)),
                )
                db.add(inbound)
                msg_count += 1

                # Auto-reply
                if "reserva" in inbound_body.lower() or "mesa" in inbound_body.lower():
                    reply = WhatsAppMessage(
                        id=uuid4(),
                        tenant_id=tenant.id,
                        customer_id=customer.id,
                        wamid=f"wamid.demo_{uuid4().hex[:12]}",
                        direction="outbound",
                        from_phone="15550001234",
                        to_phone=customer.phone,
                        body=AUTO_REPLIES[0],
                        status="delivered",
                        sent_at=inbound.sent_at + timedelta(seconds=2),
                    )
                    db.add(reply)
                    msg_count += 1

        print(f"   ✅ {msg_count} WhatsApp messages created")

        # ── Review requests ───────────────────────────────────────────────────
        review_count = 0
        for r in reservations:
            if r.review_sent:
                rr = ReviewRequest(
                    id=uuid4(),
                    tenant_id=tenant.id,
                    reservation_id=r.id,
                    customer_id=r.customer_id,
                    sent_at=r.reserved_at + timedelta(hours=1),
                    status=random.choice(["sent", "sent", "sent", "clicked"]),
                )
                db.add(rr)
                review_count += 1

        db.commit()
        print(f"   ✅ {review_count} review requests created")

        print("\n" + "="*50)
        print("🎉 Demo seeded successfully!")
        print(f"   Dashboard: http://localhost:3000")
        print(f"   Login:     demo@restauranteos.com")
        print(f"   Password:  demo1234")
        print("="*50)

    except Exception as e:
        db.rollback()
        print(f"❌ Seed failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
