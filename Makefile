.PHONY: help sync dev \
	lint lint-fix lint-format lint-format-check typecheck pre-commit \
	docker-up docker-down docker-logs \
	migrate migration migrate-check create-user \
	test test-unit test-cov

.DEFAULT_GOAL := help

BLUE := \033[0;34m
GREEN := \033[0;32m
YELLOW := \033[1;33m
NC := \033[0m

# Файл окружения (переопределяется: make dev ENV_FILE=.env.prod)
ENV_FILE ?= .env


help: ## Показать это сообщение
	@printf "$(BLUE)cosmic_python — доступные команды$(NC)\n"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "$(GREEN)%-16s$(NC) %s\n", $$1, $$2}'
	@echo ""


## Разработка
sync: ## Установить зависимости из uv.lock
	@printf "$(BLUE)Синхронизация зависимостей...$(NC)\n"
	uv sync
	@printf "$(GREEN)✓ Готово$(NC)\n"

dev: ## Запустить сервер разработки с автоперезагрузкой
	@printf "$(BLUE)Запуск сервера (env: $(ENV_FILE))...$(NC)\n"
	uv run --env-file $(ENV_FILE) uvicorn --factory app.main:create_app --ws-max-size 3200 --ws-max-queue 4 --reload --host 127.0.0.1 --port 8000


## Качество кода
lint: ## Проверка ruff
	uv run ruff check .

lint-fix: ## Проверка ruff с автоисправлением
	uv run ruff check --fix .

lint-format: ## Форматирование ruff
	uv run ruff format .

lint-format-check: ## Проверить форматирование ruff, не меняя файлы
	uv run ruff format --check app/ tests/ alembic/

typecheck: ## Статическая проверка типов
	uv run pyright

pre-commit: ## Прогнать все pre-commit хуки
	uv run pre-commit run --all-files


## Инфраструктура
docker-up: ## Поднять PostgreSQL и Redis
	@printf "$(BLUE)Запуск PostgreSQL и Redis...$(NC)\n"
	docker compose up -d postgres redis
	@printf "$(GREEN)✓ PostgreSQL: localhost:5432, Redis: localhost:6379$(NC)\n"

docker-down: ## Остановить сервисы
	docker compose down

docker-logs: ## Логи сервисов
	docker compose logs -f


## Миграции
migrate: ## Применить миграции
	uv run --env-file $(ENV_FILE) alembic upgrade head

migration: ## Создать миграцию (make migration NAME="add users")
	@if [ -z "$(NAME)" ]; then printf "$(YELLOW)Использование: make migration NAME=\"описание\"$(NC)\n"; exit 1; fi
	uv run --env-file $(ENV_FILE) alembic revision --autogenerate -m "$(NAME)"

migrate-check: ## Проверить, что миграции не разошлись с метаданными
	uv run --env-file $(ENV_FILE) alembic check

create-user: ## Создать пользователя (make create-user EMAIL=a@b.c USERNAME=ada), пароль спросят
	@if [ -z "$(EMAIL)" ] || [ -z "$(USERNAME)" ]; then \
		printf "$(YELLOW)Использование: make create-user EMAIL=a@b.c USERNAME=ada$(NC)\n"; exit 1; \
	fi
	@uv run --env-file $(ENV_FILE) python -m app.cli.create_user --email $(EMAIL) --username $(USERNAME) $(if $(PASSWORD),--password $(PASSWORD))


## Тесты
test: ## Все тесты
	uv run pytest tests/ -v

test-unit: ## Только юнит-тесты (без Docker)
	uv run pytest tests/ -v -m "not integration"

test-cov: ## Тесты с отчётом покрытия
	uv run pytest tests/ --cov=app --cov-report=html --cov-report=term-missing -v
	@printf "$(BLUE)Отчёт: htmlcov/index.html$(NC)\n"


