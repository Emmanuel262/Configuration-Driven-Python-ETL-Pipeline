# test_validators.py
import pytest
import pandas as pd
from etl_pipeline.validators import (
    AllowedValuesRule, CompositeValidator, ConditionalNotNullRule, DateOrderRule,
    NonNegativeRule, NotNullRule, RangeRule, UniqueRule,
)

def test_not_null_rule():
    df = pd.DataFrame({"a": [1, None, 3]})
    rule = NotNullRule(["a"])
    errors = rule.validate(df)
    assert len(errors) == 1
    assert "null values" in errors[0]

def test_non_negative_rule():
    df = pd.DataFrame({"price": [10, -1, 5]})
    rule = NonNegativeRule(["price"])
    errors = rule.validate(df)
    assert len(errors) == 1
    assert "negative" in errors[0]

def test_composite_validator_passes(sample_orders_df):
    rules = [
        NotNullRule(["order_id"]),
        NonNegativeRule(["quantity"]),
    ]
    validator = CompositeValidator(rules)
    # Should not raise
    assert validator.validate(sample_orders_df) is True

def test_composite_validator_fails(sample_orders_df):
    # Introduce a negative quantity
    df = sample_orders_df.copy()
    df.loc[0, "quantity"] = -1
    rules = [NotNullRule(["order_id"]), NonNegativeRule(["quantity"])]
    validator = CompositeValidator(rules)
    with pytest.raises(ValueError) as exc:
        validator.validate(df)
    assert "negative" in str(exc.value)


@pytest.mark.parametrize("rule,frame", [
    (AllowedValuesRule("status", ["ok"]), pd.DataFrame({"status": ["bad"]})),
    (ConditionalNotNullRule("email", "status", ["anonymous"]), pd.DataFrame({"email": [None], "status": ["active"]})),
    (DateOrderRule("start", "end"), pd.DataFrame({"start": ["2025-02-01"], "end": ["2025-01-01"]})),
    (RangeRule("score", 0, 10), pd.DataFrame({"score": [11]})),
    (UniqueRule(["id"]), pd.DataFrame({"id": [1, 1]})),
])
def test_validation_rules_detect_bad_data(rule, frame):
    assert rule.validate(frame)


def test_rules_fail_when_required_columns_are_missing():
    assert "missing" in NotNullRule(["id"]).validate(pd.DataFrame({"other": [1]}))[0]
    assert "missing" in UniqueRule(["id"]).validate(pd.DataFrame({"other": [1]}))[0]
