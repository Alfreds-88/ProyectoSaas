"""initial schema - all tables

Revision ID: 001
Revises: 
Create Date: 2024-03-15 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Enable UUID extension ───────────────────────────────────────────────
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')

    # ── tenants ─────────────────────────────────────────────────────────────
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("plan", sa.String(20), nullable=False, server_default="basic"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("trial_ends_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("metadata", postgresql.JSONB, nullable=True,
                  server_default=sa.text("'{}'")),
    )

    # ── users ────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="staff"),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("last_login", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False,
                  server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
    )
    op.create_index("idx_users_tenant", "users", ["tenant_id"])

    # ── customers ────────────────────────────────────────────────────────────
    op.create_table(
        "customers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("visit_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_visit", sa.DateTime, nullable=True),
        sa.Column("last_contact_at", sa.DateTime, nullable=True),
        sa.Column("opt_out_whatsapp", sa.Boolean, nullable=False,
                  server_default="false"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False,
                  server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("tenant_id", "phone", name="uq_customer_tenant_phone"),
    )
    op.create_index("idx_customers_tenant_phone", "customers",
                    ["tenant_id", "phone"])

    # ── reservations ─────────────────────────────────────────────────────────
    op.create_table(
        "reservations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("customer_name", sa.String(255), nullable=False),
        sa.Column("customer_phone", sa.String(20), nullable=True),
        sa.Column("party_size", sa.SmallInteger, nullable=False),
        sa.Column("reserved_at", sa.DateTime, nullable=False),
        sa.Column("status", sa.String(20), nullable=False,
                  server_default="confirmed"),
        sa.Column("source", sa.String(30), nullable=True),
        sa.Column("table_ref", sa.String(50), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("raw_email_id", sa.String(255), nullable=True, unique=True),
        sa.Column("reminder_sent", sa.Boolean, nullable=False,
                  server_default="false"),
        sa.Column("review_sent", sa.Boolean, nullable=False,
                  server_default="false"),
        sa.Column("created_at", sa.DateTime, nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.DateTime, nullable=False,
                  server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
    )
    op.create_index("idx_reservations_tenant_date", "reservations",
                    ["tenant_id", "reserved_at"])
    op.create_index("idx_reservations_status", "reservations",
                    ["tenant_id", "status"])

    # ── whatsapp_messages ────────────────────────────────────────────────────
    op.create_table(
        "whatsapp_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reservation_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("wamid", sa.String(255), nullable=True, unique=True),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("from_phone", sa.String(20), nullable=False),
        sa.Column("to_phone", sa.String(20), nullable=False),
        sa.Column("message_type", sa.String(20), nullable=False,
                  server_default="text"),
        sa.Column("body", sa.Text, nullable=True),
        sa.Column("template_name", sa.String(100), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="sent"),
        sa.Column("sent_at", sa.DateTime, nullable=False,
                  server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["reservation_id"], ["reservations.id"]),
    )
    op.create_index("idx_messages_tenant_customer", "whatsapp_messages",
                    ["tenant_id", "customer_id"])
    op.create_index("idx_messages_sent_at", "whatsapp_messages",
                    ["tenant_id", "sent_at"])

    # ── tenant_settings ──────────────────────────────────────────────────────
    op.create_table(
        "tenant_settings",
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("whatsapp_phone_id", sa.String(100), nullable=True),
        sa.Column("whatsapp_token", sa.Text, nullable=True),
        sa.Column("email_address", sa.String(255), nullable=True),
        sa.Column("email_password_enc", sa.Text, nullable=True),
        sa.Column("imap_server", sa.String(255), nullable=True),
        sa.Column("imap_port", sa.Integer, nullable=False, server_default="993"),
        sa.Column("google_maps_url", sa.Text, nullable=True),
        sa.Column("review_message_template", sa.Text, nullable=True),
        sa.Column("reminder_message_template", sa.Text, nullable=True),
        sa.Column("auto_reply_enabled", sa.Boolean, nullable=False,
                  server_default="true"),
        sa.Column("keywords", postgresql.JSONB, nullable=True,
                  server_default=sa.text(
                      """'{"reserva": "¡Hola! Puedes hacer tu reserva aquí: {booking_link}"}'"""
                  )),
        sa.Column("booking_link", sa.Text, nullable=True),
        sa.Column("menu_link", sa.Text, nullable=True),
        sa.Column("timezone", sa.String(50), nullable=False,
                  server_default="Europe/Madrid"),
        sa.Column("updated_at", sa.DateTime, nullable=False,
                  server_default=sa.text("NOW()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
    )

    # ── review_requests ──────────────────────────────────────────────────────
    op.create_table(
        "review_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reservation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sent_at", sa.DateTime, nullable=False,
                  server_default=sa.text("NOW()")),
        sa.Column("message_wamid", sa.String(255), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="sent"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reservation_id"], ["reservations.id"]),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
    )
    op.create_index("idx_review_requests_tenant", "review_requests",
                    ["tenant_id", "sent_at"])

    # ── updated_at trigger ───────────────────────────────────────────────────
    op.execute("""
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ language 'plpgsql';
    """)
    op.execute("""
        CREATE TRIGGER update_reservations_updated_at
        BEFORE UPDATE ON reservations
        FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    """)

    # ── Row-Level Security policies ──────────────────────────────────────────
    for table in ["customers", "reservations", "whatsapp_messages",
                  "review_requests", "users"]:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (
                tenant_id::text = current_setting('app.current_tenant_id', TRUE)
                OR current_setting('app.current_tenant_id', TRUE) IS NULL
                OR current_setting('app.current_tenant_id', TRUE) = ''
            )
        """)


def downgrade() -> None:
    for table in ["customers", "reservations", "whatsapp_messages",
                  "review_requests", "users"]:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.execute("DROP TRIGGER IF EXISTS update_reservations_updated_at ON reservations")
    op.execute("DROP FUNCTION IF EXISTS update_updated_at_column()")

    op.drop_table("review_requests")
    op.drop_table("tenant_settings")
    op.drop_table("whatsapp_messages")
    op.drop_table("reservations")
    op.drop_table("customers")
    op.drop_table("users")
    op.drop_table("tenants")
