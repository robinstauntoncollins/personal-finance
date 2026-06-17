# Databricks notebook — task-check-errors
# Fails the workflow task (and triggers email alert) if any files were unparseable
# in recent pipeline runs. Combined with on_failure email notification in workflow.yml,
# this serves as the FR-019 observable alert for parse errors.

import sys
from datetime import datetime, timedelta, timezone

dbutils.widgets.text("catalog", "dev_personal_finance")
catalog = dbutils.widgets.get("catalog")

recent_cutoff = datetime.now(tz=timezone.utc) - timedelta(hours=1)

error_count = spark.sql(f"""
    SELECT COUNT(*) AS cnt
    FROM {catalog}.bronze.file_error_log
    WHERE error_timestamp >= '{recent_cutoff.isoformat()}'
""").collect()[0]["cnt"]

if error_count > 0:
    errors = spark.sql(f"""
        SELECT file_name, error_reason, error_timestamp
        FROM {catalog}.bronze.file_error_log
        WHERE error_timestamp >= '{recent_cutoff.isoformat()}'
        ORDER BY error_timestamp DESC
    """).collect()

    msg = f"ALERT: {error_count} file(s) failed to parse:\n"
    for row in errors:
        msg += f"  - {row['file_name']}: {row['error_reason']}\n"

    print(msg)
    sys.exit(1)
else:
    print("No parse errors in recent pipeline run.")
