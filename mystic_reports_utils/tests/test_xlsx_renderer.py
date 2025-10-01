#!/usr/bin/env python3
"""
Test script for XLSX renderer functionality
"""

import sys
import os
from datetime import date

# Import test configuration (handles path setup)
import test_config

from mystic_reports_xlsx import XLSXRenderer, AbstractXLSXProvider
from mystic_reports.tools.table_view import TableView


class TestXLSXProvider(AbstractXLSXProvider):
    """Test provider that captures data for verification"""

    def __init__(self):
        self.workbook_data = None
        self.worksheet_data = None

    def create_workbook(self, filename=None):
        self.workbook_data = {
            'filename': filename,
            'worksheets': {},
            'formats': [],
            'closed': False
        }
        return self.workbook_data

    def get_worksheet(self, workbook, sheet_name):
        if sheet_name not in workbook['worksheets']:
            worksheet = {
                'name': sheet_name,
                'cells': {},
                'merged_ranges': []
            }
            workbook['worksheets'][sheet_name] = worksheet
        self.worksheet_data = workbook['worksheets'][sheet_name]
        return self.worksheet_data

    def add_format(self, workbook, format_dict):
        format_obj = {'properties': format_dict, 'id': len(workbook['formats'])}
        workbook['formats'].append(format_obj)
        return format_obj

    def write_cell(self, worksheet, row, col, value, cell_format=None):
        worksheet['cells'][(row, col)] = {'value': value, 'format': cell_format}

    def write_row(self, worksheet, row, col, values, cell_format=None):
        for i, value in enumerate(values):
            self.write_cell(worksheet, row, col + i, value, cell_format)

    def merge_range(self, worksheet, first_row, first_col, last_row, last_col, data, cell_format=None):
        worksheet['merged_ranges'].append({
            'range': (first_row, first_col, last_row, last_col),
            'data': data
        })
        self.write_cell(worksheet, first_row, first_col, data, cell_format)

    def close_workbook(self, workbook):
        workbook['closed'] = True


def test_basic_xlsx_rendering():
    """Test basic XLSX rendering functionality with data verification"""
    print("Testing basic XLSX rendering...")

    provider = TestXLSXProvider()
    renderer = XLSXRenderer(xlsx_provider=provider, filename="test.xlsx", sheet_name="Report")

    renderer.add_cell_format('bold', {'bold': True, 'font_size': 12})
    renderer.add_cell_format('currency', {'num_format': '$#,##0.00'})

    # Write test data
    renderer.write("Product", cell_format='bold')
    renderer.write("Price", cell_format='bold')
    renderer.ln()

    renderer.write("Widget A")
    renderer.write(19.99, cell_format='currency')
    renderer.ln()

    renderer.write_merged(0, 1, "Sales Report", cell_format='bold')

    # Verify data was written correctly
    worksheet = provider.worksheet_data
    assert worksheet['cells'][(0, 0)]['value'] == "Product", f"Header cell mismatch: {worksheet['cells'][(0, 0)]}"
    assert worksheet['cells'][(0, 1)]['value'] == "Price", f"Price header mismatch: {worksheet['cells'][(0, 1)]}"
    assert worksheet['cells'][(1, 0)]['value'] == "Widget A", f"Product name mismatch: {worksheet['cells'][(1, 0)]}"
    assert worksheet['cells'][(1, 1)]['value'] == 19.99, f"Price value mismatch: {worksheet['cells'][(1, 1)]}"

    # Verify merged range was created
    assert len(worksheet['merged_ranges']) == 1, f"Expected 1 merged range, got {len(worksheet['merged_ranges'])}"
    assert worksheet['merged_ranges'][0]['data'] == "Sales Report", f"Merged cell data mismatch"

    renderer.close()
    assert provider.workbook_data['closed'] is True, "Workbook should be closed"

    print("✓ Basic XLSX rendering test passed")


def test_table_view_xlsx_integration():
    """Test TableView integration with XLSX renderer"""
    print("\nTesting TableView XLSX integration...")

    data = {
        "Q1": {'Revenue': 1000, 'Costs': 600},
        "Q2": {'Revenue': 1200, 'Costs': 700},
        "Q3": {'Revenue': 1100, 'Costs': 650}
    }

    table_view = TableView(
        data=data,
        headers=['Revenue', 'Costs'],
        title_caption="Quarter",
        line_totals=True,
        vertical_totals=True
    )

    provider = TestXLSXProvider()
    renderer = XLSXRenderer(xlsx_provider=provider, filename="test.xlsx", sheet_name="Report")

    renderer.add_cell_format('header', {'bold': True})
    renderer.add_cell_format('currency', {'num_format': '$#,##0'})

    # Render table
    renderer.write_row_ln(table_view.get_caption_line(), cell_format='header')

    for title, line, total in table_view.iter():
        renderer.write(title)
        renderer.write_row(line, cell_format='currency')
        renderer.write(total, cell_format='header')
        renderer.ln()

    if table_view._vertical_totals:
        renderer.write_row_ln(table_view.get_total_line(), cell_format='header')

    # Verify table structure
    worksheet = provider.worksheet_data
    assert len(worksheet['cells']) >= 16, f"Expected at least 16 cells, got {len(worksheet['cells'])}"

    # Check header row
    assert worksheet['cells'][(0, 0)]['value'] == "Quarter", f"Header mismatch: {worksheet['cells'][(0, 0)]}"
    assert worksheet['cells'][(0, 3)]['value'] == "Загалом", f"Total header mismatch: {worksheet['cells'][(0, 3)]}"

    # Check data integrity
    assert worksheet['cells'][(1, 1)]['value'] == 1000, f"Q1 Revenue mismatch: {worksheet['cells'][(1, 1)]}"
    assert worksheet['cells'][(1, 3)]['value'] == 1600, f"Q1 Total mismatch: {worksheet['cells'][(1, 3)]}"

    # Check totals row
    assert worksheet['cells'][(4, 0)]['value'] == "Всього", f"Totals label mismatch: {worksheet['cells'][(4, 0)]}"
    assert worksheet['cells'][(4, 1)]['value'] == 3300, f"Revenue total mismatch: {worksheet['cells'][(4, 1)]}"

    renderer.close()
    print("✓ TableView XLSX integration test passed")


def test_mock_provider():
    """Test default mock provider functionality"""
    print("\nTesting mock provider...")

    # Test default mock creation
    renderer = XLSXRenderer(filename="mock.xlsx", sheet_name="Test")

    renderer.add_cell_format('bold', {'bold': True})
    renderer.write("Header1", cell_format='bold')
    renderer.write("Header2", cell_format='bold')
    renderer.ln()

    renderer.write("Data1")
    renderer.write("Data2")

    # Test that mock operations work without errors
    renderer.close()

    print("✓ Mock provider test passed")


def main():
    """Run all tests"""
    print("=" * 50)
    print("TESTING XLSX RENDERER")
    print("=" * 50)

    try:
        test_basic_xlsx_rendering()
        test_table_view_xlsx_integration()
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