from abc import ABC, abstractmethod


class FileParseError(Exception):
    """Raised when a file cannot be parsed at all (corrupt, wrong format, etc.)."""


class AbstractParser(ABC):
    @abstractmethod
    def parse(self, xml_content: str, file_name: str) -> list[dict]:
        """Parse file content into a list of canonical transaction dicts."""

    @abstractmethod
    def validate_contract(self, contract_path: str, xml_content: str) -> None:
        """Validate xml_content against the source contract. Raises on violation."""

    @abstractmethod
    def get_contract_version(self) -> str:
        """Return the contract version string, e.g. 'abn_amro_camt053_v1.0'."""

    @abstractmethod
    def get_bank(self) -> str:
        """Return the bank identifier string, e.g. 'abn_amro'."""
