"""ABN AMRO CAMT.053 parser.

Parses ISO 20022 CAMT.053.001.02 XML exports produced by ABN AMRO and returns
a list of canonical transaction dicts matching the bronze.canonical_transaction schema.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml
from lxml import etree

from pipeline.parsers.base import AbstractParser, FileParseError
from pipeline.utils.dedup import compute_source_row_hash

_NS = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.02"
_CONTRACT_VERSION = "abn_amro_camt053_v1.0"
_BANK = "abn_amro"


def _tag(local: str) -> str:
    return f"{{{_NS}}}{local}"


def _text(element, *path: str, default: str | None = None) -> str | None:
    node = element
    for part in path:
        node = node.find(_tag(part))
        if node is None:
            return default
    return node.text if node is not None else default


def _date(element, *path: str):
    raw = _text(element, *path)
    if raw is None:
        return None
    try:
        from datetime import date
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _decimal(text: str | None) -> Decimal | None:
    if text is None:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


class AbnAmroCamt053Parser(AbstractParser):
    def get_bank(self) -> str:
        return _BANK

    def get_contract_version(self) -> str:
        return _CONTRACT_VERSION

    def validate_contract(self, contract_path: str, xml_content: str) -> None:
        """Validate xml_content against the YAML source contract.

        Checks that all required fields exist and that allowed_values constraints hold.
        Raises ValueError with a descriptive message on the first violation.
        """
        with open(contract_path) as f:
            contract = yaml.safe_load(f)

        try:
            root = etree.fromstring(xml_content.encode())
        except etree.XMLSyntaxError as exc:
            raise ValueError(f"XML parse error during contract validation: {exc}") from exc

        ns = {"c": _NS}

        def xpath(path: str):
            results = root.xpath(path, namespaces=ns)
            if results:
                return results[0] if not isinstance(results[0], str) else results[0]
            return None

        all_fields = (
            contract.get("contract", {}).get("statement_fields", [])
            + contract.get("contract", {}).get("entry_fields", [])
            + contract.get("contract", {}).get("tx_detail_fields", [])
        )

        if root.find(f".//{{{_NS}}}Stmt") is None:
            raise ValueError("No Stmt element found in XML")

        for field in all_fields:
            if not field.get("required", False):
                continue

            xpath_str = field["xpath"]
            # Skip attribute xpaths (e.g. Stmt/Ntry/Amt/@Ccy) — validated indirectly
            if "@" in xpath_str:
                continue

            xp = _contract_xpath_to_lxml(xpath_str)
            try:
                nodes = root.xpath(xp, namespaces=ns)
            except Exception:
                continue

            if not nodes:
                raise ValueError(
                    f"Required field missing: {field['canonical_column']} "
                    f"(xpath: {xpath_str})"
                )
            if "allowed_values" in field:
                node = nodes[0]
                val = node.text if hasattr(node, "text") else str(node)
                if val not in field["allowed_values"]:
                    raise ValueError(
                        f"Field {field['canonical_column']} value {val!r} not in "
                        f"allowed_values {field['allowed_values']}"
                    )

    def parse(self, xml_content: str, file_name: str) -> list[dict]:
        """Parse CAMT.053 XML and return canonical transaction dicts.

        Raises FileParseError if the XML cannot be parsed at all.
        """
        try:
            root = etree.fromstring(xml_content.encode())
        except etree.XMLSyntaxError as exc:
            raise FileParseError(f"XML syntax error in {file_name}: {exc}") from exc

        ns_uri = _extract_namespace(root)
        ingested_at = datetime.now(tz=timezone.utc)
        rows = []

        for stmt in root.findall(_tag("Stmt")):
            statement_id = _text(stmt, "Id")
            account_iban = _text(stmt, "Acct", "Id", "IBAN")
            account_currency = _text(stmt, "Acct", "Ccy")
            account_name = _text(stmt, "Acct", "Nm")
            servicer_bic = _text(stmt, "Acct", "Svcr", "FinInstnId", "BIC")

            for ntry in stmt.findall(_tag("Ntry")):
                ntry_ref = _text(ntry, "NtryRef")
                ntry_amt_el = ntry.find(_tag("Amt"))
                ntry_amount = _decimal(ntry_amt_el.text) if ntry_amt_el is not None else None
                ntry_currency = ntry_amt_el.get("Ccy") if ntry_amt_el is not None else None
                credit_debit_ind = _text(ntry, "CdtDbtInd")
                status_cd = _text(ntry, "Sts", "Cd")
                booking_date = _date(ntry, "BookgDt", "Dt")
                value_date = _date(ntry, "ValDt", "Dt")
                reversal_raw = _text(ntry, "RvslInd")
                reversal_indicator = reversal_raw.lower() == "true" if reversal_raw else False
                additional_ntry_inf = _text(ntry, "AddtlNtryInf")

                btc_el = ntry.find(_tag("BkTxCd"))
                bank_transaction_code = None
                if btc_el is not None:
                    domn = btc_el.find(_tag("Domn"))
                    if domn is not None:
                        cd = _text(domn, "Cd")
                        fmly = domn.find(_tag("Fmly"))
                        if fmly is not None:
                            fmly_cd = _text(fmly, "Cd")
                            sub_fmly = _text(fmly, "SubFmlyCd")
                            bank_transaction_code = "/".join(
                                filter(None, [cd, fmly_cd, sub_fmly])
                            )

                tx_details_list = []
                for ntry_dtls in ntry.findall(_tag("NtryDtls")):
                    tx_details_list.extend(ntry_dtls.findall(_tag("TxDtls")))

                if not tx_details_list:
                    tx_details_list = [None]

                for tx_idx, tx_dtls in enumerate(tx_details_list):
                    refs = tx_dtls.find(_tag("Refs")) if tx_dtls is not None else None
                    end_to_end_id = _text(refs, "EndToEndId") if refs is not None else None
                    mandate_id = _text(refs, "MndtId") if refs is not None else None

                    rmt_inf = tx_dtls.find(_tag("RmtInf")) if tx_dtls is not None else None
                    remittance_unstructured = _text(rmt_inf, "Ustrd") if rmt_inf is not None else None
                    additional_tx_info = _text(tx_dtls, "AddtlTxInf") if tx_dtls is not None else None

                    rltd_pties = tx_dtls.find(_tag("RltdPties")) if tx_dtls is not None else None
                    if credit_debit_ind == "DBIT":
                        counterparty_name = _text(rltd_pties, "Cdtr", "Nm") if rltd_pties is not None else None
                        counterparty_iban = _text(rltd_pties, "CdtrAcct", "Id", "IBAN") if rltd_pties is not None else None
                        cpty_agt_el = (tx_dtls.find(_tag("RltdAgts")) if tx_dtls is not None else None)
                        counterparty_agent_bic = _text(cpty_agt_el, "CdtrAgt", "FinInstnId", "BIC") if cpty_agt_el is not None else None
                    else:
                        counterparty_name = _text(rltd_pties, "Dbtr", "Nm") if rltd_pties is not None else None
                        counterparty_iban = _text(rltd_pties, "DbtrAcct", "Id", "IBAN") if rltd_pties is not None else None
                        cpty_agt_el = (tx_dtls.find(_tag("RltdAgts")) if tx_dtls is not None else None)
                        counterparty_agent_bic = _text(cpty_agt_el, "DbtrAgt", "FinInstnId", "BIC") if cpty_agt_el is not None else None

                    source_row_hash = compute_source_row_hash(
                        file_name, statement_id or "", ntry_ref, tx_idx
                    )

                    rows.append({
                        "source_row_hash": source_row_hash,
                        "transaction_ref": ntry_ref,
                        "end_to_end_id": end_to_end_id,
                        "mandate_id": mandate_id,
                        "tx_idx_in_entry": tx_idx,
                        "source_bank": _BANK,
                        "source_format": "camt053",
                        "source_contract_version": _CONTRACT_VERSION,
                        "source_schema_version": ns_uri,
                        "statement_id": statement_id,
                        "source_file_name": file_name,
                        "ingested_at": ingested_at,
                        "account_iban": account_iban,
                        "account_currency": account_currency,
                        "account_name": account_name,
                        "servicer_bic": servicer_bic,
                        "booking_date": booking_date,
                        "value_date": value_date,
                        "amount": ntry_amount,
                        "currency": ntry_currency,
                        "credit_debit_indicator": credit_debit_ind,
                        "status": status_cd,
                        "reversal_indicator": reversal_indicator,
                        "counterparty_name": counterparty_name,
                        "counterparty_iban": counterparty_iban,
                        "counterparty_agent_bic": counterparty_agent_bic,
                        "description": additional_ntry_inf,
                        "remittance_unstructured": remittance_unstructured,
                        "additional_tx_info": additional_tx_info,
                        "bank_transaction_code": bank_transaction_code,
                    })

        return rows


def _extract_namespace(root) -> str:
    """Extract the XML namespace URI from the root element's tag."""
    tag = root.tag
    match = re.match(r"\{([^}]+)\}", tag)
    return match.group(1) if match else ""


def _contract_xpath_to_lxml(xpath: str) -> str:
    """Convert contract YAML XPath (e.g. 'Stmt/Acct/Id/IBAN') to lxml xpath with namespace."""
    parts = xpath.split("/")
    return "//" + "/".join(f"c:{p}" for p in parts)
