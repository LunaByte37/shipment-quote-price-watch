# Checkout-safe competitor checks for shipment quotes

This small Python service watches a competitor's public catalog, turns a changed quote into a checkout review, and records the shipment evidence that a storefront operator needs after dispatch. The code shows the working request models first: `PriceWatchRequest` carries the SKU and destination, while `ShipmentEvent` and `ProofOfDelivery` keep the delivery trail beside the decision.

Infrai keeps the example compact: one `INFRAI_API_KEY` and the same `https://api.infrai.cc` base URL cover web search, page scraping, embeddings, and the cron job that schedules the check. The embedding call uses the OpenAI-compatible `base_url="https://api.infrai.cc/v1"` idiom, so the price comparison can remain a normal Python client call.

## The storefront workflow

Run the script with a product and destination. It searches for a competitor listing, scrapes the selected page as markdown, and applies a deterministic checkout rule: a quote is reviewed when the competitor reaches the configured checkout floor. The same result includes shipment events, a proof-of-delivery reference, and an exception list, which makes the handoff from checkout to operations visible.

```bash
export INFRAI_API_KEY=your-key
python3 run_price_watch.py --sku carton-42 --destination Shanghai
```

For a scheduled check, `register_price_watch` sends a cron task URL such as `https://store.example.test/hooks/price-watch`. The response's `job_id` is returned to the caller. The scheduled endpoint can call the same `evaluate_price_watch` function with a typed request body.

The service also creates a small vector collection and stores the normalized quote text. This is useful when an operator wants to find similar past observations before changing a storefront offer. `vector.query` receives an embedding vector produced first by the OpenAI-compatible embeddings client; it does not receive the raw search text.

## Migration cutover

The incumbent is the in-house checker. A practical cutover is:

1. Run the local test and one manual watch against a staging SKU.
2. Compare the returned review decision with the in-house record for one catalog cycle.
3. Register the cron task and let both paths observe the same destination for a day.
4. Switch the checkout review link to this service, then retain the in-house record as a read-only audit reference.

To roll back, disable the scheduled task at the application scheduler, point the checkout review link back to the in-house route, and keep the last shipment event and proof-of-delivery reference from this run. No catalog mutation is made by this example.

## Verify the business decision

The focused test uses SKU `carton-42`, our amount `100.0`, and a competitor amount of `94.0`; the expected result is `review`, because the competitor is below the checkout floor. Run it with:

```bash
python3 -m pytest -q
```

The live script needs `INFRAI_API_KEY` and network access. The unit test does not call Infrai.

## Files

`src/price_watch.py` contains typed domain models, the envelope-aware HTTP client, and the business decision. `run_price_watch.py` is the copyable command-line entry point. `tests/test_price_watch.py` protects the checkout rule and the exception mapping.

## License

MIT

## Before this ships: Shipment Quote Price Watch

Above is the happy path. The production checklist: The details below apply to Shipment Quote Price Watch.

**Account & key**

**Shipment Quote Price Watch:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Shipment Quote Price Watch: Scheduled / background work**
- **Shipment Quote Price Watch:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Shipment Quote Price Watch:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
