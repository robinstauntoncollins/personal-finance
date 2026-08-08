#!/usr/bin/env bash
# One-time Unity Catalog setup for the personal-finance project.
# Run once per Databricks workspace before first bundle deploy.
#
# Prerequisites:
#   databricks auth login --host <workspace-url>
#   databricks CLI >= 0.200
#
# On failure: automatically rolls back any resources created in this run.
# To manually undo a successful run:
#   databricks volumes delete dev_personal_finance.ingestion.camt053
#   databricks volumes delete prod_personal_finance.ingestion.camt053
#   databricks volumes delete dev_personal_finance.ingestion.autoloader_checkpoint
#   databricks volumes delete prod_personal_finance.ingestion.autoloader_checkpoint
#   databricks schemas delete dev_personal_finance.bronze --force
#   databricks schemas delete dev_personal_finance.silver --force
#   databricks schemas delete dev_personal_finance.gold --force
#   databricks schemas delete dev_personal_finance.ingestion --force
#   databricks schemas delete prod_personal_finance.bronze --force
#   databricks schemas delete prod_personal_finance.silver --force
#   databricks schemas delete prod_personal_finance.gold --force
#   databricks schemas delete prod_personal_finance.ingestion --force
#   databricks catalogs delete dev_personal_finance --force
#   databricks catalogs delete prod_personal_finance --force

set -euo pipefail

CATALOGS=("dev_personal_finance" "prod_personal_finance")
SCHEMAS=("bronze" "silver" "gold")
INGESTION_VOLUMES=("dev_personal_finance.ingestion.camt053" "prod_personal_finance.ingestion.camt053")
CHECKPOINT_VOLUMES=("dev_personal_finance.ingestion.autoloader_checkpoint" "prod_personal_finance.ingestion.autoloader_checkpoint")

# Track resources created in this run for automatic rollback on failure.
# Only resources created here (not pre-existing ones) are rolled back.
created_volumes=()
created_schemas=()
created_catalogs=()

rollback() {
  local exit_code=$?
  [[ $exit_code -eq 0 ]] && return
  set +e  # rollback must run to completion regardless of individual failures

  echo "" >&2
  echo "=== FAILED (exit code $exit_code) — rolling back this run ===" >&2

  # Delete in reverse dependency order: volumes → schemas → catalogs
  local i
  i=${#created_volumes[@]}
  while (( i-- > 0 )); do
    echo "  deleting volume: ${created_volumes[$i]}" >&2
    databricks volumes delete "${created_volumes[$i]}" >&2 2>&1 \
      || echo "  WARNING: could not delete volume ${created_volumes[$i]} — remove manually" >&2
  done

  i=${#created_schemas[@]}
  while (( i-- > 0 )); do
    echo "  deleting schema: ${created_schemas[$i]}" >&2
    databricks schemas delete "${created_schemas[$i]}" --force >&2 2>&1 \
      || echo "  WARNING: could not delete schema ${created_schemas[$i]} — remove manually" >&2
  done

  i=${#created_catalogs[@]}
  while (( i-- > 0 )); do
    echo "  deleting catalog: ${created_catalogs[$i]}" >&2
    databricks catalogs delete "${created_catalogs[$i]}" --force >&2 2>&1 \
      || echo "  WARNING: could not delete catalog ${created_catalogs[$i]} — remove manually" >&2
  done

  echo "=== Rollback complete ===" >&2
}

trap rollback EXIT

# Check whether a UC resource already exists.
# Returns 0 if it exists, 1 if it does not.
uc_exists() {
  local resource_type="$1"
  local full_name="$2"
  case "$resource_type" in
    catalog) databricks catalogs get "$full_name" > /dev/null 2>&1 ;;
    schema)  databricks schemas get "$full_name"  > /dev/null 2>&1 ;;
    volume)  databricks volumes read "$full_name" > /dev/null 2>&1 ;;
  esac
}

# Create a UC resource.
# - Checks existence first (avoids ambiguous API errors on managed-storage workspaces).
# - Records newly created resources for automatic rollback on failure.
# - Exits with clear instructions if catalog creation requires the UI.
#
# Usage: uc_create <type> <full-name> <databricks command...>
uc_create() {
  local resource_type="$1"
  local full_name="$2"
  shift 2

  if uc_exists "$resource_type" "$full_name"; then
    echo "  (already exists, skipped): $full_name"
    return
  fi

  local output rc
  output=$("$@" 2>&1) && rc=0 || rc=$?
  if [[ $rc -eq 0 ]]; then
    echo "  created: $full_name"
    case "$resource_type" in
      catalog) created_catalogs+=("$full_name") ;;
      schema)  created_schemas+=("$full_name") ;;
      volume)  created_volumes+=("$full_name") ;;
    esac
  elif echo "$output" | grep -qiE "Metastore storage root URL does not exist|Default Storage is enabled"; then
    echo "" >&2
    echo "  MANUAL STEP REQUIRED — cannot create catalog '$full_name' via CLI on this workspace." >&2
    echo "  This workspace uses Databricks-managed storage, which requires catalog creation via the UI." >&2
    echo "" >&2
    echo "  In the Databricks UI:" >&2
    echo "    Catalog (left nav) → + Add → Add a catalog → name: $full_name → Create" >&2
    echo "" >&2
    echo "  Create both dev_personal_finance and prod_personal_finance, then re-run this script." >&2
    echo "  Re-running is safe — existing resources are detected and skipped." >&2
    exit 1
  else
    echo "  ERROR (exit $rc): ${output:-<no output>}" >&2
    exit 1
  fi
}

echo "=== Creating Unity Catalog resources ==="

for catalog in "${CATALOGS[@]}"; do
  echo "Catalog: $catalog"
  uc_create catalog "$catalog" databricks catalogs create "$catalog"

  for schema in "${SCHEMAS[@]}"; do
    uc_create schema "$catalog.$schema" databricks schemas create "$schema" "$catalog"
  done
  uc_create schema "$catalog.ingestion" databricks schemas create "ingestion" "$catalog"
done

echo ""
echo "Volumes:"
for vol in "${INGESTION_VOLUMES[@]}"; do
  IFS='.' read -r cat sch vol_name <<< "$vol"
  uc_create volume "$cat.$sch.$vol_name" databricks volumes create "$cat" "$sch" "$vol_name" MANAGED
done

echo ""
echo "Checkpoint volumes:"
for vol in "${CHECKPOINT_VOLUMES[@]}"; do
  IFS='.' read -r cat sch vol_name <<< "$vol"
  uc_create volume "$cat.$sch.$vol_name" databricks volumes create "$cat" "$sch" "$vol_name" MANAGED
done

echo ""
echo "=== Setup complete ==="
echo "Next: databricks bundle deploy --target dev"
