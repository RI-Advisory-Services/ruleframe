# Pandas 3 Compatibility Review

## Purpose

This document preserves the initial investigation into allowing RuleFrame to run with pandas 3.x.
The decisions below supersede the initial recommendations and constraints retained later in this
document.

## Decisions for 0.2.0

- Support pandas 2 and 3, extending Python coverage through 3.15 without raising the Python 3.10
  minimum. Python 3.15 requires pandas 3.0.6 or newer.
- Accept pandas datetime resolutions rather than enforce nanoseconds (Option B below).
  Calendar-day semantics remain unchanged; representable date ranges depend on pandas.
- Keep existing timezone behavior and known limitations out of scope unless a new compatibility
  regression is demonstrated.
- Preserve exact input dtype reporting in coercion logs and source-column preservation in
  annotated output. Accept pandas-native string representations in generated reports.
- Explicitly infer `coalesce` results after filling: pandas 3 no longer downcasts numeric object
  data, which can break a downstream `round` when missing values are present.
- Keep categorical grouping at `observed=False`, independent of pandas' changed default.
- Copy computed columns by Series assignment: `.values` caused explicit object string columns
  to be re-inferred in annotated output under pandas 3.

The initial full local run on Python 3.15.2 / pandas 3.1.2 had 468 passing tests and four
dtype-assumption failures. Follow-up regression tests exposed the two production issues above.
See [Contributing](../CONTRIBUTING.md) for the implemented test matrix and
[the changelog](../CHANGELOG.md) for the release contract.

## Executive Summary

Supporting pandas 3.x appears to be a **small-to-moderate compatibility project**, not a rewrite.
RuleFrame uses mainstream pandas APIs and does not appear to call APIs removed in pandas 3. The
main risks are behavioral changes:

1. String-only data is inferred as the new `str` dtype instead of `object`.
2. Copy-on-Write is always enabled.
3. Datetime construction and parsing no longer default uniformly to nanosecond resolution.
4. `Series.values` can return an extension array for the new string dtype.
5. Pandas 3 requires Python 3.11 or newer.

The likely effort is **half a day to one day** if the pandas 3 test run confirms the source review.
Allow **one to two days** if behavioral differences require production changes or broader output
contract decisions.

## Initial Package Constraints (Before 0.2.0)

At the time of the initial review, `pyproject.toml` declared:

```toml
dependencies = [
  "pandas>=2.0,<3.0",
]
```

The development dependency also excludes pandas 3-compatible stubs:

```toml
"pandas-stubs>=2.2,<3.0",
```

The CI test matrix covers Python 3.10 through 3.14, but it does not explicitly test pandas
versions. Each job installs whichever pandas release satisfies the current package constraint.

Relevant files:

- [`pyproject.toml`](../pyproject.toml)
- [`.github/workflows/tests.yml`](../.github/workflows/tests.yml)
- [`.github/workflows/lint.yml`](../.github/workflows/lint.yml)

## Source Review Findings

RuleFrame imports pandas in six production modules:

- [`src/ruleframe/coercion.py`](../src/ruleframe/coercion.py)
- [`src/ruleframe/computed.py`](../src/ruleframe/computed.py)
- [`src/ruleframe/dates.py`](../src/ruleframe/dates.py)
- [`src/ruleframe/operators.py`](../src/ruleframe/operators.py)
- [`src/ruleframe/result.py`](../src/ruleframe/result.py)
- [`src/ruleframe/validation.py`](../src/ruleframe/validation.py)

The package primarily uses stable operations:

- `DataFrame.copy`
- direct DataFrame column assignment
- `pd.to_numeric`
- `pd.to_datetime`
- `pd.isna`
- nullable `Int64` and `Float64` dtypes
- `groupby`, `sum`, `size`, `map`, `fillna`, `bfill`, and `round`
- standard Series arithmetic and date arithmetic

No obvious use was found of pandas APIs removed in 3.0. No production chained assignment pattern
was found that should fail under Copy-on-Write.

## Compatibility Risks

### 1. New default string dtype

Pandas 3 infers string columns as `str` instead of NumPy `object`, including in constructors and
I/O functions such as `read_csv`.

The production code is generally well positioned:

