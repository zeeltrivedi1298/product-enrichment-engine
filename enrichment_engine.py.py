"""Simple scraper and enrichment CLI.

Usage examples:
    python scraper.py --mode rule --query backpack
    python scraper.py --mode ai --query backpack

This module fetches product JSON, optionally filters by a query,
and enriches results either with rule-based logic or via the OpenAI API.
"""

import json
import time
import os
from dataclasses import dataclass, asdict
from typing import List, Optional
import argparse
import sys

from dotenv import load_dotenv

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from openai import OpenAI

load_dotenv()

class Config:
    """Configuration holder (reads from environment / .env)."""

    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

@dataclass
class Product:
    """Dataclass representing a single product and enrichment fields."""
    title: str
    price: float
    category: str
    rating: dict
    url: str
    tag: str = None
    sentiment: str = None

class BrowserManage:
    """Manage a Selenium Chrome browser instance for fetching JSON pages."""

    def __init__(self, headless: bool = True):
        options = Options()
        if headless:
            options.add_argument("--headless=new")
        self.driver = webdriver.Chrome(options=options)

    def fetch_json(self, url: str) -> Optional[dict]:
        """Load a URL and parse the page body as JSON.

        Returns parsed JSON on success, otherwise `None` and prints an error.
        """
        try:
            self.driver.get(url)
            body = self.driver.execute_script("return document.body.innerText")
            return json.loads(body)
        except Exception as e:
            print(f"Error fetching JSON from {url}: {e}")
            return None

    def close(self):
        """Quit the webdriver and clean up resources."""
        self.driver.quit()


class Enhancer:
    """Simple rule-based enrichment utilities."""

    def classify(self, product: Product) -> str:
        if product.price < 50:
            return "Budget"
        elif 50 <= product.price < 200:
            return "Mid-range"
        else:
            return "Premium"
    
    def enrich(self, products: List[Product]) -> List[Product]:
        """Apply rule-based classification to a list of products."""
        for product in products:
            product.tag = self.classify(product)
        return products


class AIEnhancer:
    def __init__(self, api_key: str):
        """Wrap OpenAI calls to enrich product data using AI."""
        self.client = OpenAI(api_key=api_key)

    def enrich(self, products: List[Product]) -> List[Product]:
        """Enrich each product with AI-derived `tag` and `sentiment`."""
        for product in products:
            product.tag = self._categorize(product.title)
            product.sentiment = self._sentiment(product.rating)
        return products
    
    def _categorize(self, title: str) -> str:
        prompt = f"""
        Classify this product into one category: 
        [budget, mid-range, premium]
        Product title: {title}
        Only return the category without any explanation.
        """
        # Ask the OpenAI model to return a single category token.
        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        return response.choices[0].message.content.strip()
    
    def _sentiment(self, rating: float) -> str:
        prompt = f"""
        Given rating {rating['rate']} (out of 5), and count of {rating['count']} reviews,
        classify sentiment as: [Positive, Neutral, Negative]
        Only return the sentiment without any explanation.
        """

        # Ask the model to classify sentiment from the rating data.
        response = self.client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        return response.choices[0].message.content.strip()


class Engine:
    def __init__(self, config: Config, query=None):
        """Coordinate fetching and enrichment workflows.

        `config` provides API keys; `query` optionally filters product titles.
        """
        self.browser = BrowserManage()
        self.enhancer = Enhancer()
        self.ai_enhancer = AIEnhancer(api_key=config.OPENAI_API_KEY)
        self.query = query
    
    def get_products(self):
        # Fetch raw product JSON from the fake store API
        data = self.browser.fetch_json("https://fakestoreapi.com/products")
        products = []
        if self.query:
            # Filter server results by `query` if provided (case-insensitive)
            data = [item for item in data if self.query.lower() in item.get("title", "").lower()]
        for item in data:
            product = Product(
                title=item.get("title"),
                price=item.get("price"),
                category=item.get("category"),
                rating=item.get("rating", {}),
                url=item.get("image")
            )
            products.append(product)
        self.browser.close()
        if not products:
            sys.exit("No products found with the given query.")
        return products
    
    def rule_based_enrich(self):
        """Fetch products and print rule-based enriched JSON to stdout."""
        products = self.get_products()
        enriched_products = self.enhancer.enrich(products)
        print(json.dumps([asdict(p) for p in enriched_products], indent=4))
    
    def ai_enrich(self):
        """Fetch products and print AI-enriched JSON to stdout.

        Relies on `OPENAI_API_KEY` from the provided `Config`.
        """
        products = self.get_products()
        enriched_products = self.ai_enhancer.enrich(products)
        print(json.dumps([asdict(p) for p in enriched_products], indent=4))

if __name__ == "__main__":
    # CLI entrypoint: parse args and dispatch to Engine methods
    parser = argparse.ArgumentParser(description="Scrape and enrich product data.")
    parser.add_argument("--query", type=str, default=None, help="Filter products by title keyword")
    parser.add_argument("--mode", type=str, choices=["rule", "ai"], default="rule", help="Enrichment mode: rule or ai")
    args = parser.parse_args()

    config = Config()
    engine = Engine(config, query=args.query)
    if args.mode == "rule":
        print("running rule-based enrichment.")
        engine.rule_based_enrich()
    else:
        print("running AI-based enrichment.")
        engine.ai_enrich()

