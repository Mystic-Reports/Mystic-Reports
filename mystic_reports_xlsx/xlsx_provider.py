"""
Abstract interface for XLSX providers.
This allows mystic-reports to work with different XLSX libraries.
"""

import abc
from typing import Any, Dict, Optional


class AbstractXLSXProvider(abc.ABC):
    """
    Abstract base class for XLSX providers.

    Users should implement this interface to provide their own XLSX
    integration (e.g., using xlsxwriter, openpyxl, or custom solutions).
    """

    @abc.abstractmethod
    def create_workbook(self, filename: Optional[str] = None) -> Any:
        """
        Create a new workbook.

        Args:
            filename: Optional filename for the workbook

        Returns:
            Workbook object
        """
        pass

    @abc.abstractmethod
    def get_worksheet(self, workbook: Any, sheet_name: str) -> Any:
        """
        Get or create a worksheet in the workbook.

        Args:
            workbook: The workbook object
            sheet_name: Name of the worksheet

        Returns:
            Worksheet object
        """
        pass

    @abc.abstractmethod
    def add_format(self, workbook: Any, format_dict: Dict[str, Any]) -> Any:
        """
        Create a format object for the workbook.

        Args:
            workbook: The workbook object
            format_dict: Dictionary containing format properties

        Returns:
            Format object
        """
        pass

    @abc.abstractmethod
    def write_cell(self, worksheet: Any, row: int, col: int, value: Any, cell_format: Any = None) -> None:
        """
        Write a value to a cell.

        Args:
            worksheet: The worksheet object
            row: Row index
            col: Column index
            value: Value to write
            cell_format: Optional format object
        """
        pass

    @abc.abstractmethod
    def write_row(self, worksheet: Any, row: int, col: int, values: list, cell_format: Any = None) -> None:
        """
        Write a row of values.

        Args:
            worksheet: The worksheet object
            row: Row index
            col: Starting column index
            values: List of values to write
            cell_format: Optional format object
        """
        pass

    @abc.abstractmethod
    def merge_range(self, worksheet: Any, first_row: int, first_col: int,
                   last_row: int, last_col: int, data: Any, cell_format: Any = None) -> None:
        """
        Merge a range of cells and write data.

        Args:
            worksheet: The worksheet object
            first_row: First row of the range
            first_col: First column of the range
            last_row: Last row of the range
            last_col: Last column of the range
            data: Data to write in merged cell
            cell_format: Optional format object
        """
        pass

    @abc.abstractmethod
    def close_workbook(self, workbook: Any) -> None:
        """
        Close/save the workbook.

        Args:
            workbook: The workbook object to close
        """
        pass


class MockXLSXProvider(AbstractXLSXProvider):
    """
    Mock implementation for testing and development.
    """

    def __init__(self):
        self.workbooks = []
        self.data = {}

    def create_workbook(self, filename: Optional[str] = None) -> Dict[str, Any]:
        """Mock workbook creation."""
        workbook = {
            'filename': filename,
            'worksheets': {},
            'formats': [],
            'closed': False
        }
        self.workbooks.append(workbook)
        print(f"Mock: Created workbook {filename or 'in-memory'}")
        return workbook

    def get_worksheet(self, workbook: Dict[str, Any], sheet_name: str) -> Dict[str, Any]:
        """Mock worksheet creation."""
        if sheet_name not in workbook['worksheets']:
            worksheet = {
                'name': sheet_name,
                'cells': {},
                'merged_ranges': []
            }
            workbook['worksheets'][sheet_name] = worksheet
            print(f"Mock: Created worksheet '{sheet_name}'")
        return workbook['worksheets'][sheet_name]

    def add_format(self, workbook: Dict[str, Any], format_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Mock format creation."""
        format_obj = {'properties': format_dict, 'id': len(workbook['formats'])}
        workbook['formats'].append(format_obj)
        return format_obj

    def write_cell(self, worksheet: Dict[str, Any], row: int, col: int, value: Any, cell_format: Any = None) -> None:
        """Mock cell writing."""
        worksheet['cells'][(row, col)] = {
            'value': value,
            'format': cell_format
        }

    def write_row(self, worksheet: Dict[str, Any], row: int, col: int, values: list, cell_format: Any = None) -> None:
        """Mock row writing."""
        for i, value in enumerate(values):
            self.write_cell(worksheet, row, col + i, value, cell_format)

    def merge_range(self, worksheet: Dict[str, Any], first_row: int, first_col: int,
                   last_row: int, last_col: int, data: Any, cell_format: Any = None) -> None:
        """Mock cell merging."""
        merge_info = {
            'range': (first_row, first_col, last_row, last_col),
            'data': data,
            'format': cell_format
        }
        worksheet['merged_ranges'].append(merge_info)
        # Also write the data to the first cell
        self.write_cell(worksheet, first_row, first_col, data, cell_format)

    def close_workbook(self, workbook: Dict[str, Any]) -> None:
        """Mock workbook closing."""
        workbook['closed'] = True
        filename = workbook.get('filename', 'in-memory')
        print(f"Mock: Closed workbook {filename}")