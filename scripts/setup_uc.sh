#!/usr/bin/env bash
# One-time Unity Catalog setup for the personal-finance project.
# Run once per Databricks workspace before first bundle deploy.
#
# Prerequisites:
#   databricks auth login --host <workspace-url>
#   databricks CLI >= 0.200

set -euo pipefail

CATALOGS=("dev_personal_finance" "prod_personal_finance")
SCHEMAS=("bronze" "silver" "gold")
INGESTION_VOLUMES=("dev_personal_finance.ingestion.camt053" "prod_personal_finance.ingestion.camt053")

echo "=== Creating Unity Catalog resources ==="

for catalog in "${CATALOGS[@]}"; do
  echo "Creating catalog: $catalog"
  databricks unity-catalog catalogs create --name "$catalog" 2>/dev/null || echo "  (already exists)"

  for schema in "${SCHEMAS[@]}"; do
    echo "  Creating schema: $catalog.$schema"
    databricks unity-catalog schemas create --catalog-name "$catalog" --name "$schema" 2>/dev/null || echo "    (already exists)"
  done

  echo "  Creating schema: $catalog.ingestion"
  databricks unity-catalog schemas create --catalog-name "$catalog" --name "ingestion" 2>/dev/null || echo "    (already exists)"
done

echo ""
echo "Creating ingestion volumes:"
for vol in "${INGESTION_VOLUMES[@]}"; do
  IFS='.' read -r cat sch vol_name <<< "$vol"
  echo "  $cat.$sch.$vol_name"
  databricks unity-catalog volumes create \
    --catalog-name "$cat" \
    --schema-name "$sch" \
    --name "$vol_name" \
    --volume-type MANAGED 2>/dev/null || echo "    (already exists)"
done

echo ""
echo "=== Setup complete ==="
echo "Next: databricks bundle deploy --target dev"
