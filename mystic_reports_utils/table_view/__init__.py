"""Table view data structures.

This submodule provides TableView classes for structuring tabular data
before rendering, handling headers, totals, ordering, and data transformations.
"""

from .table_view import (
    ColumnType,
    TableView,
    TableViewError,
    TableViewJoined,
    TableViewJoinedLeft,
)

__all__ = [
    "ColumnType",
    "TableView",
    "TableViewError",
    "TableViewJoined",
    "TableViewJoinedLeft",
]
