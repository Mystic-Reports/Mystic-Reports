"""Business logic layer for report generation.

Generators contain all report-specific business logic:
which data to display, how to structure it, which formats
to apply, and the overall layout composition.

A generator receives data and a renderer, then calls renderer methods
(write, write_row, write_merged) to build the report structure. The same
generator works with XLSXRenderer for Excel or GoogleSheetRenderer for
Google Sheets without modification.
"""

import abc
import datetime


class FormatNonDefinedException(Exception):
    pass


class AbstractReportGenerator(abc.ABC):
    def __init__(self, renderer, data):
        self._renderer = renderer
        self._data = data

        self._register_cell_formats()

    @property
    def renderer(self):
        return self._renderer

    @property
    def data(self):
        return self._data

    @abc.abstractmethod
    def _register_cell_formats(self):
        """Should be redefined in super classes to register all required formats"""

    def require_format(self, name):
        """Ensure that format with specified name is defined on renderer"""
        if name not in self.renderer.cell_formats:
            raise FormatNonDefinedException("Cell format '%s' is not defined!" % name)

    @abc.abstractmethod
    def generate_data(self):
        pass

    def _render_single_table(
        self,
        block_name,
        table_view,
        offset=0,
        zero_as_space=False,
        row_formats=None,
    ):
        with self.renderer.keep_layer_column(offset, block_name):
            self.renderer.write_row_ln(
                table_view.get_caption_line(),
                cell_format="bold",
            )
            for title, line, total in table_view.iter(zero_as_space=zero_as_space):
                if type(title) in (datetime.date, datetime.datetime):
                    self.renderer.write(title, cell_format="date")
                else:
                    self.renderer.write(title)

                self.renderer.write_row(line, row_formats=row_formats)
                self.renderer.write_ln(total, cell_format="bold")

            if table_view._vertical_totals:
                self.renderer.write_row_ln(
                    table_view.get_total_line(),
                    # TODO: how to understand if there is absent style for Total?
                    row_formats=row_formats,
                )
