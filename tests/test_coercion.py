"""Tests for centralized type inference and coercion."""

from __future__ import annotations

import warnings

import pandas as pd
import pytest

from ruleframe import RuleBundle, validate_dataframe
from ruleframe.coercion import (
    apply_numeric_coercion,
    infer_column_types,
)
from ruleframe.exceptions import BundleValidationError, InputSchemaError

# ---------------------------------------------------------------------------
# Type inference from predicates
# ---------------------------------------------------------------------------


class TestInferColumnTypesFromPredicates:
    def test_greater_than_implies_numeric(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Age", "greater_than": 100}}]
        result = infer_column_types(rules, [])
        assert result["Age"] == "numeric"

    def test_less_than_implies_numeric(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Score", "less_than": 0}}]
        result = infer_column_types(rules, [])
        assert result["Score"] == "numeric"

    def test_between_implies_numeric(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Value", "between": [1, 10]}}]
        result = infer_column_types(rules, [])
        assert result["Value"] == "numeric"

    def test_greater_than_column_implies_both_numeric(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "A", "greater_than_column": "B"}}]
        result = infer_column_types(rules, [])
        assert result["A"] == "numeric"
        assert result["B"] == "numeric"

    def test_equals_with_int_implies_numeric(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Status", "equals": 1.2}}]
        result = infer_column_types(rules, [])
        assert result["Status"] == "numeric"

    def test_equals_with_int_implies_integer(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Status", "equals": 1}}]
        result = infer_column_types(rules, [])
        assert result["Status"] == "integer"

    def test_equals_with_bool_implies_boolean(self) -> None:
        # bool is a subclass of int in Python — must not be misidentified as numeric
        rules = [{"id": "r1", "fail_when": {"column": "Inspected", "equals": True}}]
        result = infer_column_types(rules, [])
        assert result["Inspected"] == "boolean"

    def test_not_equals_with_bool_implies_boolean(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Inspected", "not_equals": False}}]
        result = infer_column_types(rules, [])
        assert result["Inspected"] == "boolean"

    def test_in_all_bools_implies_boolean(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Flag", "in": [True, False]}}]
        result = infer_column_types(rules, [])
        assert result["Flag"] == "boolean"

    def test_bool_and_int_do_not_conflict(self) -> None:
        # Different columns — no conflict
        rules = [
            {"id": "r1", "fail_when": {"column": "BoolCol", "equals": True}},
            {"id": "r2", "fail_when": {"column": "IntCol", "equals": 1}},
        ]
        result = infer_column_types(rules, [])
        assert result["BoolCol"] == "boolean"
        assert result["IntCol"] == "integer"

    def test_equals_with_string_implies_string(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Status", "equals": "Active"}}]
        result = infer_column_types(rules, [])
        assert result["Status"] == "string"

    def test_not_equals_with_string_implies_string(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Type", "not_equals": "Residential"}}]
        result = infer_column_types(rules, [])
        assert result["Type"] == "string"

    def test_in_all_numeric_implies_numeric(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Code", "in": [1.2, 2.2, 3.2]}}]
        result = infer_column_types(rules, [])
        assert result["Code"] == "numeric"

    def test_in_all_integers_implies_integer(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Code", "in": [1, 2, 3]}}]
        result = infer_column_types(rules, [])
        assert result["Code"] == "integer"

    def test_in_all_strings_implies_string(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Status", "in": ["A", "B", "C"]}}]
        result = infer_column_types(rules, [])
        assert result["Status"] == "string"

    def test_in_mixed_types_raises(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "X", "in": [1, "two", 3]}}]
        with pytest.raises(BundleValidationError, match="mixed types"):
            infer_column_types(rules, [])

    def test_in_mixed_types_raises_v2(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "X", "in": [1, "2", 3]}}]
        with pytest.raises(BundleValidationError, match="mixed types"):
            infer_column_types(rules, [])

    def test_not_in_all_strings_implies_string(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Status", "not_in": ["X", "Y"]}}]
        result = infer_column_types(rules, [])
        assert result["Status"] == "string"

    def test_is_blank_does_not_imply_type(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Notes", "is_blank": True}}]
        result = infer_column_types(rules, [])
        assert "Notes" not in result

    def test_nested_all_condition(self) -> None:
        rules = [
            {
                "id": "r1",
                "fail_when": {
                    "all": [
                        {"column": "A", "greater_than": 10},
                        {"column": "B", "equals": "Yes"},
                    ]
                },
            }
        ]
        result = infer_column_types(rules, [])
        assert result["A"] == "numeric"
        assert result["B"] == "string"

    def test_nested_any_condition(self) -> None:
        rules = [
            {
                "id": "r1",
                "fail_when": {
                    "any": [
                        {"column": "X", "less_than": 5},
                        {"column": "Y", "greater_than_or_equal": 100},
                    ]
                },
            }
        ]
        result = infer_column_types(rules, [])
        assert result["X"] == "numeric"
        assert result["Y"] == "numeric"

    def test_nested_not_condition(self) -> None:
        rules = [
            {
                "id": "r1",
                "fail_when": {"not": {"column": "Score", "greater_than": 50}},
            }
        ]
        result = infer_column_types(rules, [])
        assert result["Score"] == "numeric"


# ---------------------------------------------------------------------------
# Type inference from computed columns
# ---------------------------------------------------------------------------


class TestInferColumnTypesFromComputed:
    def test_sum_implies_numeric(self) -> None:
        specs = [{"type": "sum", "columns": ["A", "B"], "name": "Total"}]
        result = infer_column_types([], specs)
        assert result["A"] == "numeric"
        assert result["B"] == "numeric"

    def test_divide_implies_numeric(self) -> None:
        specs = [{"type": "divide", "columns": ["Num", "Den"], "name": "Ratio"}]
        result = infer_column_types([], specs)
        assert result["Num"] == "numeric"
        assert result["Den"] == "numeric"

    def test_group_sum_implies_value_column_numeric(self) -> None:
        specs = [
            {
                "type": "group_sum",
                "group_by": "Project",
                "value_column": "kWh",
                "name": "TotalKWh",
            }
        ]
        result = infer_column_types([], specs)
        assert result["kWh"] == "numeric"
        assert "Project" not in result  # group_by column is not inferred as numeric

    def test_years_since_year_implies_numeric(self) -> None:
        specs = [{"type": "years_since_year", "column": "Year", "name": "Age"}]
        result = infer_column_types([], specs)
        assert result["Year"] == "numeric"

    def test_date_diff_does_not_imply_numeric(self) -> None:
        specs = [
            {"type": "date_diff", "start_column": "Start", "end_column": "End", "name": "Days"}
        ]
        result = infer_column_types([], specs)
        assert "Start" not in result
        assert "End" not in result


# ---------------------------------------------------------------------------
# Conflict detection
# ---------------------------------------------------------------------------


class TestConflictDetection:
    def test_numeric_and_string_conflict_raises(self) -> None:
        rules = [
            {"id": "r1", "fail_when": {"column": "X", "greater_than": 10}},
            {"id": "r2", "fail_when": {"column": "X", "equals": "Active"}},
        ]
        with pytest.raises(BundleValidationError, match="conflicting type signals"):
            infer_column_types(rules, [])

    def test_boolean_and_numeric_conflict_raises(self) -> None:
        rules = [
            {"id": "r1", "fail_when": {"column": "X", "equals": True}},
            {"id": "r2", "fail_when": {"column": "X", "greater_than": 0}},
        ]
        with pytest.raises(BundleValidationError, match="conflicting type signals"):
            infer_column_types(rules, [])

    def test_boolean_and_string_conflict_raises(self) -> None:
        rules = [
            {"id": "r1", "fail_when": {"column": "X", "equals": True}},
            {"id": "r2", "fail_when": {"column": "X", "equals": "Yes"}},
        ]
        with pytest.raises(BundleValidationError, match="conflicting type signals"):
            infer_column_types(rules, [])

    def test_in_bool_and_numeric_conflict_raises(self) -> None:
        # bool mixed with int in same list
        rules = [{"id": "r1", "fail_when": {"column": "X", "in": [True, 1, 2]}}]
        with pytest.raises(BundleValidationError, match="mixed types"):
            infer_column_types(rules, [])

    def test_same_type_signals_do_not_conflict(self) -> None:
        rules = [
            {"id": "r1", "fail_when": {"column": "X", "greater_than": 10}},
            {"id": "r2", "fail_when": {"column": "X", "less_than": 100}},
        ]
        result = infer_column_types(rules, [])
        assert result["X"] == "numeric"

    def test_computed_and_rule_conflict_raises(self) -> None:
        rules = [{"id": "r1", "fail_when": {"column": "Value", "equals": "text"}}]
        specs = [{"type": "sum", "columns": ["Value", "Other"], "name": "Total"}]
        with pytest.raises(BundleValidationError, match="conflicting type signals"):
            infer_column_types(rules, specs)


# ---------------------------------------------------------------------------
# Coercion pass
# ---------------------------------------------------------------------------


class TestApplyNumericCoercion:
    def test_happy_path_all_values_coerce(self) -> None:
        df = pd.DataFrame({"A": ["1", "2", "3"], "B": ["x", "y", "z"]})
        column_types = {"A": "numeric", "B": "string"}
        working, log = apply_numeric_coercion(df, column_types)
        assert working["A"].tolist() == [1.0, 2.0, 3.0]
        assert working["B"].tolist() == ["x", "y", "z"]  # string columns untouched
        assert len(log) == 1
        assert log[0].column == "A"
        assert log[0].input_dtype == str(df["A"].dtype)
        assert log[0].coercion_failures == 0

    def test_integer_input_rejects_fractional_values(self) -> None:
        df = pd.DataFrame({"Count": ["1", "2.5", "3"]})

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            working, log = apply_numeric_coercion(
                df,
                {"Count": "integer"},
                warn=True,
            )

        assert working["Count"].tolist() == [1, pd.NA, 3]
        assert str(working["Count"].dtype) == "Int64"
        assert log[0].coercion_failures == 1
        assert len(caught) == 1
        assert "integer" in str(caught[0].message)

    def test_input_dtype_reflects_already_numeric_column(self) -> None:
        df = pd.DataFrame({"A": [1, 2, 3]})  # int64, already numeric
        column_types = {"A": "numeric"}
        _, log = apply_numeric_coercion(df, column_types)
        assert log[0].input_dtype == "int64"
        assert log[0].coercion_failures == 0

    def test_partial_failure_warns(self) -> None:
        df = pd.DataFrame({"A": ["1", "bad", "3"]})
        column_types = {"A": "numeric"}
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            working, log = apply_numeric_coercion(df, column_types, warn=True)
        assert len(w) == 1
        assert "1 non-null" in str(w[0].message)
        assert log[0].coercion_failures == 1
        assert working["A"].tolist()[0] == 1.0
        assert pd.isna(working["A"].iloc[1])

    def test_all_fail_raises_input_schema_error(self) -> None:
        df = pd.DataFrame({"A": ["bad", "worse", "terrible"]})
        column_types = {"A": "numeric"}
        with pytest.raises(InputSchemaError, match="no parseable numeric values"):
            apply_numeric_coercion(df, column_types)

    def test_warn_false_suppresses_warning(self) -> None:
        df = pd.DataFrame({"A": ["1", "bad", "3"]})
        column_types = {"A": "numeric"}
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            _, log = apply_numeric_coercion(df, column_types, warn=False)
        assert len(w) == 0
        assert log[0].coercion_failures == 1  # log still populated

    def test_all_null_column_no_error(self) -> None:
        df = pd.DataFrame({"A": [None, None, None]})
        column_types = {"A": "numeric"}
        working, log = apply_numeric_coercion(df, column_types)
        assert log[0].total_non_null == 0
        assert log[0].coercion_failures == 0

    def test_missing_column_skipped(self) -> None:
        df = pd.DataFrame({"A": [1, 2]})
        column_types = {"NotPresent": "numeric"}
        working, log = apply_numeric_coercion(df, column_types)
        assert len(log) == 0  # column not in df, not logged

    def test_integer_and_numeric_inputs_are_processed_with_correct_types(self) -> None:
        df = pd.DataFrame(
            {
                "Count": ["1", "2", "3"],
                "Amount": ["1.25", "2.5", "3.75"],
            }
        )
        column_types = {"Count": "integer", "Amount": "numeric"}

        working, log = apply_numeric_coercion(df, column_types)

        assert working["Count"].tolist() == [1, 2, 3]
        assert str(working["Count"].dtype) == "Int64"
        assert pd.api.types.is_integer_dtype(working["Count"])

        assert working["Amount"].tolist() == [1.25, 2.5, 3.75]
        assert pd.api.types.is_numeric_dtype(working["Amount"])
        assert not pd.api.types.is_integer_dtype(working["Amount"])

        assert {event.column for event in log} == {"Count", "Amount"}
        assert all(event.coercion_failures == 0 for event in log)


# ---------------------------------------------------------------------------
# Integration: validate with coercion
# ---------------------------------------------------------------------------


class TestValidateDataframeCoercion:
    @pytest.mark.parametrize(
        ("condition", "column", "values"),
        [
            (
                {"equals": "missing"},
                "Status",
                ["active", "inactive"],
            ),
            (
                {"in": ["missing"]},
                "Status",
                ["active", "inactive"],
            ),
        ],
    )
    def test_string_columns_accept_only_strings(
        self, condition: dict[str, object], column: str, values: list[object]
    ) -> None:
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "status_check",
                        "fail_when": {"column": column, **condition},
                        "message": "invalid status",
                    }
                ]
            }
        )

        result = validate_dataframe(pd.DataFrame({column: values}), bundle)

        assert result.findings == []
        assert result.working_dataframe[column].tolist() == values
        assert result.coercion_log == []

    def test_string_columns_reject_non_strings(self) -> None:
        df = pd.DataFrame({"Status": ["active", 1, None]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "status_check",
                        "fail_when": {"column": "Status", "equals": "active"},
                    }
                ]
            }
        )

        with pytest.raises(InputSchemaError, match="used as string"):
            validate_dataframe(df, bundle)

    def test_boolean_columns_accept_booleans_and_preserve_values(self) -> None:
        df = pd.DataFrame({"Enabled": [True, False, None]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "enabled_check",
                        "fail_when": {"column": "Enabled", "equals": True},
                    }
                ]
            }
        )

        result = validate_dataframe(df, bundle)

        assert [finding.row_index for finding in result.findings] == [0]
        assert result.working_dataframe["Enabled"].tolist() == [True, False, None]
        assert result.coercion_log == []

    @pytest.mark.parametrize("invalid_value", [1, 0, "true", "false"])
    def test_boolean_columns_reject_non_booleans(self, invalid_value: object) -> None:
        df = pd.DataFrame({"Enabled": [True, invalid_value]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "enabled_check",
                        "fail_when": {"column": "Enabled", "equals": True},
                    }
                ]
            }
        )

        with pytest.raises(InputSchemaError, match="used as boolean"):
            validate_dataframe(df, bundle)

    def test_integer_columns_reject_fractional_values_but_keep_integral_values(self) -> None:
        df = pd.DataFrame({"Count": ["1", "2", "3"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "count_check",
                        "fail_when": {"column": "Count", "equals": 2},
                    }
                ]
            }
        )

        result = validate_dataframe(df, bundle)

        assert result.working_dataframe["Count"].tolist() == [1, 2, 3]
        assert str(result.working_dataframe["Count"].dtype) == "Int64"
        assert result.coercion_log[0].target_type == "integer"

    def test_integer_columns_report_fractional_values_as_coercion_failures(self) -> None:
        df = pd.DataFrame({"Count": ["1", "2.5", "3"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "count_check",
                        "fail_when": {"column": "Count", "equals": 2},
                    }
                ]
            }
        )

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = validate_dataframe(df, bundle)

        assert len(caught) == 1
        assert result.working_dataframe["Count"].tolist() == [1, pd.NA, 3]
        assert result.coercion_log[0].coercion_failures == 1

    def test_integer_columns_reject_boolean_values(self) -> None:
        df = pd.DataFrame({"Count": ["1", True, "3"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "count_check",
                        "fail_when": {"column": "Count", "equals": 2},
                    }
                ]
            }
        )

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = validate_dataframe(df, bundle)

        assert len(caught) == 1
        assert result.working_dataframe["Count"].tolist() == [1, pd.NA, 3]
        assert result.coercion_log[0].coercion_failures == 1

    def test_numeric_columns_auto_coerced_from_strings(self) -> None:
        """String numeric values are coerced before rule evaluation."""
        df = pd.DataFrame({"Amount": ["150", "50", "200"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "high_amount",
                        "fail_when": {"column": "Amount", "greater_than": 100},
                        "message": "Amount too high",
                    }
                ]
            }
        )
        result = validate_dataframe(df, bundle)
        # Rows 0 and 2 have Amount > 100
        rule_ids = [f.rule_id for f in result.findings]
        assert rule_ids.count("high_amount") == 2
        # Original dtype preserved in annotated output
        pd.testing.assert_series_equal(result.annotated["Amount"], df["Amount"])
        # Working df has numeric
        assert pd.api.types.is_numeric_dtype(result.working_dataframe["Amount"])

    def test_coercion_log_populated(self) -> None:
        df = pd.DataFrame({"Score": ["10", "20"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "r1",
                        "fail_when": {"column": "Score", "greater_than": 50},
                        "message": "Too high",
                    }
                ]
            }
        )
        result = validate_dataframe(df, bundle)
        assert len(result.coercion_log) == 1
        assert result.coercion_log[0].column == "Score"
        assert result.coercion_log[0].coercion_failures == 0

    def test_string_column_not_coerced(self) -> None:
        """Columns inferred as string should not be coerced to numeric."""
        df = pd.DataFrame({"Status": ["Active", "Inactive", "Active"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "r1",
                        "fail_when": {"column": "Status", "equals": "Inactive"},
                        "message": "Inactive status",
                    }
                ]
            }
        )
        result = validate_dataframe(df, bundle)
        assert len(result.findings) == 1
        assert result.findings[0].row_index == 1

    def test_bool_column_not_coerced_and_comparison_works(self) -> None:
        """Boolean columns are passed through unchanged; not_equals: true fires for False rows."""
        df = pd.DataFrame({"Inspected": [True, False, True]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "r1",
                        "fail_when": {"column": "Inspected", "not_equals": True},
                        "message": "Not inspected",
                    }
                ]
            }
        )
        result = validate_dataframe(df, bundle)
        # Only row 1 (False) should fire
        assert len(result.findings) == 1
        assert result.findings[0].row_index == 1
        # Boolean column not in coercion log (boolean signal, no numeric coercion)
        assert not any(e.column == "Inspected" for e in result.coercion_log)

    def test_date_columns_are_normalized_before_evaluation(self) -> None:
        df = pd.DataFrame(
            {
                "EventDate": ["2024-01-15T12:30:00", "2024-02-01", None],
            }
        )
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "date_check",
                        "fail_when": {
                            "column": "EventDate",
                            "date_equals": "2024-01-15",
                        },
                    }
                ]
            }
        )

        result = validate_dataframe(df, bundle)

        assert [finding.row_index for finding in result.findings] == [0]
        assert pd.api.types.is_datetime64_dtype(result.working_dataframe["EventDate"])
        assert result.working_dataframe["EventDate"].iloc[0] == pd.Timestamp("2024-01-15")
        assert result.working_dataframe["EventDate"].iloc[1] == pd.Timestamp("2024-02-01")
        assert pd.isna(result.working_dataframe["EventDate"].iloc[2])
        assert result.coercion_log == []

    def test_date_columns_convert_unparseable_values_to_nat(self) -> None:
        df = pd.DataFrame({"EventDate": ["not-a-date", "2024-02-01"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "date_check",
                        "fail_when": {
                            "column": "EventDate",
                            "date_equals": "2024-02-01",
                        },
                    }
                ]
            }
        )

        result = validate_dataframe(df, bundle)

        assert pd.isna(result.working_dataframe["EventDate"].iloc[0])
        assert result.working_dataframe["EventDate"].iloc[1] == pd.Timestamp("2024-02-01")

    def test_date_column_used_as_numeric_raises(self) -> None:
        """A column used with both date predicates and numeric predicates raises."""
        df = pd.DataFrame({"EventDate": ["2024-01-01", "2024-06-01"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "r1",
                        "fail_when": {"column": "EventDate", "date_greater_than": "2024-01-01"},
                        "message": "Too early",
                    },
                    {
                        "id": "r2",
                        "fail_when": {"column": "EventDate", "greater_than": 100},
                        "message": "Too large",
                    },
                ]
            }
        )
        with pytest.raises(BundleValidationError, match="date predicates and numeric"):
            validate_dataframe(df, bundle)

    def test_mixed_in_list_raises_at_validation_time(self) -> None:
        df = pd.DataFrame({"X": ["a", "b"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "r1",
                        "fail_when": {"column": "X", "in": [1, "two", 3]},
                        "message": "bad",
                    }
                ]
            }
        )
        with pytest.raises(BundleValidationError, match="mixed types"):
            validate_dataframe(df, bundle)

    def test_conflict_raises_at_validation_time(self) -> None:
        df = pd.DataFrame({"X": ["1", "2"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "r1",
                        "fail_when": {"column": "X", "greater_than": 10},
                        "message": "too high",
                    },
                    {
                        "id": "r2",
                        "fail_when": {"column": "X", "equals": "Active"},
                        "message": "wrong status",
                    },
                ]
            }
        )
        with pytest.raises(BundleValidationError, match="conflicting type signals"):
            validate_dataframe(df, bundle)

    def test_warn_false_suppresses_coercion_warnings(self) -> None:
        df = pd.DataFrame({"Score": ["10.1", "bad", "30.2"]})
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "r1",
                        "fail_when": {"column": "Score", "greater_than": 50},
                        "message": "high",
                    }
                ]
            }
        )
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            result = validate_dataframe(df, bundle, warn=False)
        assert len(w) == 0
        assert result.coercion_log[0].coercion_failures == 1

    def test_computed_columns_work_with_coercion(self) -> None:
        """Arithmetic computed columns work when source data is strings."""
        df = pd.DataFrame({"A": ["10", "20"], "B": ["3", "5"]})
        bundle = RuleBundle.from_json_dict(
            {
                "computed_columns": [{"type": "sum", "columns": ["A", "B"], "name": "Total"}],
                "rules": [
                    {
                        "id": "r1",
                        "fail_when": {"column": "Total", "greater_than": 20},
                        "message": "Total too high",
                    }
                ],
            }
        )
        result = validate_dataframe(df, bundle)
        # Total for row 1: 20+5=25 > 20
        assert len(result.findings) == 1
        assert result.findings[0].row_index == 1

    def test_integer_and_numeric_rule_inputs_are_evaluated_correctly(self) -> None:
        df = pd.DataFrame(
            {
                "Count": ["1", "3", "5"],
                "Amount": ["1.25", "10.5", "20.75"],
            }
        )
        bundle = RuleBundle.from_json_dict(
            {
                "rules": [
                    {
                        "id": "large_count",
                        "fail_when": {"column": "Count", "greater_than": 2},
                        "message": "Count is too large",
                    },
                    {
                        "id": "large_amount",
                        "fail_when": {"column": "Amount", "greater_than": 10},
                        "message": "Amount is too large",
                    },
                ]
            }
        )

        result = validate_dataframe(df, bundle)

        assert [(finding.rule_id, finding.row_index) for finding in result.findings] == [
            ("large_count", 1),
            ("large_amount", 1),
            ("large_count", 2),
            ("large_amount", 2),
        ]
        assert pd.api.types.is_numeric_dtype(result.working_dataframe["Count"])
        assert pd.api.types.is_numeric_dtype(result.working_dataframe["Amount"])
