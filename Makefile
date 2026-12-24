SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help

FOYER_DEMO ?= 0
DEV_DATA_DIR ?= $(CURDIR)/data/dev
E2E_DATA_DIR ?= $(CURDIR)/data/e2e

.PHONY: help dev demo test lint build up e2e openapi check-bind

help:
	@echo "Targets: dev demo test lint build up e2e openapi check-bind"

# The Vite config proxies /api and /health to VITE_API_PROXY.
dev:
	mkdir -p "$(DEV_DATA_DIR)"
	trap 'kill 0' EXIT INT TERM; \
	(cd backend && FOYER_DATA_DIR="$(DEV_DATA_DIR)" FOYER_DEMO="$(FOYER_DEMO)" \
		uv run uvicorn foyer.main:app --reload --reload-dir src --host 127.0.0.1 --port 8000) & \
	(cd frontend && VITE_API_PROXY=http://127.0.0.1:8000 npm run dev -- --host 127.0.0.1) & \
	wait

demo:
	$(MAKE) dev FOYER_DEMO=1

test:
	cd backend && uv run pytest
	cd frontend && CI=true npm run test

lint:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy
	cd frontend && npm run check && npm run lint

build:
	docker compose build

up:
	docker compose up -d --build --wait

e2e:
	mkdir -p "$(E2E_DATA_DIR)"
	cd frontend && FOYER_DATA_DIR="$(E2E_DATA_DIR)" FOYER_STATIC_DIR="$(CURDIR)/frontend/dist" npm run e2e

openapi:
	cd backend && uv run foyer openapi dump

check-bind:
	./scripts/check-bind.sh
