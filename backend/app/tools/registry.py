import json
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated
from uuid import NAMESPACE_URL, uuid5

from pydantic import Field, JsonValue, ValidationError

from app.schemas.investigation import Contract, ToolDefinition, ToolResult

_DATA = Path(__file__).resolve().parents[2] / "fixtures" / "records.json"
OrderId = Annotated[str, Field(pattern=r"^ORD-[0-9]{4}$")]


class OrderQuery(Contract):
    order_id: OrderId


class PaymentQuery(Contract):
    payment_id: str = Field(pattern=r"^PAY-[0-9]{4}$")


class InventoryQuery(Contract):
    sku: str = Field(pattern=r"^[A-Z][A-Z0-9-]{0,31}$")


class ShipmentQuery(Contract):
    shipment_id: str = Field(pattern=r"^SHP-[0-9]{4}$")


class RefundQuery(Contract):
    refund_id: str = Field(pattern=r"^REF-[0-9]{4}$")


class LogQuery(OrderQuery):
    service: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    contains: str | None = Field(default=None, max_length=120)


@dataclass(frozen=True)
class Lookup:
    source: str
    parameters: type[Contract]
    description: str
    record_key: str | None = None


_REGISTRY = {
    "get_order": Lookup("orders", OrderQuery, "Retrieve an order and its payment, SKU and shipment links.", "order_id"),
    "get_payment": Lookup("payments", PaymentQuery, "Look up a charge and any linked refund by payment ID.", "payment_id"),
    "get_inventory": Lookup("inventory", InventoryQuery, "Compare warehouse and storefront quantities for a SKU.", "sku"),
    "get_shipment": Lookup("shipping", ShipmentQuery, "Retrieve the latest recorded carrier status by shipment ID.", "shipment_id"),
    "get_support_tickets": Lookup("support", OrderQuery, "List open and closed tickets for an order."),
    "search_system_logs": Lookup("logs", LogQuery, "Find order events by optional service and case-insensitive message substring."),
    "get_refund": Lookup("payments", RefundQuery, "Retrieve a refund transaction and its original payment link.", "refund_id"),
}


def list_tools() -> list[ToolDefinition]:
    return [
        ToolDefinition(name=name, description=tool.description, input_schema=tool.parameters.model_json_schema())
        for name, tool in _REGISTRY.items()
    ]


def execute_tool(name: str, arguments: dict[str, JsonValue]) -> ToolResult:
    tool = _REGISTRY.get(name)
    if tool is None:
        return ToolResult(name=name, arguments=arguments, error="Unknown tool")

    try:
        query = tool.parameters.model_validate(arguments)
    except ValidationError as exc:
        return ToolResult(name=name, arguments=arguments, error=str(exc))

    filters = query.model_dump(exclude_none=True)
    if isinstance(query, LogQuery):
        substring = filters.pop("contains", "").casefold()
    else:
        substring = ""
        if tool.record_key:
            filters = {"id": filters[tool.record_key]}

    records = []
    for row in json.loads(_DATA.read_text(encoding="utf-8")):
        if row["source"] != tool.source:
            continue
        if any(row.get(key) != value for key, value in filters.items()):
            continue
        if substring and substring not in row["message"].casefold():
            continue
        evidence_id = uuid5(NAMESPACE_URL, f"urn:hercule:{tool.source}:{row['id']}")
        records.append({**row, "evidence_id": str(evidence_id)})

    return ToolResult(
        name=name,
        arguments=query.model_dump(exclude_none=True),
        output={"source": tool.source, "records": sorted(records, key=lambda row: row["timestamp"])},
    )

