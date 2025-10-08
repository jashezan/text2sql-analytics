# Text2SQL Analytics System - Makefile
# Unified application with API + Dashboard on single port

.PHONY: help install setup test clean start-app test-full

# Default target
help:
	@echo "Text2SQL Analytics System - Available Commands:"
	@echo ""
	@echo "Setup & Installation:"
	@echo "  make install     - Install dependencies"
	@echo "  make setup       - Full system setup (database + dependencies)"
	@echo ""
	@echo "Testing:"
	@echo "  make test        - Run all tests"
	@echo "  make test-full   - Run comprehensive system tests"
	@echo "  make test-cov    - Run tests with coverage report"
	@echo ""
	@echo "Running Services:"
	@echo "  make start-app   - Start unified application (API + Dashboard)"
	@echo "  make start-db    - Start database (Docker)"
	@echo "  make stop-db     - Stop database (Docker)"
	@echo ""
	@echo "Docker Operations:"
	@echo "  make docker-up   - Start all services with Docker"
	@echo "  make docker-down - Stop all Docker services"
	@echo "  make docker-logs - View application logs"
	@echo "  make docker-status - Check service status"
	@echo ""
	@echo "Development:"
	@echo "  make clean       - Clean temporary files"
	@echo "  make lint        - Run code linting"
	@echo "  make format      - Format code with black"

# Installation
install:
	pip install -r requirements.txt

# Full setup
setup:
	@echo "Setting up Text2SQL Analytics System..."
	python quick_start.py

# Database operations
start-db:
	docker-compose up -d
	@echo "Database started. Waiting for it to be ready..."
	sleep 10

stop-db:
	docker-compose down
	@echo "Database stopped."

# Testing
test:
	pytest tests/ -v

test-full:
	python scripts/test_full_app.py

test-cov:
	pytest --cov=src --cov-report=html --cov-report=term

# Running services
start-app:
	@echo "Starting unified application (API + Dashboard)..."
	python scripts/start_server.py
	@echo ""
	@echo "🌐 Application is running at:"
	@echo "  • Dashboard: http://localhost:8000"
	@echo "  • API: http://localhost:8000/api/v1"
	@echo "  • Docs: http://localhost:8000/docs"

# Docker commands
docker-build:
	@echo "Building Docker images..."
	docker-compose build

docker-up:
	@echo "Starting all services with Docker..."
	docker-compose up -d
	@echo "Services started. Check status with: make docker-status"

docker-up-dev:
	@echo "Starting development environment with debugging..."
	docker-compose --profile dev up -d
	@echo "Development environment started with debug port 5678"

docker-down:
	@echo "Stopping all Docker services..."
	docker-compose down

docker-logs:
	@echo "Showing logs for all services..."
	docker-compose logs -f

docker-logs-app:
	@echo "Showing application logs..."
	docker-compose logs -f app


docker-status:
	@echo "Docker services status:"
	docker-compose ps

docker-restart:
	@echo "Restarting all services..."
	docker-compose restart

docker-clean:
	@echo "Cleaning up Docker resources..."
	docker-compose down -v
	docker system prune -f

# Development
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf htmlcov/
	rm -rf .coverage
	rm -rf .pytest_cache/
	rm -rf build/
	rm -rf dist/

lint:
	flake8 src/ tests/
	mypy src/

format:
	black src/ tests/
	isort src/ tests/

# Quick start for development
dev-setup: install start-db
	@echo "Development environment ready!"
	@echo "Run 'make start-app' to start the unified application"
	@echo "Or run 'make docker-up' to start everything with Docker"

# Production deployment
deploy: docker-build docker-up
	@echo "🚀 Application deployed successfully!"
	@echo "Access at: http://localhost:8000"
