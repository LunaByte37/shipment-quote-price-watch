from src.price_watch import PriceWatchRequest, evaluate_price_watch


def test_lower_competitor_quote_requires_checkout_review():
    request = PriceWatchRequest("carton-42", "Shanghai", 100.0, "carton-42 logistics quote Shanghai")
    result = evaluate_price_watch(request, 94.0, "https://catalog.example.test/carton-42")

    assert result.decision == "review"
    assert result.exceptions == ["competitor_below_checkout_floor"]
    assert result.proof_of_delivery is not None
    assert result.shipment_events[0].event == "quote_observed"
