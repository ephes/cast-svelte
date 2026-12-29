# Justfile for cast-svelte development

default:
    @just --list

# Install Python and JavaScript dependencies
install:
    uv sync
    npm install --ignore-scripts

# Run the Vite development server (use with CAST_SVELTE_VITE_DEV_MODE=1 for the example site)
js-dev:
    npx vite

# Build the production bundle into cast_svelte/static/cast_svelte/
js-build:
    npx vite build

# Check the TypeScript types
js-typecheck:
    npx svelte-check --tsconfig ./tsconfig.json

# Run the JavaScript tests once
js-test:
    npx vitest run

# Run the JavaScript tests in watch mode
js-test-watch:
    npx vitest

# Lint the Python code
lint:
    uv run ruff check .
    uv run ruff format --check .

# Run the Python tests
test:
    uv run pytest

# Run the Python tests with the current state of django-cast, which has more than its last release (needs a network)
test-develop:
    uv run --isolated --refresh-package django-cast --with "django-cast @ git+https://github.com/ephes/django-cast@develop" pytest

# Test the shipped player in Chromium and WebKit: broken audio files, links to moments, search and bar
test-browser:
    uv run --with playwright playwright install chromium webkit
    CAST_RUN_BROWSER=1 uv run --with playwright pytest tests/test_player_browser.py

# Regenerate the German catalog (django.po) and compile django.mo; commit both (needs GNU gettext)
messages:
    uv run python scripts/messages.py

# Fail if the committed catalog no longer matches the sources
check-messages:
    uv run python scripts/messages.py --check

# All checks: lint, types, catalog, JavaScript tests, and Python tests with both states of django-cast
check: lint js-typecheck check-messages js-test test test-develop

# Create the example database and fill it with a synthetic podcast (needs ffmpeg)
example-seed:
    uv run python manage.py migrate
    uv run python manage.py seed_demo

# Run the example site at http://localhost:8000/ground-loop/
example-run:
    uv run python manage.py runserver
