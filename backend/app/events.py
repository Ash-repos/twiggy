import asyncio
import json
from collections import defaultdict
from typing import Any

from app.models import Order


class OrderEventBroker:
    """In-memory pub/sub broker for pushing live order status updates via SSE."""

    def __init__(self) -> None:
        self._user_queues: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._order_queues: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)

    def subscribe_user(self, user_id: str) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._user_queues[user_id].add(q)
        return q

    def unsubscribe_user(self, user_id: str, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._user_queues[user_id].discard(q)
        if not self._user_queues[user_id]:
            self._user_queues.pop(user_id, None)

    def subscribe_order(self, order_id: str) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._order_queues[order_id].add(q)
        return q

    def unsubscribe_order(self, order_id: str, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._order_queues[order_id].discard(q)
        if not self._order_queues[order_id]:
            self._order_queues.pop(order_id, None)

    def publish(self, user_id: str, order_payload: dict[str, Any]) -> None:
        order_id = order_payload["id"]
        event = {"type": "order_status", "order": order_payload}
        for q in list(self._user_queues.get(user_id, ())):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass
        for q in list(self._order_queues.get(order_id, ())):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass


broker = OrderEventBroker()


def serialize_order(order: Order) -> dict[str, Any]:
    return {
        "id": order.id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": order.restaurant_name,
        "status": order.status,
        "delivery_address": order.delivery_address,
        "items": order.items,
        "subtotal": order.subtotal,
        "taxes": order.taxes,
        "delivery_fee": order.delivery_fee,
        "total_amount": order.total_amount,
        "eta_minutes": order.eta_minutes,
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
        "status_history": order.status_history or [],
    }


def format_sse(event_name: str, data: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
