# Testing Documentation for mystic_reports_dataviz

## Testing Philosophy

This test suite follows a **"fewer, weightier tests"** philosophy:

- **Quality over Quantity**: Each test should be substantial and meaningful
- **Realistic Scenarios**: Tests represent actual user workflows and edge cases
- **Comprehensive Coverage**: Each test validates complete behavior chains, not isolated units
- **Strategic Focus**: Test risk areas and complex logic; skip trivial code

### Target: 10-15 Substantial Tests

We aim for a small number of comprehensive tests rather than dozens of granular tests.

## Test Organization

### Test Files

#### `common.py`

- **Purpose**: Base test classes, factory methods, and shared utilities
- **Key Classes**:
    - `DatavizTestCase`: Base class for all dataviz tests with common setup
- **Factory Methods**:
    - `create_test_widget_config()`: Create widget configurations
    - `create_test_partners()`: Generate test data
- **Assertion Helpers**:
    - `assertWidgetDataStructure()`: Validate widget data structure
    - `assertChartDataValid()`: Validate chart data format
    - `assertTableDataValid()`: Validate table data format

#### `test_widget_pipeline.py` (50% - Integration Tests)

- **Purpose**: End-to-end widget data pipelines
- **Coverage**:
    - Complete flows: configuration → data fetch → formatting → output
    - Multiple data sources and widget types
    - Edge cases in complete workflows
    - Real-world usage patterns

**Example Tests to Write**:

- Chart widget with grouping and aggregation
- Table widget with complex filtering and sorting
- Date-based aggregation across different intervals
- Widgets with multiple series
- Empty data scenarios
- Widget reconfiguration and refresh

#### `test_data_transformations.py` (35% - Unit Tests)

- **Purpose**: Complex data processing logic
- **Coverage**:
    - Aggregation algorithms
    - Data formatting and conversion
    - Chart/table data structure generation
    - Complex business logic

**Example Tests to Write**:

- Numeric aggregation with multiple groupings
- Date interval aggregation across boundaries
- Chart data formatting with multiple series
- Table pivoting with complex dimensions
- Null value handling
- Format conversion edge cases

#### `test_controller_integration.py` (15% - End-to-End)

- **Purpose**: Complete request/response cycles
- **Coverage**:
    - JSON RPC endpoint behavior
    - Controller → Model → Formatting chains
    - Error handling
    - Authorization (if applicable)

**Example Tests to Write**:

- Valid widget data requests
- Invalid widget ID handling
- Permission errors
- Exception handling
- Complex configuration requests

## Running Tests

### Run All Tests for This Module

```bash
odood test -m mystic_reports_dataviz
```

### Run Specific Test File

```bash
odood test -m mystic_reports_dataviz --test-tags mystic_reports_dataviz.tests.test_widget_pipeline
```

### Run Specific Test Class

```bash
odood test -m mystic_reports_dataviz --test-tags mystic_reports_dataviz.tests.test_widget_pipeline.TestWidgetPipeline
```

### Run Specific Test Method

```bash
odood test -m mystic_reports_dataviz --test-tags mystic_reports_dataviz.tests.test_widget_pipeline.TestWidgetPipeline.test_chart_widget_complete_flow
```

### Run with Verbose Output

```bash
odood test -m mystic_reports_dataviz --log-level=test
```

## Writing Tests

### Test Naming Conventions

- Test files: `test_*.py`
- Test classes: `Test*` (inherit from `DatavizTestCase` or `HttpCase`)
- Test methods: `test_*` with descriptive scenario names

### Test Structure Template

