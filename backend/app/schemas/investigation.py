from typing import Literal
from uuid import UUID, uuid4
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, JsonValue, PositiveInt

Status = Literal["pending", "investigating", "verifying", "completed", "inconclusive", "failed"]
HypothesisStatus = Literal["proposed", "supported", "contradicted", "unresolved"]


def now() -> datetime:
    return datetime.now(timezone.utc)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1)


class InvestigationRequest(Contract):
    query: str = Field(max_length=2000)


class InvestigationEvent(Contract):
    kind: str = "progress"
    investigation_id: UUID
    status: Status
    message: str
    timestamp: datetime = Field(default_factory=now)


class Evidence(Contract, frozen=True):
    record_id: str = "unknown"
    tool: str = "unknown"
    timestamp: datetime | None = None
    id: UUID = Field(default_factory=uuid4)
    source: str
    call_id: UUID
    observation: str
    collected_at: datetime = Field(default_factory=now)


class Hypothesis(Contract):
    claim: str
    status: HypothesisStatus = "proposed"
    evidence_ids: list[UUID] = Field(default_factory=list)


class ToolDefinition(Contract):
    name: str
    description: str
    input_schema: dict[str, JsonValue]


class ToolResult(Contract):
    call_id: UUID = Field(default_factory=uuid4)
    name: str
    arguments: dict[str, JsonValue]
    output: JsonValue = None
    error: str | None = None


class InvestigationReport(Contract):
    outcome: Literal["completed", "inconclusive", "failed"] = "inconclusive"
    root_cause: Hypothesis | None = None
    findings: list[Evidence] = Field(default_factory=list)
    rejected: list[Hypothesis] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    summary: str
    evidence_ids: list[UUID]
    actions: list[str]


class ExecutionBudget(Contract):
    max_model_calls: PositiveInt = 16
    max_tool_calls: PositiveInt
    max_seconds: PositiveInt


class InvestigationState(InvestigationRequest):
    investigation_id: UUID = Field(default_factory=uuid4)
    status: Status = "pending"
    identifiers: set[str] = Field(default_factory=set)
    remaining_tools: int = Field(default=0, ge=0)
    remaining_models: int = Field(default=0, ge=0)
    remaining_seconds: float = Field(default=0, ge=0)
    events: list[InvestigationEvent] = Field(default_factory=list)
    objective: str | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    tool_history: list[ToolResult] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    budget: ExecutionBudget
    final_report: InvestigationReport | None = None

