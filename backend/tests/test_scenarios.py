import json
from pathlib import Path

import pytest

from app.tools.registry import execute_tool

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "evaluations/scenarios.json").read_text())


def fetch(name, **args):
    result = execute_tool(name, args)
    assert result.error is None
    return result.output["records"]


@pytest.mark.parametrize("order_id", CASES)
def test_investigation_path(order_id, monkeypatch):
    original_read = Path.read_text

    def read_records(path, *args, **kwargs):
        assert path == ROOT / "fixtures/records.json"
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_records)
    order, = fetch("get_order", order_id=order_id)
    payment, = fetch("get_payment", payment_id=order["payment_id"])
    inventory, = fetch("get_inventory", sku=order["sku"])
    tickets = fetch("get_support_tickets", order_id=order_id)
    logs = fetch("search_system_logs", order_id=order_id)
    assert payment["order_id"] == order_id
    assert payment["amount_cents"] == order["amount_cents"]
    assert payment["currency"] == order["currency"]
    assert {t["status"] for t in tickets} == {"open", "closed"}
    assert all(t["order_id"] == order_id for t in tickets)
    assert all(event["payment_id"] == payment["id"] and event["order_id"] == order_id
               and event["sku"] == inventory["id"] and event["shipment_id"] == order["shipment_id"]
               and event["refund_id"] == payment["refund_id"] for event in logs)
    case = CASES[order_id]
    assert set(case["events"]) < {event["id"] for event in logs}
    assert all(case["cause"] is None or case["cause"] not in str(row) for row in logs)

    if order["shipment_id"]:
        shipment, = fetch("get_shipment", shipment_id=order["shipment_id"])
        assert shipment["order_id"] == order_id
    if order_id == "ORD-1001":
        assert payment["status"] == "captured" and shipment["status"] == "label_created"
    elif order_id == "ORD-1002":
        assert payment["status"] == "captured" and order["status"] == "awaiting_payment"
    elif order_id == "ORD-1003":
        assert inventory["on_hand"] == 0 < inventory["storefront_available"]
    elif order_id == "ORD-1004":
        refund, = fetch("get_refund", refund_id=payment["refund_id"])
        assert refund["payment_id"] == payment["id"] and refund["order_id"] == order_id
        assert refund["status"] == "failed"
    else:
        assert case["cause"] is None and shipment["status"] == "in_transit"


def test_record_integrity():
    rows = json.loads((ROOT / "fixtures/records.json").read_text())
    assert len(rows) == len({row["id"] for row in rows})
    assert all("cause" not in row for row in rows)
    assert {row["source"] for row in rows} == {
        "orders", "payments", "inventory", "shipping", "support", "logs"
    }
