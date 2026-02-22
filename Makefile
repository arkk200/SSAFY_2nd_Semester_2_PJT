.PHONY: dev-up dev-down dev-logs dev-ps prod-up prod-down prod-logs prod-ps infra-self-test lint format seed calibrate self-test openapi-export api-types

COMPOSE_BASE = docker compose -f infra/docker-compose.yml
COMPOSE_DEV = $(COMPOSE_BASE) -f infra/docker-compose.dev.yml
COMPOSE_PROD = $(COMPOSE_BASE) -f infra/docker-compose.prod.yml

# 인프라 시작/종료
dev-up:
	$(COMPOSE_DEV) up -d

dev-down:
	$(COMPOSE_DEV) down --remove-orphans

dev-logs:
	$(COMPOSE_DEV) logs -f

dev-ps:
	$(COMPOSE_DEV) ps

prod-up:
	$(COMPOSE_PROD) up -d

prod-down:
	$(COMPOSE_PROD) down --remove-orphans

prod-logs:
	$(COMPOSE_PROD) logs -f

prod-ps:
	$(COMPOSE_PROD) ps

infra-self-test:
	./infra/scripts/self-test.sh

# 린팅 (backend + pipeline + dashboard)
lint:
	@if command -v uv >/dev/null 2>&1; then \
		cd backend && uv run ruff check .; \
	elif [ -x backend/.venv/bin/ruff ]; then \
		cd backend && ./.venv/bin/ruff check .; \
	else \
		echo "백엔드 Ruff를 찾을 수 없습니다. uv 또는 backend/.venv를 준비해주세요."; \
		exit 1; \
	fi
	@if command -v uv >/dev/null 2>&1; then \
		cd pipeline && uv run ruff check .; \
	elif [ -x pipeline/.venv/bin/ruff ]; then \
		cd pipeline && ./.venv/bin/ruff check .; \
	else \
		echo "파이프라인 Ruff를 찾을 수 없습니다. uv 또는 pipeline/.venv를 준비해주세요."; \
		exit 1; \
	fi
	cd admin-dashboard && pnpm lint

# 포맷팅 (backend + pipeline + dashboard)
format:
	@if command -v uv >/dev/null 2>&1; then \
		cd backend && uv run ruff format .; \
	elif [ -x backend/.venv/bin/ruff ]; then \
		cd backend && ./.venv/bin/ruff format .; \
	else \
		echo "백엔드 Ruff를 찾을 수 없습니다. uv 또는 backend/.venv를 준비해주세요."; \
		exit 1; \
	fi
	@if command -v uv >/dev/null 2>&1; then \
		cd pipeline && uv run ruff format .; \
	elif [ -x pipeline/.venv/bin/ruff ]; then \
		cd pipeline && ./.venv/bin/ruff format .; \
	else \
		echo "파이프라인 Ruff를 찾을 수 없습니다. uv 또는 pipeline/.venv를 준비해주세요."; \
		exit 1; \
	fi
	cd admin-dashboard && pnpm format

# 시드 데이터
seed:
	@if command -v uv >/dev/null 2>&1; then \
		cd backend && uv run python -m scripts.seed; \
	elif [ -x backend/.venv/bin/python ]; then \
		cd backend && ./.venv/bin/python -m scripts.seed; \
	else \
		echo "백엔드 Python 실행 환경을 찾을 수 없습니다. uv 또는 backend/.venv를 준비해주세요."; \
		exit 1; \
	fi

# 설치 캘리브레이션
calibrate:
	@if command -v uv >/dev/null 2>&1; then \
		cd pipeline && uv run python -m vision.calibration; \
	elif [ -x pipeline/.venv/bin/python ]; then \
		cd pipeline && ./.venv/bin/python -m vision.calibration; \
	else \
		echo "파이프라인 Python 실행 환경을 찾을 수 없습니다. uv 또는 pipeline/.venv를 준비해주세요."; \
		exit 1; \
	fi

# 셀프테스트 (backend + pipeline + dashboard)
self-test:
	@if command -v uv >/dev/null 2>&1; then \
		cd backend && uv run pytest; \
	elif [ -x backend/.venv/bin/pytest ]; then \
		cd backend && ./.venv/bin/pytest; \
	else \
		echo "백엔드 pytest를 찾을 수 없습니다. uv 또는 backend/.venv를 준비해주세요."; \
		exit 1; \
	fi
	@if command -v uv >/dev/null 2>&1; then \
		cd pipeline && uv run pytest; \
	elif [ -x pipeline/.venv/bin/pytest ]; then \
		cd pipeline && ./.venv/bin/pytest; \
	else \
		echo "파이프라인 pytest를 찾을 수 없습니다. uv 또는 pipeline/.venv를 준비해주세요."; \
		exit 1; \
	fi
	cd admin-dashboard && pnpm test

# OpenAPI 스키마 내보내기 (백엔드 → openapi.json)
openapi-export:
	@if command -v uv >/dev/null 2>&1; then \
		cd backend && uv run python -m scripts.export_openapi; \
	elif [ -x backend/.venv/bin/python ]; then \
		cd backend && ./.venv/bin/python -m scripts.export_openapi; \
	else \
		echo "백엔드 Python 실행 환경을 찾을 수 없습니다. uv 또는 backend/.venv를 준비해주세요."; \
		exit 1; \
	fi

# API 타입 자동 생성 (스키마 내보내기 + 프론트엔드 TypeScript 타입 생성)
api-types: openapi-export
	cd admin-dashboard && pnpm api:generate:file
