PYTHON ?= python3
IMAGE ?= pagestack:latest
URLS ?= examples/urls.txt
OUTPUT ?= output.epub
ARGS ?=
DOCKER_RUN ?= docker run --rm -e REQUESTS_CA_BUNDLE -e SSL_CERT_FILE -v "$(PWD)":/work -w /work

.PHONY: help install run dry-run docker-check docker-build docker-help docker-run docker-dry-run compose-build compose-help compose-run compose-dry-run best-build best-dry-run best

help:
	@echo "Targets:"
	@echo "  make install            Install package in editable mode"
	@echo "  make run               Run local CLI (URLS=... OUTPUT=... ARGS='...')"
	@echo "  make dry-run           Run local CLI in dry-run mode"
	@echo "  make docker-build      Build Docker image"
	@echo "  make docker-help       Show pagestack --help from container"
	@echo "  make docker-run        Run container and generate EPUB"
	@echo "  make docker-dry-run    Run container in dry-run mode"
	@echo "  make compose-build     Build Docker Compose service image"
	@echo "  make compose-help      Show pagestack --help via Compose"
	@echo "  make compose-run       Run via Compose and generate EPUB"
	@echo "  make compose-dry-run   Run via Compose in dry-run mode"
	@echo "  make best-build        Recommended: build with Compose"
	@echo "  make best-dry-run      Recommended: dry-run with Compose"
	@echo "  make best              Recommended: generate EPUB with Compose"

install:
	$(PYTHON) -m pip install -e .

run:
	$(PYTHON) src/pagestack/main.py $(URLS) $(OUTPUT) $(ARGS)

dry-run:
	$(PYTHON) src/pagestack/main.py $(URLS) --dry-run $(ARGS)

docker-check:
	@docker info >/dev/null 2>&1 || (echo "Docker daemon is not running. Start Docker Desktop and retry."; exit 1)

docker-build: docker-check
	docker build -t $(IMAGE) .

docker-help: docker-check
	$(DOCKER_RUN) $(IMAGE) --help

docker-run: docker-check
	$(DOCKER_RUN) $(IMAGE) $(URLS) $(OUTPUT) $(ARGS)

docker-dry-run: docker-check
	$(DOCKER_RUN) $(IMAGE) $(URLS) --dry-run $(ARGS)

compose-build: docker-check
	docker compose build pagestack

compose-help: docker-check
	docker compose run --rm pagestack --help

compose-run: docker-check
	docker compose run --rm pagestack $(URLS) $(OUTPUT) $(ARGS)

compose-dry-run: docker-check
	docker compose run --rm pagestack $(URLS) --dry-run $(ARGS)

# Recommended aliases (Compose-based workflow).
best-build: compose-build

best-dry-run: compose-dry-run

best: compose-run
