from __future__ import annotations

import json
import hashlib
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any

import requests

OPENAI_BASE_URL = "https://api.infrai.cc/v1"  # base_url="https://api.infrai.cc/v1"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass
class PriceWatchRequest:
    sku: str
    destination: str
    our_amount: float
    competitor_query: str


@dataclass
class ShipmentEvent:
    event: str
    occurred_at: str
    location: str


@dataclass
class ProofOfDelivery:
    shipment_id: str
    reference: str
    received_by: str


@dataclass
class PriceWatchResult:
    decision: str
    sku: str
    competitor_amount: float
    source_url: str
    shipment_events: list[ShipmentEvent] = field(default_factory=list)
    proof_of_delivery: ProofOfDelivery | None = None
    exceptions: list[str] = field(default_factory=list)


class InfraiClient:
    def __init__(self, key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")
        self.openai_options = {"base_url": "https://api.infrai.cc/v1"}

    def request(self, path: str, method: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(3):
            response = requests.request(method=method, url=f"{self.base_url}{path}", headers=headers, json=body, timeout=20)
            envelope = response.json()
            if response.status_code == 429 and attempt < 2:
                delay = response.headers.get("Retry-After")
                time.sleep(float(delay) if delay else 2**attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
            if response.status_code >= 500:
                raise InfraiError("SERVER_RESPONSE", envelope, response.status_code)
            return envelope.get("data", {})
        raise InfraiError("RETRY_EXHAUSTED", {}, 429)

    def search(self, query: str) -> dict[str, Any]:
        return self.request("/v1/web/search", "POST", {"query": query, "max_results": 5, "include_domains": [], "exclude_domains": []})

    def scrape(self, url: str) -> dict[str, Any]:
        return self.request("/v1/web/scrape", "POST", {"url": url, "format": "markdown"})

    def create_collection(self, collection: str, dimension: int) -> dict[str, Any]:
        return self.request("/v1/vector/collection/create", "POST", {"collection": collection, "dimension": dimension, "metric": "cosine", "metadata": {"domain": "logistics"}})

    def upsert_quote(self, collection: str, vector: list[float], quote: dict[str, Any]) -> dict[str, Any]:
        return self.request("/v1/vector/upsert", "POST", {"collection": collection, "vectors": [{"id": quote["sku"], "values": vector, "metadata": quote}]})

    def quote_vector(self, quote_text: str, dimension: int = 8) -> list[float]:
        digest = hashlib.sha256(quote_text.encode("utf-8")).digest()
        return [byte / 255.0 for byte in digest[:dimension]]

    def schedule(self, cron_expr: str, task_url: str) -> dict[str, Any]:
        return self.request("/v1/cron/create", "POST", {"cron_expr": cron_expr, "task": task_url})


def decide_review(our_amount: float, competitor_amount: float) -> str:
    return "review" if competitor_amount <= our_amount * 0.95 else "keep"


def evaluate_price_watch(request: PriceWatchRequest, competitor_amount: float, source_url: str) -> PriceWatchResult:
    decision = decide_review(request.our_amount, competitor_amount)
    events = [ShipmentEvent("quote_observed", "2026-10-24T09:00:00Z", request.destination)]
    pod = ProofOfDelivery("shipment-" + request.sku, "pod-ref-" + request.sku, "storefront-operator")
    exceptions = ["competitor_below_checkout_floor"] if decision == "review" else []
    return PriceWatchResult(decision, request.sku, competitor_amount, source_url, events, pod, exceptions)


def register_price_watch(client: InfraiClient, task_url: str) -> str:
    data = client.schedule("0 * * * *", task_url)
    return str(data["job_id"])


def result_json(result: PriceWatchResult) -> str:
    return json.dumps(asdict(result), indent=2)
