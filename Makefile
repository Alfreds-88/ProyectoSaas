# RestaurantOS — Developer Makefile
# Usage: make <target>

.PHONY: help dev stop logs test seed migrate shell-db shell-backend clean keys

DOCKER_COMPOSE = docker-compose
BACKEND = $(DOCKER_COMPOSE) exec backend
DB_CONTAINER = $(DOCKER_COMPOSE) exec db

# ─── Default ──────────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  🍽️  RestaurantOS — Available commands"
	@echo ""
	@echo "  make dev          Start all services (full stack)"
	@echo "  make infra        Start only DB + Redis (for local backend dev)"
	@echo "  make stop         Stop all services"
	@echo "  make logs         Tail logs from all services"
	@echo "  make logs-worker  Tail Celery worker logs"
	@echo ""
	@echo "  make migrate      Run Alembic migrations"
	@echo "  make seed         Seed demo data"
	@echo "  make test         Run backend tests"
	@echo "  make typecheck    TypeScript type check"
	@echo ""
	@echo "  make keys         Generate SECRET_KEY and ENCRYPTION_KEY"
	@echo "  make shell-db     Open psql shell"
	@echo "  make shell-back   Open bash in backend container"
	@echo "  make clean        Remove containers + volumes (DESTRUCTIVE)"
	@echo ""

# ─── Services ─────────────────────────────────────────────────────────────────
dev:
	$(DOCKER_COMPOSE) up

dev-bg:
	$(DOCKER_COMPOSE) up -d
	@echo "✅ Started in background"
	@echo "   API:       http://localhost:8000/docs"
	@echo "   Dashboard: http://localhost:3000"

infra:
	$(DOCKER_COMPOSE) up -d db redis
	@echo "✅ PostgreSQL + Redis running"

stop:
	$(DOCKER_COMPOSE) down

logs:
	$(DOCKER_COMPOSE) logs -f --tail=50

logs-worker:
	$(DOCKER_COMPOSE) logs -f --tail=50 celery_worker celery_beat

# ─── Database ─────────────────────────────────────────────────────────────────
migrate:
	@echo "Running Alembic migrations..."
	$(DOCKER_COMPOSE) run --rm backend alembic upgrade head
	@echo "✅ Migrations complete"

migrate-local:
	@echo "Running migrations against local DB..."
	cd backend && alembic upgrade head

rollback:
	$(DOCKER_COMPOSE) run --rm backend alembic downgrade -1

migration-new:
	@read -p "Migration name: " name; \
	$(DOCKER_COMPOSE) run --rm backend alembic revision --autogenerate -m "$$name"

seed:
	@echo "Seeding demo data..."
	$(DOCKER_COMPOSE) run --rm backend python /scripts/seed_demo.py
	@echo "   Login: demo@restauranteos.com / demo1234"

seed-local:
	cd backend && python ../scripts/seed_demo.py

# ─── Tests ────────────────────────────────────────────────────────────────────
test:
	cd backend && pip install -q aiosqlite && pytest tests/ -v --tb=short

test-watch:
	cd backend && ptw tests/ -- -v

typecheck:
	cd frontend && npm run type-check

# ─── Shell access ─────────────────────────────────────────────────────────────
shell-db:
	$(DB_CONTAINER) psql -U restaurantos -d restaurantos

shell-back:
	$(BACKEND) bash

# ─── Helpers ──────────────────────────────────────────────────────────────────
keys:
	@echo ""
	@echo "# Add these to your .env file:"
	@echo ""
	@printf "SECRET_KEY=" && python3 -c "import secrets; print(secrets.token_hex(32))"
	@printf "ENCRYPTION_KEY=" && python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())" 2>/dev/null || \
		pip install -q cryptography && python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
	@echo ""

setup:
	@echo "🚀 First-time setup..."
	cp -n .env.example .env && echo "✅ .env created" || echo "⚠️  .env already exists"
	$(DOCKER_COMPOSE) up -d db redis
	@echo "⏳ Waiting for PostgreSQL..."
	@sleep 4
	$(DOCKER_COMPOSE) run --rm backend alembic upgrade head
	@echo ""
	@echo "✅ Setup complete! Run: make dev"

clean:
	@echo "⚠️  This will DELETE all containers and volumes (data will be lost)"
	@read -p "Continue? [y/N] " confirm; \
	if [ "$$confirm" = "y" ]; then \
		$(DOCKER_COMPOSE) down -v --remove-orphans; \
		echo "🗑️  Cleaned"; \
	else \
		echo "Aborted"; \
	fi
