"""Lakeflow Spark Declarative Pipeline for personal-finance ingestion.

Triggered mode: runs to completion on Job Compute, driven by a 5-minute
Workflow schedule. See databricks/resources/workflow.yml.

Tables produced:
  bronze.raw_camt053                — verbatim Auto Loader output (append)
  bronze._parsed_camt053            — UDF result per source file (intermediate)
  bronze.file_error_log             — files that failed parsing or contract validation
  bronze._all_canonical_candidates  — exploded valid rows before DQ gating (intermediate)
  bronze.canonical_transaction      — parsed + DQ-validated transactions
  bronze.quarantine_transaction     — rows failing DQ expectations, with failure_reason
"""

import os

import dlt
from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, StringType, StructField, StructType

_CATALOG = os.environ.get("PIPELINE_CATALOG", "dev_personal_finance")
_VOLUME_PATH = os.environ.get(
    "PIPELINE_VOLUME_PATH",
    f"/Volumes/{_CATALOG}/ingestion/camt053/",
)
_CHECKPOINT_PATH = os.environ.get(
    "PIPELINE_CHECKPOINT_PATH",
    f"/Volumes/{_CATALOG}/ingestion/autoloader_checkpoint/",
)
_CONTRACT_PATH = os.environ.get(
    "PIPELINE_CONTRACT_PATH",
    "/Workspace/Repos/personal-finance/contracts/abn_amro_camt053_v1.0.yaml",
)

_TX_SCHEMA = ArrayType(StructType([
    StructField("source_row_hash", StringType()),
    StructField("transaction_ref", StringType()),
    StructField("end_to_end_id", StringType()),
    StructField("mandate_id", StringType()),
    StructField("tx_idx_in_entry", StringType()),
    StructField("source_bank", StringType()),
    StructField("source_format", StringType()),
    StructField("source_contract_version", StringType()),
    StructField("source_schema_version", StringType()),
    StructField("statement_id", StringType()),
    StructField("source_file_name", StringType()),
    StructField("ingested_at", StringType()),
    StructField("account_iban", StringType()),
    StructField("account_currency", StringType()),
    StructField("account_name", StringType()),
    StructField("servicer_bic", StringType()),
    StructField("booking_date", StringType()),
    StructField("value_date", StringType()),
    StructField("amount", StringType()),
    StructField("currency", StringType()),
    StructField("credit_debit_indicator", StringType()),
    StructField("status", StringType()),
    StructField("reversal_indicator", StringType()),
    StructField("counterparty_name", StringType()),
    StructField("counterparty_iban", StringType()),
    StructField("counterparty_agent_bic", StringType()),
    StructField("description", StringType()),
    StructField("remittance_unstructured", StringType()),
    StructField("additional_tx_info", StringType()),
    StructField("bank_transaction_code", StringType()),
]))

# DQ conditions mirrored in both canonical_transaction expectations and quarantine filter
_DQ_FAILURE_CONDITION = (
    "booking_date IS NULL OR "
    "amount <= 0 OR "
    "credit_debit_indicator NOT IN ('CRDT', 'DBIT') OR "
    "account_iban IS NULL OR "
    "source_row_hash IS NULL"
)


@F.udf(returnType=StringType())
def _parse_file(raw_xml: str, file_path: str, file_name: str) -> str:
    """Parse one CAMT.053 file; returns JSON {"rows": [...], "error": null|"message"}.

    Imports are inside the function body so the UDF is safe to run in Python
    worker processes (no SparkSession captured in closure).
    """
    import json

    from pipeline.parsers.abn_amro.camt053 import AbnAmroCamt053Parser
    from pipeline.parsers.base import FileParseError

    result: dict = {"rows": [], "error": None}
    if raw_xml is None:
        return json.dumps(result)

    parser = AbnAmroCamt053Parser()
    try:
        parser.validate_contract(_CONTRACT_PATH, raw_xml)
        rows = parser.parse(raw_xml, file_name)
        for row in rows:
            for k, v in row.items():
                if hasattr(v, "isoformat"):
                    row[k] = v.isoformat()
                elif not isinstance(v, (str, int, float, bool, type(None))):
                    row[k] = str(v)
        result["rows"] = rows
    except (FileParseError, ValueError) as exc:
        result["error"] = str(exc)
    return json.dumps(result)


@dlt.table(
    name="raw_camt053",
    comment="Verbatim Auto Loader output — one row per CAMT.053 file. Never modified.",
    table_properties={"quality": "bronze"},
)
def raw_camt053():
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "binaryFile")
        .option("cloudFiles.schemaLocation", _CHECKPOINT_PATH + "_schema")
        .load(_VOLUME_PATH)
        .select(
            F.col("content").cast(StringType()).alias("_raw_xml"),
            F.col("path").alias("source_file_path"),
            F.regexp_extract(F.col("path"), r"[^/]+$", 0).alias("source_file_name"),
            F.col("modificationTime").alias("source_file_modification_time"),
            F.current_timestamp().alias("ingested_at"),
        )
    )


