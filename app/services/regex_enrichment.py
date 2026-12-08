import re
from collections.abc import Sequence
from typing import Literal

from ..models import ExtractedPage
from ..schemas import DatasheetResult, RegexEvidence, RegexFinding

Field = Literal["part_number", "manufacturer", "package"]
FIELDS: tuple[Field, ...] = ("part_number", "manufacturer", "package")
LABELS = {
    "part_number": r"(?:manufacturer\s+part\s+(?:number|no\.?)|part\s+(?:number|no\.?|#)|MPN)",
    "manufacturer": r"manufacturer",
    "package": r"package(?:\s+type)?",
}
PATTERNS = {
    field: re.compile(rf"{label}\s*:\s*(?P<value>\S.{{0,127}})", re.IGNORECASE)
    for field, label in LABELS.items()
}
MPN = re.compile(r"[A-Z0-9][A-Z0-9.+_-]{0,62}", re.IGNORECASE | re.ASCII)
MULTIPLE = re.compile(r"[,;/|]|\b(?:or|and)\b", re.IGNORECASE)
PACKAGE = re.compile(
    r"(?:\d{1,3}[- ]?(?:pin|lead)[- ]+)?"
    r"(?:SOIC|SOP|SSOP|TSSOP|MSOP|QSOP|DIP|PDIP|SIP|QFN|DFN|"
    r"UDFN|TDFN|LQFP|TQFP|PQFP|BGA|FBGA|LGA|WLCSP|CSP|SOT|"
    r"TSOT|SOD|TO|DO|CFP|DPAK|D2PAK)(?:[- ]?\d{1,4}[A-Z]{0,3})?",
    re.IGNORECASE | re.ASCII,
)
REFERENCE = re.compile(r"(?:see|refer to|per|consult)\b", re.IGNORECASE)
PLACEHOLDER = re.compile(r"(?:n/?a|none|unknown|not specified|-+)", re.IGNORECASE)


def _key(value: str) -> str:
    return " ".join(value.split()).casefold()


def _collect(pages: Sequence[ExtractedPage]) -> tuple[
    dict[Field, dict[str, RegexEvidence]], dict[Field, RegexEvidence]
]:
    matches: dict[Field, dict[str, RegexEvidence]] = {field: {} for field in FIELDS}
    ambiguous: dict[Field, RegexEvidence] = {}
    for page in pages:
        for line in page.text.splitlines():
            quote = line.strip()
            if not quote or len(quote) > 160:
                continue
            for field in FIELDS:
                match = PATTERNS[field].fullmatch(quote)
                if match is None:
                    continue
                value = match["value"]
                if PLACEHOLDER.fullmatch(value) or REFERENCE.match(value):
                    continue
                evidence = RegexEvidence(
                    value=value, page=page.number, quote=quote,
                    source="ocr" if page.via_ocr else "pdf_text",
                )
                if MULTIPLE.search(value) or (
                    field == "part_number"
                    and (not MPN.fullmatch(value) or not any(c.isdigit() for c in value))
                ):
                    ambiguous.setdefault(field, evidence)
                elif field == "package" and not PACKAGE.fullmatch(value):
                    ambiguous.setdefault(field, evidence)
                elif len(matches[field]) < 5:
                    matches[field].setdefault(_key(value), evidence)
    return matches, ambiguous


def enrich(result: DatasheetResult, pages: Sequence[ExtractedPage]) -> DatasheetResult:
    matches, ambiguous = _collect(pages)
    findings: list[RegexFinding] = []
    updates = {}
    identity_uncertain = (
        "part_number" in ambiguous or len(matches["part_number"]) > 1
        or (result.vote is not None and result.vote.identity.status == "disputed")
    )
    for field in FIELDS:
        evidence = list(matches[field].values())
        current = getattr(result, field)
        if field in ambiguous:
            evidence.append(ambiguous[field])
        if not evidence:
            continue
        if len(evidence) > 1 or field in ambiguous:
            status = "ambiguous"
        elif current and current.strip():
            status = "matches" if _key(current) == _key(evidence[0].value) else "conflict"
        elif identity_uncertain:
            status = "candidate"
        else:
            status = "filled"
            updates[field] = evidence[0].value
        if field == "part_number" and status == "conflict":
            identity_uncertain = True
        findings.append(RegexFinding(field=field, status=status, evidence=evidence))
    return result.model_copy(update={**updates, "regex_findings": findings})
