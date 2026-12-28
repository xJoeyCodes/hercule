from datetime import datetime
from uuid import UUID

import pytest

from app.tools.registry import execute_tool, list_tools


@pytest.mark.parametrize("name,key,value,expected", [
    ("get_order", "order_id", "ORD-1001", "ORD-1001"),
    ("get_payment", "payment_id", "PAY-2002", "PAY-2002"),
    ("get_inventory", "sku", "DESK", "DESK"),
    ("get_shipment", "shipment_id", "SHP-3005", "SHP-3005"),
    ("get_support_tickets", "order_id", "ORD-1004", "TKT-5004"),
    ("search_system_logs", "order_id", "ORD-1003", "LOG-3000"),
    ("get_refund", "refund_id", "REF-4004", "REF-4004"),
])
def test_lookup(name, key, value, expected):
    args = {key: value}
    result = execute_tool(name, args)
    row = result.output["records"][0]
    assert row["id"] == expected
    assert row["source"] == result.output["source"]
    assert datetime.fromisoformat(row["timestamp"]).tzinfo
    assert UUID(row["evidence_id"])
    again = execute_tool(name, args)
    assert result.call_id != again.call_id
    assert result.output == again.output
    row.clear()
    assert execute_tool(name, args).output == again.output
    missing = execute_tool(name, {key: "UNKNOWN" if key == "sku" else value[:-4] + "9999"})
    assert missing.error is None and missing.output["records"] == []
    assert execute_tool(name, {key: "../evaluations/scenarios.json"}).error
    assert execute_tool(name, {**args, "path": "scenarios.json"}).error


def test_registry():
    definitions = list_tools()
    assert len({tool.name for tool in definitions}) == 7
    for tool in definitions:
        assert tool.description and tool.input_schema["required"]
        assert tool.input_schema["additionalProperties"] is False
    assert execute_tool("read_file", {}).error


def test_log_filters():
    args = {"order_id": "ORD-1001", "service": "dispatch", "contains": "TOKEN"}
    rows = execute_tool("search_system_logs", args).output["records"]
    assert [row["id"] for row in rows] == ["LOG-1001"]
    assert execute_tool("search_system_logs", {**args, "contains": ".*"}).output["records"] == []
