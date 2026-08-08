# Load .env if it exists — exports all vars to child processes
ifneq (,$(wildcard .env))
  include .env
  export
endif

DATABRICKS_DIR := databricks
TARGET         ?= dev

.PHONY: help deploy validate destroy run upload test lint setup-uc

help:
	@echo "Usage: make <target> [TARGET=dev|prod]"
	@echo ""
	@echo "  deploy      Deploy the bundle to Databricks (default: dev)"
	@echo "  validate    Validate the bundle without deploying"
	@echo "  destroy     Tear down deployed resources for a target"
	@echo "  run         Trigger the pipeline workflow run now"
	@echo "  upload      Upload demo XML to the ingestion volume"
	@echo "  test        Run Python unit tests"
	@echo "  lint        Run ruff linter"
	@echo "  setup-uc    Create Unity Catalog resources (one-time)"
	@echo ""
	@echo "  TARGET defaults to 'dev'. Use TARGET=prod for production."

deploy:
	cd $(DATABRICKS_DIR) && databricks bundle deploy --target $(TARGET)

validate:
	cd $(DATABRICKS_DIR) && databricks bundle validate --target $(TARGET)

destroy:
	cd $(DATABRICKS_DIR) && databricks bundle destroy --target $(TARGET)

run:
	cd $(DATABRICKS_DIR) && databricks bundle run --target $(TARGET) personal_finance_trigger

upload:
	$(eval _TOKEN := $(shell databricks auth token --output json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])"))
	curl -fsSL -X PUT \
		-H "Authorization: Bearer $(_TOKEN)" \
		-H "Content-Type: application/octet-stream" \
		--data-binary @data/synthetic/sample/demo_2024_01.xml \
		"$(DATABRICKS_HOST)/api/2.0/fs/files/Volumes/$(TARGET)_personal_finance/ingestion/camt053/demo_2024_01.xml"

test:
	uv run pytest

lint:
	uv run ruff check .

setup-uc:
	bash scripts/setup_uc.sh
