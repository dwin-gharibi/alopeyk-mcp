.DEFAULT_GOAL := help
.PHONY: help venv install dev smoke diagrams test lint fmt run run-http clean docker-build docker-run

VENV ?= .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
IMAGE ?= alopeyk-mcp:latest

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

$(PY):
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip

venv: $(PY)

install: $(PY)
	$(PIP) install -e .

dev: $(PY)
	$(PIP) install -e ".[dev]"
	$(PIP) install diagrams cairosvg build

smoke:
	$(PY) scripts/smoke_test.py

test:
	$(PY) -m pytest -q

lint:
	$(VENV)/bin/ruff check src tests

fmt:
	$(VENV)/bin/ruff check --fix src tests

run:
	$(PY) -m alopeyk_mcp

run-http:
	$(PY) -m alopeyk_mcp --transport streamable-http --host 0.0.0.0 --port 8000

docker-build:
	docker build -t $(IMAGE) .

docker-run:
	docker run --rm -p 8000:8000 \
		-e ALOPEYK_ACCESS_TOKEN -e ALOPEYK_EMAIL -e ALOPEYK_PASSWORD \
		-e ALOPEYK_ENABLE_ORDERING \
		$(IMAGE)
