"""Unit tests for AbnAmroCamt053Parser."""

import hashlib
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from pipeline.parsers.abn_amro.camt053 import AbnAmroCamt053Parser
from pipeline.parsers.base import FileParseError

FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"
CONTRACT_PATH = Path(__file__).parent.parent.parent / "contracts" / "abn_amro_camt053_v1.0.yaml"
VALID_XML_PATH = FIXTURES_DIR / "valid_camt053_single_entry.xml"


@pytest.fixture
def parser():
    return AbnAmroCamt053Parser()


@pytest.fixture
def valid_xml():
    return VALID_XML_PATH.read_text()


class TestBasicParse:
    def test_returns_one_row_for_single_entry(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert len(rows) == 1

    def test_booking_date_is_date_object(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["booking_date"] == date(2024, 1, 15)

    def test_amount_is_decimal(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["amount"] == Decimal("42.50")

    def test_credit_debit_indicator(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["credit_debit_indicator"] == "DBIT"

    def test_account_iban(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["account_iban"] == "NL91ABNA0417164300"

    def test_description_from_additional_ntry_inf(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["description"] == "Albert Heijn 1234"

    def test_counterparty_name_for_dbit(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["counterparty_name"] == "Albert Heijn 1234"

    def test_servicer_bic(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["servicer_bic"] == "ABNANL2A"

    def test_source_bank_constant(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["source_bank"] == "abn_amro"

    def test_contract_version_constant(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["source_contract_version"] == "abn_amro_camt053_v1.0"


class TestSourceRowHashStability:
    def test_hash_stable_on_reparse(self, parser, valid_xml):
        rows1 = parser.parse(valid_xml, "test.xml")
        rows2 = parser.parse(valid_xml, "test.xml")
        assert rows1[0]["source_row_hash"] == rows2[0]["source_row_hash"]

    def test_null_ntry_ref_no_collision_between_tx_indices(self, parser):
        """COALESCE guard: null ntry_ref must not cause hash collision between tx_idx 0 and 1."""
        from pipeline.utils.dedup import compute_source_row_hash

        hash0 = compute_source_row_hash("f.xml", "STMT1", None, 0)
        hash1 = compute_source_row_hash("f.xml", "STMT1", None, 1)
        assert hash0 != hash1

    def test_different_files_produce_different_hashes(self, parser, valid_xml):
        rows_a = parser.parse(valid_xml, "file_a.xml")
        rows_b = parser.parse(valid_xml, "file_b.xml")
        assert rows_a[0]["source_row_hash"] != rows_b[0]["source_row_hash"]


class TestNamespaceExtraction:
    def test_namespace_extracted_from_root(self, parser, valid_xml):
        rows = parser.parse(valid_xml, "test.xml")
        assert rows[0]["source_schema_version"] == "urn:iso:std:iso:20022:tech:xsd:camt.053.001.02"


class TestFileParseError:
    def test_raises_on_non_xml_input(self, parser):
        with pytest.raises(FileParseError):
            parser.parse("not xml content at all", "corrupt.xml")

    def test_raises_on_empty_string(self, parser):
        with pytest.raises(FileParseError):
            parser.parse("", "empty.xml")

    def test_raises_on_malformed_xml(self, parser):
        with pytest.raises(FileParseError):
            parser.parse("<unclosed>", "malformed.xml")


class TestContractValidation:
    def test_valid_xml_passes_contract(self, parser, valid_xml):
        if not CONTRACT_PATH.exists():
            pytest.skip("Contract file not found")
        parser.validate_contract(str(CONTRACT_PATH), valid_xml)  # Should not raise

    def test_missing_iban_fails_contract(self, parser):
        if not CONTRACT_PATH.exists():
            pytest.skip("Contract file not found")
        xml_no_iban = (
            VALID_XML_PATH.read_text()
            .replace("<IBAN>NL91ABNA0417164300</IBAN>", "")
        )
        with pytest.raises(ValueError, match="account_iban"):
            parser.validate_contract(str(CONTRACT_PATH), xml_no_iban)
