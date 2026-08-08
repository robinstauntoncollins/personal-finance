# Plan: Fix `make upload` failure on empty UC volume

## Context

`make upload` uses `databricks fs cp` to push a demo XML file to the UC volume at `dbfs:/Volumes/dev_personal_finance/ingestion/camt053/`. After the user deleted all files from the volume via the Databricks UI, uploads began failing with "Bad Request". Debug trace confirmed the CLI calls `HEAD /api/2.0/fs/directories/Volumes/.../camt053`, which returns 404 for an *empty* volume — the CLI then aborts rather than writing the file.

The UC Volume object still exists (`databricks volumes read` confirms it). This is a CLI bug in `databricks fs cp`, not a missing resource. `setup_uc.sh` is already idempotent for deleted volumes (it checks with `databricks volumes read` before creating), but it cannot help here because the volume exists — it's just empty.

## Fix: Replace `databricks fs cp` with REST Files API

The Databricks Files API (`PUT /api/2.0/fs/files/<path>`) writes unconditionally — no prior directory check. Replace the CLI-based upload in the Makefile with a `curl` call.

### Auth

- `DATABRICKS_HOST` is already in `.env` and exported to Make recipes via `include .env; export`
- Token: `databricks auth token --output json` → field `access_token` (resolved via `__settings__.default_profile` automatically — no hardcoded profile needed)

### Change to `Makefile` (only file to modify)

Replace the `upload` target:

```makefile
upload:
	$(eval _TOKEN := $(shell databricks auth token --output json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])"))
	curl -fsSL -X PUT \
		-H "Authorization: Bearer $(_TOKEN)" \
		-H "Content-Type: application/octet-stream" \
		--data-binary @data/synthetic/sample/demo_2024_01.xml \
		"$(DATABRICKS_HOST)/api/2.0/fs/files/Volumes/$(TARGET)_personal_finance/ingestion/camt053/demo_2024_01.xml"
```

`$(DATABRICKS_HOST)` expands at Make time from `.env`. `_TOKEN` is a recipe-local Make variable (not exported to shell, safe). The `curl -fsSL` flags cause non-2xx responses to be printed and fail with exit 1.

### No changes to `setup_uc.sh`

The volume recreation path already works. The issue is isolated to the upload mechanism.

## Verification

```bash
# Confirm the volume is currently empty (reproduces the problem state):
databricks fs ls dbfs:/Volumes/dev_personal_finance/ingestion/camt053/

# Run the fixed upload:
make upload

# Verify the file landed:
databricks fs ls dbfs:/Volumes/dev_personal_finance/ingestion/camt053/
```