@dlt.table(
    name="_parsed_camt053",
    comment="Intermediate: UDF parse result per source file. One row per input file.",
    table_properties={"quality": "bronze"},
)
def _parsed_camt053():
    raw = dlt.read_stream("raw_camt053")
    return raw.withColumn(
        "_parse_result",
        _parse_file(
            F.col("_raw_xml"),
            F.col("source_file_path"),
            F.col("source_file_name"),
        ),
    )


@dlt.table(
    name="file_error_log",
    comment="Files that failed contract validation or XML parsing. One row per failed file.",
    table_properties={"quality": "bronze"},
)
def file_error_log():
    pipeline_id = spark.conf.get("spark.databricks.pipeline.id", "unknown")
    return (
        dlt.read_stream("_parsed_camt053")
        .filter(F.get_json_object(F.col("_parse_result"), "$.error").isNotNull())
        .select(
            F.col("source_file_name").alias("file_name"),
            F.col("source_file_path").alias("file_path"),
            F.get_json_object(F.col("_parse_result"), "$.error").alias("error_reason"),
            F.current_timestamp().alias("error_timestamp"),
            F.lit(pipeline_id).alias("pipeline_run_id"),
        )
    )


@dlt.table(
    name="_all_canonical_candidates",
    comment="Intermediate: all successfully-parsed rows before DQ gating.",
    table_properties={"quality": "bronze"},
)
def _all_canonical_candidates():
    valid = (
        dlt.read_stream("_parsed_camt053")
        .filter(F.get_json_object(F.col("_parse_result"), "$.error").isNull())
    )
    return (
        valid
        .withColumn(
            "_tx_array",
            F.from_json(
                F.get_json_object(F.col("_parse_result"), "$.rows"),
                _TX_SCHEMA,
            ),
        )
        .withColumn("_tx", F.explode(F.col("_tx_array")))
        .select(
            F.col("_tx.source_row_hash"),
            F.col("_tx.transaction_ref"),
            F.col("_tx.end_to_end_id"),
            F.col("_tx.mandate_id"),
            F.col("_tx.tx_idx_in_entry").cast("int").alias("tx_idx_in_entry"),
            F.col("_tx.source_bank"),
            F.col("_tx.source_format"),
            F.col("_tx.source_contract_version"),
            F.col("_tx.source_schema_version"),
            F.col("_tx.statement_id"),
            F.col("_tx.source_file_name"),
            F.to_timestamp(F.col("_tx.ingested_at")).alias("ingested_at"),
            F.col("_tx.account_iban"),
            F.col("_tx.account_currency"),
            F.col("_tx.account_name"),
            F.col("_tx.servicer_bic"),
            F.to_date(F.col("_tx.booking_date")).alias("booking_date"),
            F.to_date(F.col("_tx.value_date")).alias("value_date"),
            F.col("_tx.amount").cast("decimal(18,2)").alias("amount"),
            F.col("_tx.currency"),
            F.col("_tx.credit_debit_indicator"),
            F.col("_tx.status"),
            F.col("_tx.reversal_indicator").cast("boolean").alias("reversal_indicator"),
            F.col("_tx.counterparty_name"),
            F.col("_tx.counterparty_iban"),
            F.col("_tx.counterparty_agent_bic"),
            F.col("_tx.description"),
            F.col("_tx.remittance_unstructured"),
            F.col("_tx.additional_tx_info"),
            F.col("_tx.bank_transaction_code"),
        )
    )


@dlt.table(
    name="canonical_transaction",
    comment="Parsed and DQ-validated transactions. One row per TxDtls element passing all expectations.",
    table_properties={"quality": "bronze"},
)
@dlt.expect_or_drop("booking_date_not_null", "booking_date IS NOT NULL")
@dlt.expect_or_drop("amount_positive", "amount > 0")
@dlt.expect_or_drop(
    "valid_credit_debit_indicator",
    "credit_debit_indicator IN ('CRDT', 'DBIT')",
)
@dlt.expect_or_drop("account_iban_not_null", "account_iban IS NOT NULL")
@dlt.expect_or_drop("source_row_hash_not_null", "source_row_hash IS NOT NULL")
def canonical_transaction():
    return dlt.read_stream("_all_canonical_candidates")


@dlt.table(
    name="quarantine_transaction",
    comment="Rows that failed at least one DQ expectation. Includes failure_reason for observability.",
    table_properties={"quality": "bronze"},
)
def quarantine_transaction():
    return (
        dlt.read_stream("_all_canonical_candidates")
        .filter(_DQ_FAILURE_CONDITION)
        .withColumn(
            "failure_reason",
            F.expr(
                "CASE"
                " WHEN booking_date IS NULL THEN 'booking_date_not_null'"
                " WHEN amount <= 0 THEN 'amount_positive'"
                " WHEN credit_debit_indicator NOT IN ('CRDT', 'DBIT') THEN 'valid_credit_debit_indicator'"
                " WHEN account_iban IS NULL THEN 'account_iban_not_null'"
                " WHEN source_row_hash IS NULL THEN 'source_row_hash_not_null'"
                " ELSE 'unknown'"
                " END"
            ),
        )
    )
