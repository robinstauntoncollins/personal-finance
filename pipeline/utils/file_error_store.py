from datetime import datetime, timezone


_CREATE_DDL = """
CREATE TABLE IF NOT EXISTS {catalog}.{schema}.file_error_log (
    file_name       STRING NOT NULL,
    file_path       STRING NOT NULL,
    error_reason    STRING NOT NULL,
    error_timestamp TIMESTAMP NOT NULL,
    pipeline_run_id STRING NOT NULL
)
USING DELTA
"""


def log_file_error(
    spark,
    catalog: str,
    schema: str,
    file_name: str,
    file_path: str,
    error_reason: str,
    pipeline_run_id: str,
) -> None:
    """Append one row to {catalog}.{schema}.file_error_log."""
    spark.sql(_CREATE_DDL.format(catalog=catalog, schema=schema))

    row = {
        "file_name": file_name,
        "file_path": file_path,
        "error_reason": error_reason,
        "error_timestamp": datetime.now(tz=timezone.utc),
        "pipeline_run_id": pipeline_run_id,
    }
    spark.createDataFrame([row]).write.mode("append").saveAsTable(
        f"{catalog}.{schema}.file_error_log"
    )
