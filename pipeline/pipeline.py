"""Lakeflow Spark Declarative Pipeline for personal-finance ingestion.

Triggered mode: runs to completion on Job Compute, driven by a 5-minute
Workflow schedule. See databricks/resources/workflow.yml.

Tables produced:
  bronze.raw_camt053            — verbatim Auto Loader output (append)
  bronze.canonical_transaction  — parsed + validated (MERGE on source_row_hash)
  bronze.quarantine_transaction — DQ failures from expect_or_drop
  bronze.file_error_log         — files that could not be parsed at all
"""

import os

import dlt
from pyspark.sql import functions as F
from pyspark.sql.types import StringType

from pipeline.parsers.abn_amro.camt053 import AbnAmroCamt053Parser
from pipeline.parsers.base import FileParseError
from pipeline.utils.file_error_store import log_file_error

_CATALOG = os.environ.get("PIPELINE_CATALOG", "dev_personal_finance")
_VOLUME_PATH = os.environ.get(
    "PIPELINE_VOLUME_PATH",
    f"/Volumes/{_CATALOG}/ingestion/camt053/",
)
_CHECKPOINT_PATH = os.environ.get(
    "PIPELINE_CHECKPOINT_PATH",
    f"dbfs:/autoloader/{_CATALOG.split('_')[0]}/camt053/",
)
_CONTRACT_PATH = os.environ.get(
    "PIPELINE_CONTRACT_PATH",
    "/Workspace/Repos/personal-finance/contracts/abn_amro_camt053_v1.0.yaml",
)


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
    name="canonical_transaction",
    comment="Parsed and contract-validated transactions. One row per TxDtls element. MERGE on source_row_hash.",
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
    parser = AbnAmroCamt053Parser()

    @F.udf(returnType=StringType())
    def parse_file(raw_xml: str, file_path: str, file_name: str) -> str:
        """Parse one CAMT.053 file and return rows as JSON; log errors to file_error_log."""
        import json

        if raw_xml is None:
            return json.dumps([])
        try:
            parser.validate_contract(_CONTRACT_PATH, raw_xml)
            rows = parser.parse(raw_xml, file_name)
            for row in rows:
                for k, v in row.items():
                    if hasattr(v, "isoformat"):
                        row[k] = v.isoformat()
                    elif hasattr(v, "__str__") and not isinstance(v, str):
                        row[k] = str(v)
            return json.dumps(rows)
        except FileParseError as exc:
            log_file_error(
                spark, _CATALOG, "bronze",
                file_name, file_path, str(exc),
                spark.conf.get("spark.databricks.pipeline.id", "unknown"),
            )
            return json.dumps([])

    raw_df = dlt.read_stream("raw_camt053")

    parsed_json = raw_df.withColumn(
        "_parsed_json",
        parse_file(F.col("_raw_xml"), F.col("source_file_path"), F.col("source_file_name")),
    )

    from pyspark.sql.types import (
        ArrayType, DateType, DecimalType, MapType, StringType, StructField, StructType, TimestampType, BooleanType, IntegerType
    )

    tx_schema = ArrayType(StructType([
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

    exploded = (
        parsed_json
        .withColumn("_tx_array", F.from_json(F.col("_parsed_json"), tx_schema))
        .withColumn("_tx", F.explode(F.col("_tx_array")))
        .select(
            F.col("_tx.source_row_hash"),
            F.col("_tx.transaction_ref"),
            F.col("_tx.end_to_end_id"),
            F.col("_tx.mandate_id"),
            F.col("_tx.tx_idx_in_entry").cast("int"),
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
            F.col("_tx.amount").cast("decimal(18,2)"),
            F.col("_tx.currency"),
            F.col("_tx.credit_debit_indicator"),
            F.col("_tx.status"),
            F.col("_tx.reversal_indicator").cast("boolean"),
            F.col("_tx.counterparty_name"),
            F.col("_tx.counterparty_iban"),
            F.col("_tx.counterparty_agent_bic"),
            F.col("_tx.description"),
            F.col("_tx.remittance_unstructured"),
            F.col("_tx.additional_tx_info"),
            F.col("_tx.bank_transaction_code"),
        )
    )

    return exploded
