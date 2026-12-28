import pytest
from pydantic import ValidationError

from app.schemas.investigation import InvestigationState, Hypothesis, InvestigationRequest


def test_state():
    state = InvestigationState(query="Where is my order?", budget={"max_tool_calls": 5, "max_seconds": 30})
    assert state.status == "pending"
    assert InvestigationState.model_validate_json(state.model_dump_json()) == state


def test_invalid_inputs():
    with pytest.raises(ValidationError):
        InvestigationRequest(query="   ")
    with pytest.raises(ValidationError):
        Hypothesis(claim="Stock shortage", status="completed")
    with pytest.raises(ValidationError):
        InvestigationState(query="Check", budget={"max_tool_calls": 0, "max_seconds": 30})
