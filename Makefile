# Video Downloader Makefile

.PHONY: help install install-dev test test-fast test-slow lint format type-check clean build install-playwright

help:  ## Show this help message
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## Install package for production
	pip install .

install-dev:  ## Install package with development dependencies
	pip install -e ".[dev]"
	python -m playwright install

test:  ## Run all tests
	pytest

test-fast:  ## Run tests excluding slow ones
	pytest -m "not slow"

test-slow:  ## Run only slow tests
	pytest -m "slow"

test-contract:  ## Run contract tests only
	pytest -m "contract"

test-integration:  ## Run integration tests only
	pytest -m "integration"

test-unit:  ## Run unit tests only
	pytest -m "unit"

lint:  ## Run linting
	pylint src/ tests/

format:  ## Format code with black
	black src/ tests/

format-check:  ## Check if code needs formatting
	black --check src/ tests/

type-check:  ## Run type checking
	mypy src/

quality:  ## Run all quality checks
	make format-check
	make type-check
	make lint

clean:  ## Clean build artifacts
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf htmlcov/
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete

build:  ## Build package
	python -m build

install-playwright:  ## Install Playwright browsers
	python -m playwright install

dev-setup: install-dev install-playwright  ## Complete development setup

# Development workflow targets
check: format-check type-check lint test-fast  ## Quick development checks
full-check: format-check type-check lint test  ## Full development checks

# CI/CD targets
ci-install:  ## Install for CI
	pip install -e ".[dev]"
	python -m playwright install --with-deps

ci-test:  ## Run tests for CI
	pytest --cov=video_downloader --cov-report=xml --cov-report=term

ci-quality:  ## Run quality checks for CI
	black --check src/ tests/
	mypy src/
	pylint src/ tests/