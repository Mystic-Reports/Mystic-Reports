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

## Comprehensive Test Examples

### Test Models (`models.py`)

The test suite includes dedicated test models to avoid cross-module dependencies:

- **`test.dataviz.widget`**: Concrete implementation of `dataviz.widget.mixin`
- **`test.dataviz.widget.table.field`**: Table field configuration

These models are available only during test runs and replace the need for `mystic.dashboard.widget`.

### Example: Complete Chart Widget Test

The `test_chart_widget_complete_flow_with_date_grouping_and_series` test demonstrates:

**Test Data Setup:**

- 3 salespeople (Alice, Bob, Charlie)
- 5 customers with realistic names
- 3 products (services and hardware)
- 12 sales orders across 4 weeks with varying states

**8 Validation Checkpoints:**

1. Widget configuration validation
2. Domain building correctness (period + custom)
3. Domain matches expected records
4. Full pipeline execution
5. Chart data structure compliance
6. Series data (datasets per salesperson)
7. Data accuracy spot checks
8. Display options presence

**Usage:**

```python
widget = self.env["test.dataviz.widget"].create({
    "name": "Weekly Sales by Salesperson",
    "model_id": self.sale_order_model.id,

    # Domain builder mixin fields
    "period_type": "week",
    "date_field_id": self.so_date_order_field.id,
    "domain": "[('state', 'in', ['draft', 'sale'])]",

    # Chart configuration
    "x_axis_field_id": self.so_date_order_field.id,
    "x_axis_interval": "day",
    "y_axis_aggregation": "sum",
    "y_axis_measure_id": self.so_amount_total_field.id,
    "series_field_id": self.so_user_field.id,
})

data = widget.get_widget_data()
```

### Testing Domain Builder Mixin

When testing components using `domain_builder_mixin.py`:

```python
# Test period filtering separately
period_domain = widget._build_period_domain()
self.assertEqual(len(period_domain), 2)
self.assertEqual(period_domain[0][0], "date_order")
self.assertEqual(period_domain[0][1], ">=")

# Test custom domain evaluation
custom_domain = widget._build_custom_domain()
self.assertEqual(custom_domain[0][0], "state")
self.assertEqual(custom_domain[0][2], "sale")

# Test combined domain (uses expression.AND)
built_domain = widget._build_domain()
matching_records = self.env["sale.order"].search(built_domain)

# Verify domain logic is correct
self.assertTrue(len(matching_records) > 0)
self.assertTrue(all(o.state == "sale" for o in matching_records))
```

### Creating Realistic Test Data

Instead of minimal data, create comprehensive scenarios:

```python
def _create_comprehensive_test_data(self):
    """Realistic sales scenario with multiple dimensions"""

    # Create users
    self.salesperson_1 = self.env["res.users"].create({
        "name": "Alice Sales",
        "login": "alice_sales_test",
        "email": "alice@test.com",
    })

    # Create products with realistic prices
    self.product_software = self.env["product.product"].create({
        "name": "Software License",
        "type": "service",
        "list_price": 500.0,
    })

    # Create orders with realistic patterns
    order_specs = [
        {
            "days_ago": 2,
            "customer_idx": 0,
            "salesperson": self.salesperson_1,
            "state": "sale",
            "products": [(self.product_software, 2, 500.0)],
        },
        # More orders...
    ]

    for spec in order_specs:
        order_date = base_date - timedelta(days=spec["days_ago"])
        order = self.env["sale.order"].create({
            "partner_id": self.customers[spec["customer_idx"]].id,
            "user_id": spec["salesperson"].id,
            "date_order": order_date,
            "state": spec["state"],
        })
        # Add order lines...
```

## Related Documentation

- [Odoo Testing Documentation](https://www.odoo.com/documentation/18.0/developer/reference/backend/testing.html)
- [TransactionCase API](https://www.odoo.com/documentation/18.0/developer/reference/backend/testing.html#transaction-case)
- [HttpCase API](https://www.odoo.com/documentation/18.0/developer/reference/backend/testing.html#http-case)
