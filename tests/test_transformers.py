import pandas as pd
import pytest
from etl_pipeline.transformers import (
    BucketingBinningTransformer, ColumnRenamer, ConditionalTransformation,
    CustomerMetricAggregator, DataFrameJoiner, DataMaskingTransformer, DateParser,
    DateRangeFilter, DuplicateRemover, DynamicColumnStandardiser, NullHandler,
    NumericScaler, PaymentMethodAggregator, PipelineTransformer, PivotTransformer,
    ProductMetricAggregator, QueryFilter, RegionalAggregator, RowExclusionFilter,
    SchemaEvolutionTransformer, ShippingPerformanceAggregator, StringCleaner,
    TimeSeriesAggregator, TypeCaster, UnpivotTransformer, WindowFunctionTransformer,
)

def test_type_caster(sample_orders_df):
    transformer = TypeCaster({"quantity": int, "discount": float})
    df = transformer.transform(sample_orders_df)
    assert df["quantity"].dtype == int
    assert df["discount"].dtype == float
    # also check that conversion didn't change length
    assert len(df) == len(sample_orders_df)


def test_type_caster_handles_nullable_integer_and_boolean():
    source = pd.DataFrame({"count": ["1", None], "active": ["yes", "false"]})
    result = TypeCaster({"count": int, "active": bool}).transform(source)
    assert str(result["count"].dtype) == "Int64"
    assert result["active"].tolist() == [True, False]
    assert source["count"].iloc[0] == "1" and pd.isna(source["count"].iloc[1])


def test_type_caster_rejects_ambiguous_boolean():
    with pytest.raises(ValueError, match="cannot be cast"):
        TypeCaster({"active": bool}).transform(pd.DataFrame({"active": ["maybe"]}))


def test_null_handler():
    df = pd.DataFrame({"a": [1, None, 3], "b": [None, 5, 6]})
    transformer = NullHandler(fill_value=0, drop_subset=["a"])
    result = transformer.transform(df)
    assert result["a"].isnull().sum() == 0
    assert result["b"].isnull().sum() == 0  # filled
    assert result["b"].iloc[0] == 0


def test_duplicate_remover():
    df = pd.DataFrame({"id": [1, 1, 2, 3], "value": [10, 20, 30, 40]})
    transformer = DuplicateRemover(subset=["id"], keep="first")
    result = transformer.transform(df)
    assert len(result) == 3
    assert result["id"].tolist() == [1, 2, 3]

def test_customer_aggregator(sample_orders_df):
    # We need to add revenue column or compute
    df = sample_orders_df.copy()
    # Simulate revenue: quantity * 10
    df["revenue"] = df["quantity"] * 10
    transformer = CustomerMetricAggregator(
        revenue_col="revenue",
        date_col="order_date",
        customer_id_col="customer_id"
    )
    result = transformer.transform(df)
    # Expect one row per customer (C1, C2, C3)
    assert len(result) == 3
    # Check C1 has two orders
    c1 = result[result["customer_id"] == "C1"].iloc[0]
    assert c1["num_orders"] == 2
    assert c1["total_revenue"] == (2*10 + 1*10)


def test_time_series_aggregator(sample_orders_df):
    df = sample_orders_df.copy()
    df["revenue"] = df["quantity"] * 10
    transformer = TimeSeriesAggregator(
        date_col="order_date",
        freq="M",
        group_cols=[],
        agg_cols={"revenue": "sum", "order_id": "count"}
    )
    result = transformer.transform(df)
    # Should group by month (all January) -> one row
    assert len(result) == 1
    assert result["revenue"].iloc[0] == (2+1+5+3)*10


def test_basic_transformers_do_not_mutate_input():
    source = pd.DataFrame({" User Name ": [" Alice ", None], "date": ["2025-01-01", "bad"], "id": [1, 2]})
    original = source.copy(deep=True)
    standard = DynamicColumnStandardiser().transform(source)
    cleaned = StringCleaner(["user_name"]).transform(standard)
    parsed = DateParser({"date": "%Y-%m-%d"}).transform(cleaned)
    renamed = ColumnRenamer({"id": "user_id"}).transform(parsed)
    assert renamed.columns.tolist() == ["user_name", "date", "user_id"]
    assert cleaned["user_name"].tolist()[0] == "alice"
    assert pd.isna(cleaned["user_name"].iloc[1])
    pd.testing.assert_frame_equal(source, original)


def test_filter_transformers_and_pipeline():
    source = pd.DataFrame({"id": [1, 2, 3], "date": ["2025-01-01", "2025-02-01", "2025-03-01"], "value": [1, 5, 10]})
    pipeline = PipelineTransformer([
        QueryFilter("value >= 5"),
        DateRangeFilter("date", "2025-02-01", "2025-03-01"),
        RowExclusionFilter("id", [99]),
    ])
    assert pipeline.transform(source)["id"].tolist() == [2]
    assert not pd.api.types.is_datetime64_any_dtype(source["date"])


