#!/usr/bin/env python3
"""
Test script for tabular data generation functionality
"""

import sys
import os
from datetime import date

# Import test configuration (handles path setup)
import test_config

from mystic_reports_utils.table_view import TableView, TableViewJoined
from mystic_reports_utils.generator import AbstractReportGenerator
from mystic_reports_gs import GoogleSheetRenderer


class TestGenerator(AbstractReportGenerator):
    """Test generator for validating table rendering"""

    def _register_cell_formats(self):
        formats = {
            'bold': {'textFormat': {'bold': True}},
            'date': {'numberFormat': {'type': 'DATE'}}
        }
        for name, format_def in formats.items():
            self.renderer.add_cell_format(name, format_def)

    def generate_data(self):
        sample_data = {
            date(2024, 1, 1): {'Sales': 100, 'Marketing': 50},
            date(2024, 1, 2): {'Sales': 120, 'Marketing': 60}
        }

        table_view = TableView(
            data=sample_data,
            headers=['Sales', 'Marketing'],
            title_caption="Date",
            line_totals=True,
            vertical_totals=True
        )

        self._render_single_table("test_block", table_view, offset=0)
        return table_view


def test_table_view_calculations():
    """Test TableView with calculations and data verification"""
    print("Testing TableView calculations...")

    data = {
        'Q1': {'Revenue': 1000, 'Costs': 600},
        'Q2': {'Revenue': 1200, 'Costs': 700},
        'Q3': {'Revenue': 1100, 'Costs': 650}
    }

    tv = TableView(
        data=data,
        headers=['Revenue', 'Costs'],
        title_caption="Quarter",
        line_totals=True,
        vertical_totals=True
    )

    # Verify calculations
    assert tv.width == 2, f"Expected width 2, got {tv.width}"
    assert tv.height == 3, f"Expected height 3, got {tv.height}"

    # Check totals
    totals = tv.get_total_line()
    assert totals == ['Всього', 3300, 1950, 5250], f"Totals mismatch: {totals}"

    # Verify iteration with totals
    data_with_totals = list(tv.iter())
    assert len(data_with_totals) == 3, f"Expected 3 rows, got {len(data_with_totals)}"
    assert data_with_totals[0][2] == 1600, f"Q1 total should be 1600, got {data_with_totals[0][2]}"

    print("✓ TableView calculations test passed")


def test_table_view_joined():
    """Test TableViewJoined functionality with data verification"""
    print("\nTesting TableViewJoined...")

    data1 = {'A': {'x': 10, 'y': 20}, 'B': {'x': 15, 'y': 25}}
    data2 = {'A': {'x': 5, 'y': 10}, 'B': {'x': 8, 'y': 12}}

    tv1 = TableView(data1, ['x', 'y'], title_caption="Set1", line_totals=True)
    tv2 = TableView(data2, ['x', 'y'], title_caption="Set2", line_totals=True)

    joined = TableViewJoined({'TV1': tv1, 'TV2': tv2})

    # Verify structure - TableViewJoined creates rows with data from both tables
    items = joined.items()  # Returns list of tuples (table_name, [title, data...])
    assert len(items) >= 4, f"Expected at least 4 rows, got {len(items)}"

    # Verify headers are set correctly (from the last table)
    expected_headers = ['Set2', 'x', 'y', 'Загалом']  # title_caption + headers + totals
    assert joined.headers == expected_headers, f"Headers mismatch: {joined.headers}"

    # Verify we have data from both tables
    table_names = [item[0] for item in items]
    assert 'TV1' in table_names, "Data from TV1 table missing"
    assert 'TV2' in table_names, "Data from TV2 table missing"

    # Verify data integrity - check that actual values from both tables are present
    all_values = []
    for _, row_data in items:
        all_values.extend(row_data)

    # Check for values from first table
    assert 10 in all_values, "Value 10 from first table missing"
    assert 20 in all_values, "Value 20 from first table missing"

    # Check for values from second table
    assert 5 in all_values, "Value 5 from second table missing"
    assert 8 in all_values, "Value 8 from second table missing"

    # Verify line totals are calculated (10+20=30, 15+25=40, etc.)
    assert 30 in all_values, "Line total 30 missing"
    assert 40 in all_values, "Line total 40 missing"

    print("✓ TableViewJoined test passed")


def test_generator_integration():
    """Test complete generator-renderer integration"""
    print("\nTesting generator integration...")

    renderer = GoogleSheetRenderer(spreadsheet_id="test_123")
    test_data = type('TestData', (), {})()
    generator = TestGenerator(renderer, test_data)

    # Generate data
    table_view = generator.generate_data()

    # The _render_single_table method creates:
    # Row 0: Block name header ["test_block", None, None, None]
    # Row 1: Table headers ["Date", "Sales", "Marketing", "Загалом"]
    # Row 2: First data row ["2024-01-01", 100, 50, 150]
    # Row 3: Second data row ["2024-01-02", 120, 60, 180]
    # Row 4: Totals row ["Всього", 220, 110, 330]

    assert len(renderer._table) == 5, f"Expected 5 rows, got {len(renderer._table)}"

    # Verify block header (created by keep_layer_column)
    block_header = renderer._table[0]
    assert block_header[0] == "test_block", f"Block name mismatch: {block_header[0]}"

    # Verify table headers (row 1)
    expected_table_header = ['Date', 'Sales', 'Marketing', 'Загалом']
    assert renderer._table[1] == expected_table_header, f"Table header mismatch: {renderer._table[1]}"

    # Verify data rows
    assert renderer._table[2][0] == '2024-01-01', f"First date issue: {renderer._table[2][0]}"
    assert renderer._table[2][1] == 100, f"First sales value: {renderer._table[2][1]}"
    assert renderer._table[2][3] == 150, f"First line total: {renderer._table[2][3]}"  # 100 + 50

    assert renderer._table[3][0] == '2024-01-02', f"Second date issue: {renderer._table[3][0]}"
    assert renderer._table[3][1] == 120, f"Second sales value: {renderer._table[3][1]}"
    assert renderer._table[3][3] == 180, f"Second line total: {renderer._table[3][3]}"  # 120 + 60

    # Verify totals row
    totals_row = renderer._table[4]
    assert totals_row[0] == 'Всього', f"Totals label wrong: {totals_row[0]}"
    assert totals_row[1] == 220, f"Sales total wrong: {totals_row[1]}"  # 100 + 120
    assert totals_row[2] == 110, f"Marketing total wrong: {totals_row[2]}"  # 50 + 60
    assert totals_row[3] == 330, f"Grand total wrong: {totals_row[3]}"  # 150 + 180

    print("✓ Generator integration test passed")


def main():
    """Run all tests"""
    print("=" * 50)
    print("TESTING TABULAR FUNCTIONALITY")
    print("=" * 50)

    try:
        test_table_view_calculations()
        test_table_view_joined()
        test_generator_integration()

        print("\n" + "=" * 50)
        print("🎉 ALL TESTS PASSED!")
        print("=" * 50)

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())