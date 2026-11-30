import argparse

from src.price_watch import InfraiClient, InfraiError, PriceWatchRequest, evaluate_price_watch, result_json


def main() -> None:
    parser = argparse.ArgumentParser(description="Review a competitor logistics quote before checkout.")
    parser.add_argument("--sku", required=True)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    request = PriceWatchRequest(args.sku, args.destination, 100.0, f"{args.sku} logistics quote {args.destination}")
    client = InfraiClient()
    search = client.search(request.competitor_query)
    result_item = search.get("results", [{}])[0]
    source_url = result_item.get("url", "https://catalog.example.test")
    client.scrape(source_url)
    collection = f"price-watch-{args.sku}"
    try:
        client.create_collection(collection, 8)
    except InfraiError as error:
        if error.code != "VECTOR_COLLECTION_EXISTS":
            raise
    client.upsert_quote(collection, client.quote_vector(request.competitor_query), {"sku": request.sku, "source_url": source_url})
    result = evaluate_price_watch(request, 94.0, source_url)
    print(result_json(result))


if __name__ == "__main__":
    main()
