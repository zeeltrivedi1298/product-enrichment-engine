import types
import json


from scraper import Engine, Config, Product


class DummyBrowserMulti:
    def __init__(self, headless=True):
        pass

    def fetch_json(self, url: str):
        # Return multiple products to test filtering and classification
        return [
            {
                "title": "Blue Backpack",
                "price": 45.0,
                "category": "bags",
                "rating": {"rate": 4.0, "count": 10},
                "image": "http://example.com/bp.jpg",
            },
            {
                "title": "Red Hat",
                "price": 250.0,
                "category": "hats",
                "rating": {"rate": 3.5, "count": 5},
                "image": "http://example.com/hat.jpg",
            },
        ]

    def close(self):
        pass


def test_get_products_query_filters(monkeypatch):
    """Engine.get_products should filter by the provided query (case-insensitive)."""
    monkeypatch.setattr(scraper, "BrowserManage", DummyBrowserMulti)

    config = Config()
    config.OPENAI_API_KEY = "fake"

    engine = Engine(config=config, query="backpack")
    products = engine.get_products()

    assert len(products) == 1
    assert "Backpack" in products[0].title


def test_get_products_returns_product_dataclass(monkeypatch):
    """Ensure get_products converts raw JSON into `Product` dataclass instances."""
    monkeypatch.setattr(scraper, "BrowserManage", DummyBrowserMulti)

    config = Config()
    config.OPENAI_API_KEY = "fake"

    engine = Engine(config=config, query=None)
    products = engine.get_products()

    assert all(isinstance(p, Product) for p in products)
    assert products[0].price == 45.0
    assert products[1].price == 250.0


def test_rule_based_enrich_outputs_expected_tags(monkeypatch, capsys):
    """rule_based_enrich should classify products into Budget/Mid-range/Premium."""
    monkeypatch.setattr(scraper, "BrowserManage", DummyBrowserMulti)

    config = Config()
    config.OPENAI_API_KEY = "fake"

    engine = Engine(config=config, query=None)
    engine.rule_based_enrich()

    captured = capsys.readouterr()
    out = captured.out
    assert "Budget" in out or "Mid-range" in out or "Premium" in out