def test_business_aggregators():
    source = pd.DataFrame({
        "order_id": ["o1", "o2", "o3"], "customer_id": ["c1", "c1", "c2"],
        "product_id": ["p1", "p1", "p2"], "quantity": [2, 1, 3],
        "selling_price": [10.0, 10.0, 5.0], "cost_price": [4.0, 4.0, 2.0],
        "region": ["n", "n", "s"], "payment": ["card", "card", "cash"],
        "status": ["success", "failed", "success"], "carrier": ["x", "x", "y"],
        "shipping_cost": [2.0, 3.0, 4.0], "order_date": ["2025-01-01"] * 3,
        "delivery_date": ["2025-01-03", "2025-01-04", "2025-01-02"],
        "revenue": [20.0, 10.0, 15.0],
    })
    product = ProductMetricAggregator(cost_price_col="cost_price").transform(source)
    region = RegionalAggregator(["region"], quantity_col="quantity").transform(source)
    payment = PaymentMethodAggregator("payment", "status").transform(source)
    shipping = ShippingPerformanceAggregator().transform(source)
    assert product.loc[product.product_id == "p1", "total_profit"].iloc[0] == 18
    assert region["total_revenue"].sum() == 45
    assert payment.loc[payment.payment == "card", "success_rate"].iloc[0] == 50
    assert shipping.loc[shipping.carrier == "x", "avg_delivery_days"].iloc[0] == 2.5


def test_duplicate_and_null_handlers_copy_data():
    source = pd.DataFrame({"id": [1, 1, None], "value": [None, 2, 3]})
    result = DuplicateRemover(["id"]).transform(NullHandler(0, ["id"]).transform(source))
    assert len(result) == 1
    assert pd.isna(source.loc[0, "value"])


def test_string_cleaner_normalizes_internal_whitespace():
    result = StringCleaner(["value"]).transform(pd.DataFrame({"value": [" Credit Card "]}))
    assert result.loc[0, "value"] == "credit_card"


def test_quarantine_rule_filter_rejects_invalid_values():
    from etl_pipeline.quarantine import QuarantineManager
    from etl_pipeline.transformers import QuarantineRuleFilter
    manager = QuarantineManager()
    source = pd.DataFrame({"amount": [10.0, -1.0, None]})
    result = QuarantineRuleFilter(manager, "amount", min_value=0, reject_null=True).transform(source)
    assert result["amount"].tolist() == [10.0]
    assert len(manager.get_quarantine_df()) == 2


def test_bucketing_scaling_and_conditional_transformations():
    source = pd.DataFrame({"id": [1, 2, 3], "amount": [10.0, 50.0, 90.0]})
    bucketed = BucketingBinningTransformer(
        "amount", bins=[0, 30, 70, 100], labels=["low", "mid", "high"]
    ).transform(source)
    assert bucketed["amount_bucket"].astype(str).tolist() == ["low", "mid", "high"]

    scaled = NumericScaler(["amount"], method="minmax").transform(bucketed)
    assert scaled["amount_scaled"].tolist() == [0.0, 0.5, 1.0]

    flagged = ConditionalTransformation(
        "value_tier",
        rules=[
            {"condition": "amount >= 70", "value": "high"},
            {"condition": "amount >= 30 and amount < 70", "value": "medium"},
        ],
        default_value="low",
    ).transform(scaled)
    assert flagged["value_tier"].tolist() == ["low", "medium", "high"]


def test_join_pivot_unpivot_and_window_transformers():
    source = pd.DataFrame(
        {
            "order_id": [1, 2, 3],
            "customer_id": ["c1", "c1", "c2"],
            "month": ["2025-01", "2025-02", "2025-01"],
            "revenue": [10.0, 30.0, 20.0],
        }
    )
    joined = DataFrameJoiner(
        right_records=[{"customer_id": "c1", "segment": "A"}, {"customer_id": "c2", "segment": "B"}],
        left_on="customer_id",
        right_on="customer_id",
    ).transform(source)
    assert joined["segment"].tolist() == ["A", "A", "B"]

    pivoted = PivotTransformer(
        index=["customer_id"], columns="month", values="revenue", aggfunc="sum", fill_value=0
    ).transform(joined)
    assert "2025-01" in pivoted.columns and "2025-02" in pivoted.columns

    unpivoted = UnpivotTransformer(
        id_vars=["customer_id"], value_vars=["2025-01", "2025-02"], var_name="month", value_name="revenue"
    ).transform(pivoted)
    assert set(unpivoted["month"]) == {"2025-01", "2025-02"}

    windowed = WindowFunctionTransformer(
        partition_by=["customer_id"],
        order_by="month",
        cumulative_sum_col="revenue",
        cumulative_sum_output_col="running_revenue",
        moving_average_col="revenue",
        moving_average_window=2,
        moving_average_output_col="revenue_ma",
    ).transform(unpivoted.sort_values(["customer_id", "month"]).reset_index(drop=True))
    c1 = windowed[windowed["customer_id"] == "c1"]["running_revenue"].tolist()
    assert c1 == [10.0, 40.0]


def test_masking_and_schema_evolution_transformers():
    source = pd.DataFrame({"email": ["alice@example.com"], "phone": ["1234567890"], "old_col": [1]})
    masked = DataMaskingTransformer(["email"], mode="partial", visible_prefix=2, visible_suffix=4).transform(source)
    assert masked.loc[0, "email"].startswith("al")
    assert masked.loc[0, "email"].endswith(".com")

    hashed = DataMaskingTransformer(["phone"], mode="hash").transform(source)
    assert hashed.loc[0, "phone"] != "1234567890"
    assert len(hashed.loc[0, "phone"]) == 64

    evolved = SchemaEvolutionTransformer(
        rename_map={"old_col": "new_col"},
        add_columns={"country": "unknown"},
        select_columns=["email", "new_col", "country"],
    ).transform(source)
    assert evolved.columns.tolist() == ["email", "new_col", "country"]
    assert evolved.loc[0, "country"] == "unknown"