- It checks string values with `isinstance(value, str)`.
- It checks missing values with `pd.isna`, `Series.isna`, or `Series.notna`.
- It does not use `dtype == object` to identify string columns.

Known test assumptions will need adjustment:

- `tests/test_coercion.py::TestApplyNumericCoercion::test_happy_path_all_values_coerce` expects
  `CoercionEvent.input_dtype == "object"` for a string-created numeric column.
- `tests/test_coercion.py::TestValidateWithCoercion::test_numeric_columns_auto_coerced_from_strings`
  expects the original annotated column dtype to equal `object`.

Those tests should verify the intended invariant instead of requiring the pandas 2 representation.
For example, they can use `pd.api.types.is_string_dtype` where the logical contract is “string
data,” while retaining exact dtype assertions only where RuleFrame intentionally promises one.

Additional regression cases should cover:

- string columns created with `pd.Series` or `pd.DataFrame`;
- string columns loaded through `pd.read_csv`;
- missing values in string columns;
- string `alias` and `coalesce` computed columns;
- string computed columns copied into the annotated output.

### 2. Datetime resolution

Pandas 3 infers a suitable datetime resolution rather than always producing
`datetime64[ns]`. String parsing commonly produces microsecond resolution unless nanoseconds are
required by the input.

RuleFrame currently documents its internal date representation as `datetime64[ns]` in
[`src/ruleframe/dates.py`](../src/ruleframe/dates.py), and tests assert exact nanosecond dtypes in
[`tests/test_dates.py`](../tests/test_dates.py).

This requires an explicit product decision:

#### Option A: preserve the current nanosecond contract

Normalize every parsed date Series explicitly to `datetime64[ns]`.

Advantages:

- Preserves the documented RuleFrame contract.
- Keeps output behavior stable across pandas 2 and 3.
- Minimizes downstream surprises for callers checking exact dtypes.

Tradeoff:

- Retains nanosecond range limits and gives up one benefit of pandas 3's broader datetime ranges.

#### Option B: accept any pandas datetime resolution

Change the documented contract to “tz-naive datetime64 at midnight” without promising nanoseconds,
and update exact dtype tests to use `pd.api.types.is_datetime64_any_dtype`.

Advantages:

- Follows pandas 3 defaults.
- Supports dates outside the nanosecond range when pandas can represent them at another resolution.

Tradeoff:

- Changes RuleFrame's observable output dtype contract.

The initial recommendation is **Option A** for the first compatibility release because it is the
smaller behavioral change. Option B can be considered separately as an intentional feature.

### 3. Copy-on-Write

Pandas 3 always uses Copy-on-Write semantics. Chained assignment can no longer update the original
object.

No problematic chained assignment was found in RuleFrame. The main mutation paths work on explicit
copies and assign directly:

- numeric coercion starts with `working = df.copy()`;
- computed columns start with `computed = df.copy()`;
- annotated output starts with `annotated = df.copy()`;
- date and computed columns are assigned directly to the owning DataFrame.

This appears low risk but still needs runtime verification, especially to prove that:

- the caller's input DataFrame remains unchanged;
- the working DataFrame receives coerced and normalized columns;
- the annotated DataFrame preserves original source-column values and gains computed columns.

### 4. `Series.values` and extension arrays

Pandas 3 string Series can return an extension array from `.values` instead of a NumPy array.

RuleFrame has one relevant use in [`src/ruleframe/validation.py`](../src/ruleframe/validation.py):

```python
annotated[col_name] = working_df[col_name].values
```

This copies computed columns into the annotated DataFrame. It may work unchanged, but it should be
verified with string `alias` and `coalesce` computed columns containing missing values.

If a change is required, prefer an index-preserving assignment rather than blindly replacing
`.values` with `.to_numpy()`. The desired contract is correct row alignment and logical dtype
preservation, not specifically a NumPy array.

### 5. Python support and dependency markers

Pandas 3 requires Python 3.11 or newer. RuleFrame currently supports Python 3.10 through 3.14.

RuleFrame can preserve Python 3.10 support while allowing pandas 3:

- Python 3.10 resolves to pandas 2.x.
- Python 3.11 and newer may resolve to pandas 2.x or 3.x.

A single constraint such as `pandas>=2.0,<4.0` should naturally permit this because no pandas 3
distribution is compatible with Python 3.10. Explicit environment markers are optional unless the
project wants tighter resolver behavior.

