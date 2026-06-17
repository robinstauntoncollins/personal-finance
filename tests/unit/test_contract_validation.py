"""Unit tests for CAMT.053 source contract validation."""

from pathlib import Path

import pytest

from pipeline.parsers.abn_amro.camt053 import AbnAmroCamt053Parser

_CONTRACT = Path(__file__).parent.parent.parent / "contracts" / "abn_amro_camt053_v1.0.yaml"
_SAMPLE_DIR = Path(__file__).parent.parent.parent / "data" / "synthetic" / "sample"
_VALID_FIXTURE = Path(__file__).parent.parent / "fixtures" / "valid_camt053_single_entry.xml"


@pytest.fixture
def parser():
    return AbnAmroCamt053Parser()


@pytest.mark.skipif(not _CONTRACT.exists(), reason="Contract file not found")
class TestContractValidation:
    def test_valid_fixture_passes(self, parser):
        parser.validate_contract(str(_CONTRACT), _VALID_FIXTURE.read_text())

    @pytest.mark.skipif(not _SAMPLE_DIR.exists(), reason="Sample data not generated")
    def test_all_demo_files_pass_contract(self, parser):
        files = sorted(_SAMPLE_DIR.glob("demo_*.xml"))
        assert len(files) > 0, "No demo files found in data/synthetic/sample/"
        for f in files:
            parser.validate_contract(str(_CONTRACT), f.read_text())

    def test_missing_iban_fails_with_descriptive_error(self, parser):
        xml = _VALID_FIXTURE.read_text().replace(
            "<IBAN>NL91ABNA0417164300</IBAN>", ""
        )
        with pytest.raises(ValueError, match="account_iban"):
            parser.validate_contract(str(_CONTRACT), xml)

    def test_invalid_currency_fails_with_descriptive_error(self, parser):
        xml = _VALID_FIXTURE.read_text().replace("<Ccy>EUR</Ccy>", "<Ccy>USD</Ccy>")
        with pytest.raises(ValueError, match="account_currency"):
            parser.validate_contract(str(_CONTRACT), xml)