```python
def test_complete_scenario_with_edge_cases(self):
    """
    Test description: What complete scenario is being validated.

    This test should:
    - Set up realistic configuration
    - Execute full workflow
    - Validate multiple aspects
    - Include edge cases
    """
    # Arrange: Set up test data and configuration
    widget_config = self.create_test_widget_config(
        model=self.partner_model,
        widget_type="chart",
        chart_type="bar",
        x_axis_field=self.partner_country_field,
    )
    partners = self.create_test_partners(count=10)

    # Act: Execute the complete workflow
    widget_data = widget.get_widget_data()

    # Assert: Validate complete behavior
    self.assertWidgetDataStructure(widget_data, "chart")
    self.assertChartDataValid(widget_data["chart_data"])
    # Additional comprehensive assertions...
```

### Guidelines for Meaningful Tests

**DO:**

- Write tests that validate complete user-facing scenarios
- Include multiple related assertions in a single test
- Test realistic data and configurations
- Cover both happy paths and edge cases in the same test
- Use descriptive test names that explain the scenario

**DON'T:**

- Write separate tests for trivial getters/setters
- Create tests just to increase coverage percentage
- Split logically related validations into multiple tests
- Test framework behavior or third-party libraries
- Write tests for code that will obviously work

### Using Factory Methods

```python
# Create widget configuration
config = self.create_test_widget_config(
    model="res.partner",
    widget_type="chart",
    chart_type="bar",
    name="Sales by Country",
)

# Create test data
partners = self.create_test_partners(count=5)

# Use assertion helpers
self.assertWidgetDataStructure(data, "chart")
self.assertChartDataValid(data["chart_data"])
```

## Test Data and Fixtures

### Test Data Location

- Static fixture files: `data/tests/`
- Use JSON for widget configurations
- Use CSV/TXT for bulk data if needed

### Creating Test Data

Prefer inline data creation using factory methods over external fixtures:

```python
# Good: Inline, readable, maintainable
partners = self.create_test_partners(count=5)

# Use fixtures only for complex, reusable data
fixture_data = self._load_test_fixture("complex_widget_config.json")
```

## Debugging Tests

### Enable Detailed Output

```python
def setUp(self):
    super().setUp()
    self.maxDiff = None  # Show full diffs in assertion failures
```

### Add Logging

```python
import logging
_logger = logging.getLogger(__name__)

def test_something(self):
    _logger.info("Test data: %s", test_data)
    # Test code...
```

### Run Single Test with Debug Logging

```bash
odood test -m mystic_reports_dataviz --test-tags test_name --log-level=debug
```

## Test Distribution

| Test Type         | Percentage | Focus                                       |
|-------------------|------------|---------------------------------------------|
| Integration Tests | 50%        | Complete widget pipelines, end-to-end flows |
| Unit Tests        | 35%        | Complex algorithms, data transformations    |
| End-to-End Tests  | 15%        | Controller integration, HTTP flows          |

## Adding New Tests

When adding a new test:

1. **Determine the test category**: Pipeline, transformation, or controller?
2. **Design a comprehensive scenario**: What complete workflow are you testing?
3. **Write descriptive documentation**: Explain what and why
4. **Include multiple validations**: Make each test count
5. **Consider edge cases**: Add them to the same test where logical

## The concrete model under test

`dataviz.widget.mixin` is abstract. The tests exercise it through
`mystic.dashboard.widget` (`mystic_reports_dashboard`), the only concrete
implementation, so they are tagged `post_install` and run only when that module
is installed in the test database:

```bash
odood test --temp-db mystic_reports_dataviz mystic_reports_dashboard
```

Run on its own, the module's suite collects zero tests. Tests that need the
widget *form* (its onchanges and view modifiers, via `odoo.tests.Form`) live in
`mystic_reports_dashboard/tests` instead, next to the form.

## Related Documentation

- [Odoo Testing Documentation](https://www.odoo.com/documentation/18.0/developer/reference/backend/testing.html)
- [TransactionCase API](https://www.odoo.com/documentation/18.0/developer/reference/backend/testing.html#transaction-case)
- [HttpCase API](https://www.odoo.com/documentation/18.0/developer/reference/backend/testing.html#http-case)