The latest pandas 3-compatible `pandas-stubs` releases require Python 3.11. The development
dependencies may therefore need Python-version markers, for example separate pandas 2 and 3 stub
ranges for Python 3.10 versus Python 3.11+.

The exact stub constraints should be chosen from available releases at implementation time and
verified in every supported Python CI job.

## Proposed Implementation Sequence

1. Create isolated environments for pandas 2.3 and the selected pandas 3 release.
2. Run the existing suite under pandas 2.3 and record warnings and baseline failures.
3. Run the existing suite under pandas 3 before changing production code.
4. Classify failures as:
   - brittle test expectation;
   - intentional pandas behavior change requiring a RuleFrame contract decision;
   - actual RuleFrame incompatibility.
5. Update dtype assertions that test pandas 2 implementation details instead of RuleFrame behavior.
6. Implement the selected datetime-resolution policy.
7. Add focused regression tests for new string dtype, missing string values, computed string
   columns, input immutability, and datetime resolution.
8. Replace or retain the `.values` assignment based on observed pandas 3 behavior.
9. Update runtime and stub dependency ranges.
10. Add explicit pandas-version coverage to CI.
11. Run lint, type checking, packaging, and the full test matrix.
12. Document pandas 3 support in the changelog or release notes.

## Suggested CI Matrix

Avoid multiplying every Python version by every pandas version unless needed. A practical matrix:

| Python | pandas | Purpose |
| --- | --- | --- |
| 3.10 | latest 2.x | Oldest supported Python; pandas 3 unavailable |
| 3.11 | latest 2.x | Oldest Python that can run either pandas major |
| 3.11 | latest 3.x | Oldest pandas 3-compatible Python |
| 3.12 or 3.13 | latest 3.x | Primary pandas 3 job |
| 3.14 | latest compatible | Newest supported Python |

The exact matrix can be reduced if CI duration becomes excessive, but it must include both pandas
majors and Python 3.10.

## Acceptance Criteria

Pandas 3 support should not be declared until all of the following are verified:

- The full existing suite passes under the supported pandas 2 and pandas 3 ranges.
- No pandas 2.3 deprecation warning points to a RuleFrame use removed in pandas 3.
- Numeric and integer coercion produce the same logical values under both majors.
- String validation works with `object` and `str` dtypes.
- Missing string values remain blank for RuleFrame predicates and JSONLogic row conversion.
- Date normalization follows the explicitly selected resolution contract.
- Computed `alias` and `coalesce` columns work for strings and missing values.
- Input DataFrames are not mutated.
- Annotated and working DataFrames retain their documented distinction.
- Python 3.10 continues to install and test successfully with pandas 2.
- Python 3.11+ installs and tests successfully with pandas 3.
- Ruff, mypy, package build, and tests pass.

## Open Review Questions

1. Should RuleFrame preserve `datetime64[ns]`, or intentionally accept pandas 3's inferred datetime
   resolutions?
2. Is `CoercionEvent.input_dtype` intended to expose pandas' exact dtype string, or a normalized
   RuleFrame category?
3. Should CI test only the newest pandas 2.x and 3.x releases, or also test minimum supported
   versions?
4. Should pandas 3 compatibility ship as a patch release, minor release, or alongside another
   planned release?
5. Does RuleFrame promise exact output dtypes, or primarily logical values and pandas-compatible
   column types?

## Evidence Status and Limitations

This assessment is based on:

- review of the dependency metadata;
- review of all production pandas imports and usage;
- review of relevant tests and CI configuration;
- pandas 3.0 release notes and official string migration guidance.

The suite was **not run under pandas 3 during the initial investigation**. The available base
Python did not have pandas or pytest installed, and no packages were installed into it. Therefore,
the estimated effort and compatibility conclusions remain hypotheses until verified in isolated
project environments.

## External References

- [Pandas 3.0 release notes](https://pandas.pydata.org/pandas-docs/stable/whatsnew/v3.0.0.html)
- [Pandas 3 string dtype migration guide](https://pandas.pydata.org/pandas-docs/version/3.0/user_guide/migration-3-strings.html)
- [Pandas 3.0 announcement](https://pandas.pydata.org/docs/dev/community/blog/pandas-3.0.html)

