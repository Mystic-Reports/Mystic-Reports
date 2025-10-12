"""Data preparation layer for tabular report structures.

TableView transforms raw data dictionaries into structured table representations
with headers, totals, and ordering. It handles the "what data goes where" logic
before rendering, providing a clean interface for generators to work with.

TableView operates on data dictionaries, applying structure (headers, row/column
totals, sorting) and exposing iteration methods that generators use to build
reports. It bridges the gap between raw domain data and the cell-by-cell
rendering process, keeping generators focused on layout rather than data wrangling.
"""

import json
import logging
from collections import defaultdict
from functools import cached_property
from numbers import Number
from typing import Protocol, runtime_checkable


@runtime_checkable
class ColumnType(Protocol):
    id: int
    name: str


class TableViewError(Exception):
    pass


class TableView:
    def __init__(
        self,
        data,
        headers,
        title_caption=None,
        ordering=None,
        line_totals=False,
        vertical_totals=False,
    ):
        self._data = data
        self._headers = headers
        self._title_caption = title_caption
        self._ordering = ordering
        self._line_totals = line_totals
        self._vertical_totals = vertical_totals

    @cached_property
    def header_ids(self):
        return [i.id if isinstance(i, ColumnType) else i for i in self._headers]

    @cached_property
    def headers(self):
        return [i.name if isinstance(i, ColumnType) else i for i in self._headers]

    def get_caption_line(self):
        return (
            [self._title_caption]
            + self.headers
            + (["Загалом"] if self._line_totals else [])
        )

    @cached_property
    def totals(self):
        out = defaultdict(int)
        for line in self.values():
            for name in self.header_ids:
                try:
                    out[name] += line[name]
                except TypeError:
                    out[name] = None
        return [out[i] for i in self.header_ids]

    def get_total_line(self):
        """
        Column totals
        """

        total = []
        if self._line_totals:
            total = [sum([i for i in self.totals if i])]
        return ["Всього"] + self.totals + total

    @cached_property
    def width(self):
        return len(self._headers)

    @cached_property
    def height(self) -> int:
        return len(self.keys())

    def keys(self):
        return self._data.keys()

    def values(self):
        return self._data.values()

    def items(self):
        return self._data.items()

    @cached_property
    def ordered_titles(self):
        if self._ordering is None:
            _func = lambda x: x  # noqa: E731
        elif self._ordering == "asc":
            _func = lambda x: sorted(x)  # noqa: E731
        elif self._ordering == "desc":
            _func = lambda x: sorted(x, reverse=True)  # noqa: E731
        else:
            _func = self._ordering
        return _func(self.items())

    def ordered_line(self, line):
        try:
            return [line[c] for c in self.header_ids]

        except Exception as e:
            logging.error(
                "%s (%s): failed to find %s in %s",
                self,
                self._title_caption,
                self.header_ids,
                line,
            )
            raise e

    def __iter__(self):
        for title, line in self.ordered_titles:
            yield title, self.ordered_line(line)

    def iter(self, zero_as_space=False):
        for title, line in self:
            if zero_as_space:
                line = [i or None for i in line]
            if self._line_totals:
                total = sum([i for i in line if isinstance(i, Number)])
            else:
                total = None
            yield title, line, total

    def __add__(self, other: "TableView") -> "TableView":
        """
        We expect that some line of table can be represented by empty dictionaries.
        Also, we expect that table can have different number of lines
        """
        new_data = {}
        for line_title, line in self._data.items():
            # for case when the whole line is an empty dictionary
            new_data[line_title] = defaultdict(int)
            for column_name, value in line.items():
                new_data[line_title][column_name] += value or 0
        for line_title, line in other._data.items():
            if line_title not in new_data:
                new_data[line_title] = defaultdict(int)
            for column_name, value in line.items():
                new_data[line_title][column_name] += value or 0

        return TableView(
            new_data,
            self._headers,
            self._title_caption,
            self._ordering,
            self._line_totals,
            self._vertical_totals,
        )

    def __getitem__(self, name):
        return self._data[name]

    def toDict(self):
        lines = [
            {"title": title, "data": line, "total": total}
            for title, line, total in self.iter()
        ]
        column_totals = self.get_total_line()
        total = None
        if self._line_totals:
            _, *column_totals, total = column_totals
        else:
            _, *column_totals = column_totals

        return {
            "titles": self.headers,  # column titles for cells
            "lines": lines,
            "column_totals": column_totals,  # Just list of totals for each col title
            "total": total,
        }

    def toJSON(self):
        return json.dumps(self.toDict())


class TableViewJoined(TableView):
    def __init__(self, table_views: dict, title_caption=None):

        tv = list(table_views.values())[0]
        self._title_caption = title_caption
        self._ordering = None
        self._line_totals = False
        self._vertical_totals = False
        self._data = []
        self._headers = []

        for name, tv in table_views.items():
            for title, line, total in tv.iter():
                self._data.append(
                    (name, [title] + line + ([total] if total is not None else []))
                )
                if tv._vertical_totals:
                    self._data.append((name, tv.get_total_line()))

        self._headers = tv.get_caption_line()

    @cached_property
    def header_ids(self):
        return list(range(len(self._headers)))

    def keys(self):
        return [k for k, v in self._data]

    def values(self):
        return [v for k, v in self._data]

    def items(self):
        return self._data

    def __getitem__(self, key):
        if type(key) is str:
            titles = [i[0] for i in self]
            if titles.count(key) == 1:
                return self._data[titles.index(key)][1]
            elif titles.count(key) == 0:
                raise Exception(f"Index {key} not found")
            else:
                raise Exception(f"Amibigous key {key} not found")
        return self._data[key][1]


class TableViewJoinedLeft(TableViewJoined):
    def __init__(self, table_views: dict, title_caption=None):

        tv = list(table_views.values())[0]
        table_keys = list(tv.keys())
        self._title_caption = title_caption
        self._ordering = None
        self._line_totals = False
        self._vertical_totals = False
        self._data = []
        self._headers = []

        _data = [[tv._title_caption, []]]
        for _ in range(tv.height):
            _data.append([None, []])

        vertical_totals = []
        vertical_totals_caption = None
        for name, tv in table_views.items():
            if list(tv.keys()) != table_keys:
                raise TableViewError(
                    f"Number of lines differs: {table_keys} vs {list(tv.keys())}"
                )

            _data[0][1] += tv.get_caption_line()[1:]
            for i, (title, line, totals) in enumerate(tv.iter()):
                _data[i + 1][0] = _data[i + 1][0] or title
                _data[i + 1][1] += line
                if tv._line_totals:
                    _data[i + 1][1] += [totals]
            if tv._vertical_totals:
                vertical_totals_caption = tv.get_total_line()[0]
                vertical_totals += tv.get_total_line()[1:]
            self._headers += [name] * len(tv.get_caption_line()[1:])
        if vertical_totals:
            _data.append([vertical_totals_caption, vertical_totals])
        self._data = _data
