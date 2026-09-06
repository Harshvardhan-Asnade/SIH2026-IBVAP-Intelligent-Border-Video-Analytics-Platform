.PHONY: dev test lint format docker-up docker-down migration

dev:
	@echo "Starting development environment with Docker..."
	docker-compose up --build

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

test:
	docker-compose exec backend pytest

lint:
	docker-compose exec backend flake8 app tests
	docker-compose exec frontend npm run lint

format:
	docker-compose exec backend black app tests
	docker-compose exec frontend npm run format

migration:
	@read -p "Enter migration message: " message; \
	docker-compose exec backend alembic revision --autogenerate -m "$$message"
