#!/usr/bin/env python3
"""
Test script for Google Sheets renderer functionality
"""

import sys
import os
from datetime import date

# Import test configuration (handles path setup)
import test_config

from mystic_reports_gs import GoogleSheetRenderer
from mystic_reports_utils.table_view import TableView


class TestGoogleSheetsAPI():
    """Test API that captures data for verification"""

    def __init__(self, spreadsheet_id):
        self.spreadsheet_id = spreadsheet_id
        self.values = None
        self.requests = None

    def reset_page(self, page_id):
        pass

    def values_batch_update(self, page_name, values):
        self.values = values
        return {"updatedRows": len(values)}

    def batch_update(self, requests):
        self.requests = requests
        return {"replies": []}


def test_basic_rendering():
    """Test basic renderer functionality with table data verification"""
    print("Testing basic rendering...")

    api = TestGoogleSheetsAPI("test_123")
    renderer = GoogleSheetRenderer(google_sheets_api=api, page_name="Test")

    renderer.add_cell_format('bold', {'textFormat': {'bold': True}})

    # Write simple table
    renderer.write("Name", cell_format='bold')
    renderer.write("Score", cell_format='bold')
    renderer.ln()
    renderer.write("Alice")
    renderer.write(95)
    renderer.ln()
    renderer.write_merged(0, 1, "Summary", cell_format='bold')

    # Verify internal table structure
    expected = [["Name", "Score"], ["Alice", 95], ["Summary", None]]
    assert renderer._table == expected, f"Table mismatch: {renderer._table}"

    # Send and verify API received correct data
    renderer.send_data()
    assert api.values == expected, f"API data mismatch: {api.values}"
    assert len(api.requests) > 0, "No formatting requests sent"

    print("✓ Basic rendering test passed")


def test_table_view_integration():
    """Test complete TableView integration with data verification"""
    print("\nTesting TableView integration...")

    # Create test data
    data = {
        date(2024, 1, 1): {'Sales': 1000, 'Marketing': 500},
        date(2024, 1, 2): {'Sales': 1200, 'Marketing': 600}
    }

    table_view = TableView(
        data=data,
        headers=['Sales', 'Marketing'],
        title_caption="Date",
        ordering="asc",
        line_totals=True,
        vertical_totals=True
    )

    api = TestGoogleSheetsAPI("table_test")
    renderer = GoogleSheetRenderer(google_sheets_api=api, page_name="Report")

    renderer.add_cell_format('bold', {'textFormat': {'bold': True}})
    renderer.add_cell_format('number', {'numberFormat': {'type': 'NUMBER'}})

    # Render complete table
    renderer.write_row_ln(table_view.get_caption_line(), cell_format='bold')

    for title, line, total in table_view.iter():
        renderer.write('2024-01-01' if title == date(2024, 1, 1) else '2024-01-02')
        renderer.write_row(line, cell_format='number')
        renderer.write(total, cell_format='bold')
        renderer.ln()

    if table_view._vertical_totals:
        renderer.write_row_ln(table_view.get_total_line(), cell_format='bold')

    # Verify complete table structure
    expected = [
        ['Date', 'Sales', 'Marketing', 'Загалом'],  # header
        ['2024-01-01', 1000, 500, 1500],            # data row 1
        ['2024-01-02', 1200, 600, 1800],            # data row 2
        ['Всього', 2200, 1100, 3300]               # totals
    ]

    assert renderer._table == expected, f"Table structure mismatch:\nExpected: {expected}\nActual: {renderer._table}"

    # Send and verify
    renderer.send_data()
    assert api.values == expected, f"API received incorrect data: {api.values}"

    print("✓ TableView integration test passed")


def test_mock_provider():
    """Test default mock provider functionality"""
    print("\nTesting mock provider...")

    # Test default mock creation
    renderer = GoogleSheetRenderer(spreadsheet_id="mock_test", page_name="MockSheet")

    renderer.write("Test")
    renderer.write("Data")

    # Verify table content
    assert renderer._table == [["Test", "Data"]], f"Mock table mismatch: {renderer._table}"

    # Test mock API operations
    result = renderer.send_data()
    assert "updatedRows" in result, "Mock API didn't return expected result"

    print("✓ Mock provider test passed")


def main():
    """Run all tests"""
    print("=" * 50)
    print("TESTING GOOGLE SHEETS RENDERER")
    print("=" * 50)

    try:
        test_basic_rendering()
        test_table_view_integration()
        test_mock_provider()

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