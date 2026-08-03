import pytest
import pandas as pd

@pytest.fixture
def sample_orders_df():
    """Return a small orders DataFrame for testing."""
    data = {
        "order_id": ["O1", "O2", "O3", "O4"],
        "customer_id": ["C1", "C1", "C2", "C3"],
        "product_id": ["P1", "P2", "P1", "P3"],
        "order_date": ["2025-01-01", "2025-01-05", "2025-01-10", "2025-01-15"],
        "quantity": [2, 1, 5, 3],
        "discount": [0.0, 0.1, None, 0.05],
        "shipping_cost": [5.0, 6.0, 7.0, 8.0],
        "payment_type": ["credit_card", "paypal", "cash", "debit_card"],
        "shipping_carrier": ["fedex", "ups", "dhl", "usps"],
        "shipping_speed": ["standard", "express", "standard", "overnight"],
    }
    return pd.DataFrame(data)

@pytest.fixture
def sample_customers_df():
    data = {
        "customer_id": ["C1", "C2", "C3"],
        "first_name": ["John", "Jane", "Bob"],
        "last_name": ["Doe", "Smith", "Brown"],
        "email": ["john@example.com", "jane@example.com", "bob@example.com"],
        "country": ["USA", "UK", "Canada"],
        "signup_date": ["2024-01-01", "2024-02-01", "2024-03-01"],
    }
    return pd.DataFrame(data)

@pytest.fixture
def sample_products_df():
    data = {
        "product_id": ["P1", "P2", "P3"],
        "product_name": ["Widget", "Gadget", "Doohickey"],
        "category": ["A", "B", "A"],
        "price": [10.0, 20.0, 30.0],
        "stock_quantity": [100, 50, 30],
    }
    return pd.DataFrame(data)

@pytest.fixture
def sample_api_response():
    """Simulate a JSON response from an API."""
    return {
        "data": {
            "items": [
                {"id": 1, "name": "item1"},
                {"id": 2, "name": "item2"},
            ]
        },
        "next_page": None
    }