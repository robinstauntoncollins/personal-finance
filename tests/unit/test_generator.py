"""Unit tests for the synthetic CAMT.053 data generator."""

import subprocess
import sys
from pathlib import Path

import pytest

_GENERATOR = Path(__file__).parent.parent.parent / "data" / "synthetic" / "generator.py"
_SAMPLE_DIR = Path(__file__).parent.parent.parent / "data" / "synthetic" / "sample"
_XSD_PATH = Path(__file__).parent.parent.parent / "data" / "schemas" / "camt.053.001.02.xsd"


def _run_generator(*args) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(_GENERATOR)] + list(args),
        capture_output=True, text=True,
    )


class TestGeneratorOutput:
    def test_default_run_produces_xsd_valid_files(self, tmp_path):
        result = _run_generator("--seed", "42", "--months", "2", "--output", str(tmp_path))
        assert result.returncode == 0, result.stderr
        files = list(tmp_path.glob("*.xml"))
        assert len(files) == 2

        if _XSD_PATH.exists():
            import xmlschema
            schema = xmlschema.XMLSchema(str(_XSD_PATH))
            for f in files:
                schema.validate(f.read_text())

    def test_record_count_matches_expected_for_seed42_month1(self, tmp_path):
        result = _run_generator("--seed", "42", "--months", "1", "--output", str(tmp_path))
        assert result.returncode == 0
        # seed=42, 1 month produces 9 entries (deterministic)
        assert "9 entries" in result.stdout

    def test_inject_invalid_produces_invalid_records(self, tmp_path):
        result = _run_generator("--seed", "999", "--months", "1",
                                "--inject-invalid", "2", "--output", str(tmp_path))
        assert result.returncode == 0
        assert "2 invalid" in result.stdout

    def test_deterministic_same_output_on_repeat_calls(self, tmp_path):
        dir_a = tmp_path / "a"
        dir_b = tmp_path / "b"
        dir_a.mkdir()
        dir_b.mkdir()
        _run_generator("--seed", "42", "--months", "3", "--output", str(dir_a))
        _run_generator("--seed", "42", "--months", "3", "--output", str(dir_b))
        for fname in ["demo_2024_01.xml", "demo_2024_02.xml", "demo_2024_03.xml"]:
            assert (dir_a / fname).read_text() == (dir_b / fname).read_text()

    def test_output_flag_writes_to_correct_directory(self, tmp_path):
        custom_dir = tmp_path / "custom"
        result = _run_generator("--seed", "1", "--months", "1", "--output", str(custom_dir))
        assert result.returncode == 0
        assert (custom_dir / "demo_2024_01.xml").exists()
