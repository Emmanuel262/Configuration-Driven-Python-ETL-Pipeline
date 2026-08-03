import pandas as pd

from etl_pipeline.modeling import MedallionModelBuilder, SchemaContractValidator


def test_schema_contract_validator_enforces_columns_and_types():
    frame = pd.DataFrame(
        {
            "customer_id": ["C1"],
            "registration_date": pd.to_datetime(["2025-01-01"]),
        }
    )
    validator = SchemaContractValidator(
        {"customer_id": "string", "registration_date": "datetime"}
    )
    validated = validator.enforce(frame)
    assert validated.equals(frame)


def test_medallion_model_builder_creates_star_schema_tables(tmp_path):
    customers = pd.DataFrame(
        {
            "customer_id": ["C1", "C2"],
            "first_name": ["Ada", "Grace"],
            "email": ["ada@example.com", "grace@example.com"],
            "country": ["US", "UK"],
        }
    )
    products = pd.DataFrame(
        {
            "product_id": ["P1", "P2"],
            "product_name": ["Widget", "Gadget"],
            "category": ["A", "B"],
        }
    )
    orders = pd.DataFrame(
        {
            "order_id": ["O1", "O2"],
            "customer_id": ["C1", "C2"],
            "order_date": ["2025-01-01", "2025-01-02"],
            "order_status": ["shipped", "delivered"],
        }
    )
    order_items = pd.DataFrame(
        {
            "order_id": ["O1", "O2"],
            "product_id": ["P1", "P2"],
            "quantity": [2, 1],
            "selling_price": [10.0, 20.0],
        }
    )

    builder = MedallionModelBuilder(tmp_path)
    tables = builder.build_gold_tables(customers, products, orders, order_items)

    assert "dim_customer" in tables
    assert "dim_product" in tables
    assert "fact_order_item" in tables
    assert tables["fact_order_item"]["customer_sk"].notna().all()
    assert tables["fact_order_item"]["product_sk"].notna().all()
