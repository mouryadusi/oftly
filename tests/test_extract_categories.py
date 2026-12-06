"""Automatic category from a product name or link slug (no manual category step). Pure text logic: no web stack needed."""
import pytest

from app import extract

CASES = [
    ("Nike Air Force 1 Sneakers", "shoes"), ("Levi's Denim Jacket", "jackets"), ("Oxford Button-Down Shirt", "shirts"), ("501 Original Jeans", "jeans_shorts"),
    ("Leather Handbag", "bags"), ("Classic Watch", "watches"), ("Chelsea Boots", "shoes"), ("Slim Chino Trousers", "pants"), ("Wool Overcoat", "coats"),
    ("Silk Tie", "accessories"), ("Linen Blazer", "jackets"), ("Crew Neck Sweater", "tops_blouses"), ("Aviator Sunglasses", "sunglasses"),
    ("Leather Belt", "belts"), ("Floral Maxi Dress", "dresses"), ("Puffer Jacket", "jackets"), ("Merino Wool Scarf", "accessories"),
    ("Tie-dye T-shirt", "tshirts"), ("Cap-toe Oxford Shoes", "shoes"), ("Trench Coat", "coats"),
]


@pytest.mark.parametrize("name,cat", CASES)
def test_category_comes_from_the_product_name(name, cat):
    assert extract.find_category(name)[0] == cat


def test_unknown_products_get_no_guess():
    for name in ("Gift card", "The Everything Collection", ""):
        assert extract.find_category(name) == (None, None)
