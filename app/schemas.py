from typing import Any, Literal

from pydantic import BaseModel, Field


class Pin(BaseModel):
    number: int | None = None
    name: str | None = None
    description: str | None = None


class DatasheetExtraction(BaseModel):
    part_number: str | None = None
    manufacturer: str | None = None
    name: str | None = None
    description: str | None = None
    component_type: str | None = None
    package: str | None = None
    pins: list[Pin] = Field(default_factory=list)
    electrical_parameters: dict[str, Any] = Field(default_factory=dict)
    absolute_maximum_ratings: dict[str, Any] = Field(default_factory=dict)
    operating_conditions: dict[str, Any] = Field(default_factory=dict)
    applications: list[str] = Field(default_factory=list)
    source_pages: list[int] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)


class FieldVote(BaseModel):
    status: Literal["confirmed", "disputed", "insufficient_data"]
    agreeing_models: int
    eligible_models: int


class VoteMetadata(BaseModel):
    total_models: int
    required_votes: int
    selected_model: str
    unavailable_models: list[str]
    identity: FieldVote
    pinout: FieldVote


class RegexEvidence(BaseModel):
    value: str
    page: int
    quote: str
    source: Literal["pdf_text", "ocr"]


class RegexFinding(BaseModel):
    field: Literal["part_number", "manufacturer", "package"]
    status: Literal["filled", "matches", "conflict", "ambiguous", "candidate"]
    evidence: list[RegexEvidence]


class DatasheetResult(DatasheetExtraction):
    vote: VoteMetadata | None = None
    regex_findings: list[RegexFinding] = Field(default_factory=list)
