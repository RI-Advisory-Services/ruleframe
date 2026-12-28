# Changelog

All notable changes to this project will be documented in this file.

This project is still alpha. Before `1.0.0`, minor releases such as `0.2.0` may include breaking
changes; patch releases such as `0.1.1` should be reserved for compatible bug fixes.

## [0.2.0] - Unreleased

### Added

- Pandas 3 compatibility while retaining pandas 2 support on compatible Python versions.
- Python 3.15 support, requiring pandas 3.0.6 or newer.
- Explicit CI coverage for minimum and current pandas releases, Python 3.10-3.15,
  both string storage backends, and installed-wheel tests.

### Changed

- Date operations retain calendar-day semantics without guaranteeing `datetime64[ns]`
  storage. Representable date ranges depend on pandas and the input dtype.
- Outputs accept pandas-native string dtypes and missing-value representations.
  Coercion logs continue to report the exact input dtype, which may now be `str`.
- Categorical grouping explicitly retains the pandas 2 `observed=False` behavior.

### Fixed

- Numeric object-valued `coalesce` results retain numeric inference under pandas 3,
  allowing downstream numeric operations such as `round` with missing values.
- Copying computed columns to annotated output preserves their dtype and row alignment
  without re-inferring explicit object columns as strings.

### Compatibility Notes

- Existing timezone parsing limitations are unchanged; this is not a timezone-handling update.
- Floating-point aggregates follow pandas arithmetic and may differ in their final digits
  across versions, including pandas 3.1. Equality rules remain exact.

## [0.1.0] - 2026-06-12

### Added

- Core DataFrame validation pipeline using YAML or JSON rule bundles.
- `RuleBundle` loaders for YAML files, JSON files, YAML strings, JSON strings, and dictionaries.
- `validate_dataframe()` public API.
- `ValidationResult` with findings, annotated DataFrame output, summary output, working DataFrame
  access, and numeric coercion events.
- Predicate support for equality, comparison, column-to-column comparison, membership, string
  containment, ranges, blank checks, date comparisons, and date distance checks.
- Computed columns for row-level arithmetic, row-level logic, group aggregates, and date-derived
  values.
- Numeric type inference and coercion with conflict detection.
- Date normalization for date predicates and date computed columns.
- Custom JsonLogic operator registry for RuleFrame validation behavior.
- Inline type marker via `py.typed`.
- GitHub Actions workflows for linting, testing, and release publishing.
