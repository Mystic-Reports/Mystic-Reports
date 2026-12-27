"""Percentage display: per-measure shares in pivots, 100% stacked bar charts."""

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestPercentageMode(DatavizTestCase):
    """Shares are computed per measure, from the aggregated values."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.field_type = cls.env["ir.model.fields"]._get("res.partner", "type")
        cls.country_us = cls.env.ref("base.us")
        cls.country_fr = cls.env.ref("base.fr")

        # 4 US partners (1 contact, 3 invoice) and 6 FR ones (5 contact,
        # 1 invoice). Every invoice address has latitude 0, so the invoice
        # column sums to zero and exercises an empty base.
        specs = [
            (cls.country_us, "contact", 1, 10.0),
            (cls.country_us, "invoice", 3, 0.0),
            (cls.country_fr, "contact", 5, 4.0),
            (cls.country_fr, "invoice", 1, 0.0),
        ]
        values = []
        for country, partner_type, count, latitude in specs:
            for index in range(count):
                values.append(
                    {
                        "name": f"PCT-{country.code}-{partner_type}-{index}",
                        "country_id": country.id,
                        "type": partner_type,
                        "partner_latitude": latitude,
                    }
                )
        cls.env["res.partner"].create(values)

        # Any database holds unrelated partners, so every widget below is
        # pinned to the records created here
        cls.test_domain = "[('name', 'like', 'PCT-%')]"

    def _pivot(self, measures, with_column=False, dimensions=None, **kwargs):
        """Pivot widget over the test partners, rows grouped by country."""
        if dimensions is None:
            dimensions = [self.field_country]
        values = {
            "name": "Percent Pivot",
            "widget_type": "table",
            "table_mode": "pivot",
            "model_id": self.partner_model.id,
            "domain": self.test_domain,
            "pivot_dimension_ids": [
                (0, 0, {"field_id": field.id, "sequence": (idx + 1) * 10})
                for idx, field in enumerate(dimensions)
            ],
            "pivot_measure_ids": [
                (0, 0, dict(measure, sequence=(idx + 1) * 10))
                for idx, measure in enumerate(measures)
            ],
        }
        if with_column:
            values["pivot_col_field_id"] = self.field_type.id
        values.update(kwargs)
        return self.Widget.create(values)

    def _chart(self, **kwargs):
        """Stacked bar chart of the test partners, country by address type."""
        values = {
            "name": "Percent Chart",
            "widget_type": "chart",
            "chart_type": "bar",
            "model_id": self.partner_model.id,
            "domain": self.test_domain,
            "x_axis_field_id": self.field_country.id,
            "series_field_id": self.field_type.id,
            "y_axis_aggregation": "count",
            "show_stacked": True,
        }
        values.update(kwargs)
        return self.Widget.create(values)

    def _cells_by_country(self, data):
        return {row["row_labels"][0]: row["cells"] for row in data["rows"]}

    def test_percent_of_column_without_column_dimension(self):
        """Without a column dimension the only column is the whole table."""
        widget = self._pivot(
            [{"aggregation": "count", "show_values_as": "pct_col"}],
            pivot_show_col_totals=True,
        )

        data = widget.get_widget_data()

        # 4 of the 10 partners are US, 6 are FR
        self.assertEqual(
            self._cells_by_country(data),
            {
                self.country_us.display_name: [40.0],
                self.country_fr.display_name: [60.0],
            },
        )
        # A share of the column adds up to the whole column
        self.assertEqual(data["col_totals"], [100.0])

    def test_percent_of_row_and_of_total_interleaved(self):
        """Each measure uses its own base, in a table that mixes two modes."""
        widget = self._pivot(
            [
                {"aggregation": "count", "show_values_as": "pct_row"},
                {
                    "aggregation": "sum",
                    "field_id": self.field_latitude.id,
                    "show_values_as": "pct_total",
                },
            ],
            with_column=True,
        )

        data = widget.get_widget_data()

        # Cells run column-major, measure-minor
        self.assertEqual(data["col_raw_values"], ["contact", "invoice"])
        # Counts are shares of their row (4 US, 6 FR partners); latitudes are
        # shares of the whole table (10 US + 20 FR = 30)
        self.assertEqual(
            self._cells_by_country(data),
            {
                self.country_us.display_name: [25.0, 33.33, 75.0, 0.0],
                self.country_fr.display_name: [83.33, 66.67, 16.67, 0.0],
            },
        )

    def test_absolute_measure_untouched_and_empty_base(self):
        """An absolute measure keeps its value; an empty base yields no share."""
        widget = self._pivot(
            [
                {"aggregation": "count", "show_values_as": "absolute"},
                {
                    "aggregation": "sum",
                    "field_id": self.field_latitude.id,
                    "show_values_as": "pct_col",
                },
            ],
            with_column=True,
        )

        data = widget.get_widget_data()

        # Counts stay raw; latitudes are shares of their column, and the
        # invoice column sums to zero so it has no share to split
        self.assertEqual(
            self._cells_by_country(data),
            {
                self.country_us.display_name: [1, 33.33, 3, 0.0],
                self.country_fr.display_name: [5, 66.67, 1, 0.0],
            },
        )
        # The absolute values behind the shares stay available
        absolute = {row["row_labels"][0]: row["cells_absolute"] for row in data["rows"]}
        self.assertEqual(
            absolute,
            {
                self.country_us.display_name: [1, 10.0, 3, 0.0],
                self.country_fr.display_name: [5, 20.0, 1, 0.0],
            },
        )

    def test_subtotal_rows_share_the_same_base(self):
        """A subtotal is the group's share of the base, not its own 100%."""
        widget = self._pivot(
            [{"aggregation": "count", "show_values_as": "pct_total"}],
            dimensions=[self.field_country, self.field_type],
        )

        data = widget.get_widget_data()

        subtotals = [
            row["cells"] for row in data["rows"] if row["hierarchy_meta"]["is_subtotal"]
        ]
        leaves = [
            row["cells"]
            for row in data["rows"]
            if not row["hierarchy_meta"]["is_subtotal"]
        ]
        # One subtotal per country (4 and 6 of 10 partners), four leaf rows
        self.assertEqual(sorted(subtotals), [[40.0], [60.0]])
        self.assertEqual(sorted(leaves), [[10.0], [10.0], [30.0], [50.0]])

    def test_parent_group_share_is_taken_within_the_group(self):
        """A leaf is a share of its parent's subtotal; a top-level row, of
        the column — so the mode answers "what share of this country's
        partners is of each type" rather than "of all partners"."""
        widget = self._pivot(
            [{"aggregation": "count", "show_values_as": "pct_parent"}],
            dimensions=[self.field_country, self.field_type],
        )

        data = widget.get_widget_data()

        subtotals = {
            row["row_labels"][0]: row["cells"]
            for row in data["rows"]
            if row["hierarchy_meta"]["is_subtotal"]
        }
        leaves = {
            tuple(row["hierarchy_meta"]["group_key"]): row["cells"]
            for row in data["rows"]
            if not row["hierarchy_meta"]["is_subtotal"]
        }
        self.assertEqual(
            subtotals, {self.country_us.name: [40.0], self.country_fr.name: [60.0]}
        )
        # 1 of 4 US partners is a contact; 5 of 6 FR ones are
        self.assertEqual(
            leaves,
            {
                (self.country_us.id, "contact"): [25.0],
                (self.country_us.id, "invoice"): [75.0],
                (self.country_fr.id, "contact"): [83.33],
                (self.country_fr.id, "invoice"): [16.67],
            },
        )

    def test_parent_group_share_has_no_totals(self):
        """Down a column every group reads 100% again and across a row the
        bases differ, so neither total is shown; with a single row dimension
        the group is the column."""
        widget = self._pivot(
            [
                {"aggregation": "count", "show_values_as": "pct_parent"},
                {"aggregation": "count", "show_values_as": "pct_col"},
            ],
            with_column=True,
            pivot_show_row_totals=True,
            pivot_show_col_totals=True,
        )
        lone = self._pivot(
            [{"aggregation": "count", "show_values_as": "pct_parent"}],
            with_column=True,
            pivot_show_row_totals=True,
            pivot_show_col_totals=True,
        )

        data = widget.get_widget_data()
        lone_data = lone.get_widget_data()

        for cells in self._cells_by_country(data).values():
            self.assertEqual(cells[0::2], cells[1::2])
        self.assertFalse(lone_data["show_row_totals"])
        self.assertFalse(lone_data["show_col_totals"])
        self.assertEqual(lone_data["row_totals"], [])
        self.assertEqual(lone_data["col_totals"], [])

    def test_matching_share_is_taken_within_each_cell(self):
        """% Matching divides a cell's matching records by its records; a
        subtotal, a total and the grand total are the share of their parts,
        not a sum or mean of percentages."""
        # One partner of each country and type is number 0: 1 of 1 US
        # contact, 1 of 3 US invoice addresses, 1 of 5 FR contacts, 1 of 1
        # FR invoice address
        share = {
            "aggregation": "share",
            "condition": "[('name', 'like', '-0')]",
            "title": "First",
        }
        widget = self._pivot(
            [{"aggregation": "count"}, share],
            with_column=True,
            pivot_show_row_totals=True,
            pivot_show_col_totals=True,
        )

        data = widget.get_widget_data()

        cells = self._cells_by_country(data)
        self.assertEqual(cells[self.country_us.name], [1, 100.0, 3, 33.33])
        self.assertEqual(cells[self.country_fr.name], [5, 20.0, 1, 100.0])
        # 2 of 4 US partners, 2 of 6 FR ones; not 66.67 and 60.0
        totals = {
            row["row_labels"][0]: total
            for row, total in zip(data["rows"], data["row_totals"], strict=True)
        }
        self.assertEqual(totals[self.country_us.name], [4, 50.0])
        self.assertEqual(totals[self.country_fr.name], [6, 33.33])
        self.assertEqual(data["col_totals"], [6, 33.33, 4, 50.0])
        self.assertEqual(data["grand_total"], [10, 40.0])
        # The parts behind each share, for the tooltip
        us_row = next(
            row for row in data["rows"] if row["row_labels"][0] == self.country_us.name
        )
        self.assertEqual(us_row["cells_ratio"], [None, [1, 1], None, [1, 3]])

        # Grouped by country and type, a country's subtotal is its share
        nested = self._pivot(
            [share], dimensions=[self.field_country, self.field_type]
        ).get_widget_data()
        subtotals = {
            row["row_labels"][0]: row["cells"]
            for row in nested["rows"]
            if row["hierarchy_meta"]["is_subtotal"]
        }
        self.assertEqual(
            subtotals, {self.country_us.name: [50.0], self.country_fr.name: [33.33]}
        )

        # Its drilldown opens the matching records of the cell
        action = widget.dashboard_drilldown(
            {
                "row_values": us_row["raw_values"],
                "col_value": "invoice",
                "measure_idx": 1,
            }
        )
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(opened.mapped("name"), ["PCT-US-invoice-0"])

    def test_condition_cannot_reach_a_record(self):
        """A record in the condition's context would let a widget editor run
        any method as superuser; the current user is there as uid only."""
        escalation = "[('id', 'in', user.sudo().env['res.users'].search([]).ids)]"
        with self.assertRaises(ValidationError):
            self._pivot([{"aggregation": "count", "condition": escalation}])

        widget = self._pivot(
            [{"aggregation": "count", "condition": "[('create_uid', '=', uid)]"}]
        )
        self.assertEqual(
            sum(row["cells"][0] for row in widget.get_widget_data()["rows"]), 10
        )

    def test_matching_share_needs_a_condition(self):
        for condition in (False, "[]"):
            with self.assertRaises(ValidationError):
                self._pivot([{"aggregation": "share", "condition": condition}])
        with self.assertRaises(ValidationError):
            self._pivot([{"aggregation": "count", "condition": "1"}])

    def test_totals_only_along_the_share_base(self):
        """A share totals along its own base; the other total is dropped."""
        by_column = self._pivot(
            [{"aggregation": "count", "show_values_as": "pct_col"}],
            with_column=True,
            pivot_show_row_totals=True,
            pivot_show_col_totals=True,
        )
        by_total = self._pivot(
            [{"aggregation": "count", "show_values_as": "pct_total"}],
            with_column=True,
            pivot_show_row_totals=True,
            pivot_show_col_totals=True,
        )

        column_data = by_column.get_widget_data()
        total_data = by_total.get_widget_data()

        # Summing column shares across columns would read 133%, not a total
        self.assertFalse(column_data["show_row_totals"])
        self.assertEqual(column_data["row_totals"], [])
        self.assertEqual(column_data["col_totals"], [100.0, 100.0])
        # Shares of the whole table add up along both axes
        self.assertEqual(total_data["col_totals"], [60.0, 40.0])
        self.assertEqual(sorted(total_data["row_totals"]), [[40.0], [60.0]])
        self.assertEqual(total_data["grand_total"], [100.0])

    def test_totals_are_taken_per_measure(self):
        """Beside a count, a share is totalled on its own and only along its
        base; the count's totals are untouched by it."""
        widget = self._pivot(
            [
                {"aggregation": "count", "show_values_as": "absolute"},
                {"aggregation": "count", "show_values_as": "pct_row"},
            ],
            with_column=True,
            pivot_show_row_totals=True,
            pivot_show_col_totals=True,
        )

        data = widget.get_widget_data()

        self.assertEqual(data["measure_labels"], ["Count", "Count (% of row)"])
        # 4 US and 6 FR partners; every row's shares add up to 100%
        self.assertEqual(sorted(data["row_totals"]), [[4.0, 100.0], [6.0, 100.0]])
        # 6 contacts, 4 invoice addresses; row shares have no column total
        self.assertEqual(data["col_totals"], [6.0, None, 4.0, None])
        self.assertEqual(data["grand_total"], [10.0, 100.0])

    def test_minimum_and_average_totals(self):
        """A minimum over groups is the least of theirs; an average over
        groups is the average of their records, not of their averages."""
        widget = self._pivot(
            [
                {"aggregation": "min", "field_id": self.field_latitude.id},
                {"aggregation": "avg", "field_id": self.field_latitude.id},
            ],
            with_column=True,
            pivot_show_row_totals=True,
            pivot_show_col_totals=True,
        )

        data = widget.get_widget_data()

        # Latitude: 10 for the US contact, 4 for each of the 5 FR contacts,
        # 0 for every invoice address
        totals = dict(
            zip(self._cells_by_country(data), data["row_totals"], strict=True)
        )
        self.assertEqual(totals[self.country_us.name], [0.0, 2.5])
        self.assertEqual(totals[self.country_fr.name], [0.0, 3.33])
        self.assertEqual(data["col_totals"], [4.0, 5.0, 0.0, 0.0])
        self.assertEqual(data["grand_total"], [0.0, 3.0])

        # A country's subtotal averages its partners, not its address types
        nested = self._pivot(
            [
                {"aggregation": "min", "field_id": self.field_latitude.id},
                {"aggregation": "avg", "field_id": self.field_latitude.id},
            ],
            dimensions=[self.field_country, self.field_type],
        ).get_widget_data()
        subtotals = {
            row["row_labels"][0]: row["cells"]
            for row in nested["rows"]
            if row["hierarchy_meta"]["is_subtotal"]
        }
        self.assertEqual(
            subtotals,
            {self.country_us.name: [0.0, 2.5], self.country_fr.name: [0.0, 3.33]},
        )

    def test_condition_on_any_measure(self):
        """A measure with a condition aggregates the records it matches; an
        empty cell does not count as a zero in a minimum's total."""
        contacts = "[('type', '=', 'contact')]"
        latitude = self.field_latitude.id
        widget = self._pivot(
            [
                {"aggregation": "count"},
                {"aggregation": "count", "condition": contacts},
                {"aggregation": "avg", "field_id": latitude, "condition": contacts},
                {
                    "aggregation": "min",
                    "field_id": latitude,
                    "condition": "[('partner_latitude', '>', 0)]",
                },
            ],
            pivot_show_col_totals=True,
        )

        data = widget.get_widget_data()

        cells = self._cells_by_country(data)
        self.assertEqual(cells[self.country_us.name], [4, 1, 10.0, 10.0])
        self.assertEqual(cells[self.country_fr.name], [6, 5, 4.0, 4.0])
        # 6 contacts averaging 5.0; the least positive latitude is 4
        self.assertEqual(data["col_totals"], [10, 6, 5.0, 4.0])
        self.assertEqual(
            [header[0] for header in data["col_headers"]][:2],
            ["Count", "Count (filtered)"],
        )
        us_row = next(
            row for row in data["rows"] if row["row_labels"][0] == self.country_us.name
        )
        action = widget.dashboard_drilldown(
            {"row_values": us_row["raw_values"], "measure_idx": 2}
        )
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(opened.mapped("type"), ["contact"])

        with_empty_cell = self._pivot(
            [
                {
                    "aggregation": "min",
                    "field_id": latitude,
                    "condition": "[('partner_latitude', '>', 0)]",
                }
            ],
            with_column=True,
            pivot_show_row_totals=True,
            pivot_show_col_totals=True,
        ).get_widget_data()
        # No invoice address has a positive latitude: an empty cell, read as
        # 0 but not taken as one by the totals
        self.assertEqual(sorted(with_empty_cell["row_totals"]), [[4.0], [10.0]])
        self.assertEqual(with_empty_cell["col_totals"], [4.0, 0.0])
        self.assertEqual(with_empty_cell["grand_total"], [4.0])

    def test_measure_headers_name_the_share_base(self):
        """Measures over the same field are told apart by their header."""
        widget = self._pivot(
            [
                {"aggregation": "count", "show_values_as": "absolute"},
                {"aggregation": "count", "show_values_as": "pct_col"},
                {"aggregation": "count", "show_values_as": "pct_row"},
                {"aggregation": "count", "show_values_as": "pct_total"},
                {"aggregation": "count", "show_values_as": "pct_parent"},
            ],
            with_column=True,
        )

        data = widget.get_widget_data()

        self.assertEqual(data["col_raw_values"], ["contact", "invoice"])
        self.assertEqual(
            [header[1] for header in data["col_headers"]],
            [
                "Count",
                "Count (% of column)",
                "Count (% of row)",
                "Count (% of total)",
                "Count (% of parent group)",
            ]
            * 2,
        )

    def test_without_row_dimensions_a_pivot_is_one_row_of_every_record(self):
        """Its shares are of the row and of the table, one total along it
        and none under it, which would repeat it."""
        measures = [
            {"aggregation": "count"},
            {"aggregation": "count", "show_values_as": "pct_row"},
            {"aggregation": "sum", "field_id": self.field_latitude.id},
        ]
        by_type = self._pivot(measures, with_column=True, dimensions=[])
        alone = self._pivot(measures[::2], dimensions=[])

        data = by_type.get_widget_data()
        self.assertEqual(data["row_headers"], [])
        # 6 contacts at latitudes 10 + 5 * 4, 4 invoice addresses at 0
        self.assertEqual(
            [(row["row_labels"], row["cells"]) for row in data["rows"]],
            [([], [6, 60.0, 30.0, 4, 40.0, 0.0])],
        )
        self.assertEqual(data["row_totals"], [[10, 100.0, 30.0]])
        self.assertFalse(data["show_col_totals"])

        action = by_type.dashboard_drilldown(
            {"row_values": [], "col_value": "invoice", "measure_idx": 0}
        )
        self.assertEqual(
            self.env["res.partner"].search_count(action["domain"]),
            4,
        )

        self.assertEqual(alone.get_widget_data()["rows"][0]["cells"], [10, 30.0])
        alone.domain = "[('id', '=', 0)]"
        self.assertEqual(alone.get_widget_data()["rows"][0]["cells"], [0, 0.0])
        # No value of the column either, and the measures are still listed
        by_type.domain = "[('id', '=', 0)]"
        data = by_type.get_widget_data()
        self.assertEqual([row["cells"] for row in data["rows"]], [[]])
        self.assertEqual(data["row_totals"], [[0, 0, 0]])

    def test_a_share_that_is_always_whole_without_rows_is_refused(self):
        """Every record is in the only row: it is 100% of its column, and
        without a column of the row and the table too. The form's preview,
        which saves nothing, says so as well."""
        for share, with_column in [
            ("pct_col", True),
            ("pct_parent", True),
            ("pct_col", False),
            ("pct_parent", False),
            ("pct_row", False),
            ("pct_total", False),
        ]:
            measure = {"aggregation": "count", "show_values_as": share}
            with self.subTest(share=share, with_column=with_column):
                widget = self._pivot([measure], with_column=with_column)
                with self.assertRaises(ValidationError) as refusal:
                    widget.pivot_dimension_ids = [(5,)]
                preview = self.Widget.dashboard_preview(
                    {
                        "widget_type": "table",
                        "table_mode": "pivot",
                        "model_id": self.partner_model.id,
                        "domain": self.test_domain,
                        "pivot_col_field_id": with_column and self.field_type.id,
                        "pivot_measure_ids": [(0, 0, measure)],
                    }
                )
                self.assertEqual(preview.get("error"), str(refusal.exception))

    def test_measures_in_rows_keep_the_order_of_the_figures(self):
        """The table is told to draw its measures in rows; its figures come
        as they do for columns, since drill-downs and shades go by index."""
        measures = [
            {"aggregation": "count"},
            {"aggregation": "count", "show_values_as": "pct_col"},
        ]
        in_columns = self._pivot(measures, with_column=True).get_widget_data()
        in_rows = self._pivot(
            measures, with_column=True, pivot_measures_in="rows"
        ).get_widget_data()

        self.assertEqual(in_columns.pop("measures_in"), "columns")
        self.assertEqual(in_rows.pop("measures_in"), "rows")
        self.assertEqual(in_rows, in_columns)

    def test_lone_measure_is_named_only_when_it_is_a_share(self):
        """A single share says what it is a share of; an absolute one needn't."""
        share = self._pivot(
            [{"aggregation": "count", "show_values_as": "pct_total"}],
            with_column=True,
        )
        absolute = self._pivot(
            [{"aggregation": "count", "show_values_as": "absolute"}],
            with_column=True,
        )

        share_headers = share.get_widget_data()["col_headers"]
        absolute_headers = absolute.get_widget_data()["col_headers"]

        self.assertEqual(
            [header[1] for header in share_headers],
            ["Count (% of total)"] * 2,
        )
        # The column value alone still identifies an absolute measure
        self.assertEqual([len(header) for header in absolute_headers], [1, 1])

    def test_measure_headers_setting_overrides_the_rule(self):
        """A lone titled measure loses its header row on Never; a lone plain
        one gains it on Always; several measures keep theirs regardless."""
        titled = self._pivot(
            [{"aggregation": "count", "title": "К-сть"}],
            with_column=True,
            pivot_measure_headers="never",
        )
        plain = self._pivot(
            [{"aggregation": "count"}],
            with_column=True,
            pivot_measure_headers="always",
        )
        two = self._pivot(
            [{"aggregation": "count"}, {"aggregation": "count", "title": "Ще"}],
            with_column=True,
            pivot_measure_headers="never",
        )

        self.assertEqual(
            [len(header) for header in titled.get_widget_data()["col_headers"]],
            [1, 1],
        )
        self.assertEqual(
            [header[1] for header in plain.get_widget_data()["col_headers"]],
            ["Count", "Count"],
        )
        self.assertEqual(
            [header[1] for header in two.get_widget_data()["col_headers"]],
            ["Count", "Ще"] * 2,
        )

    def test_titles_replace_derived_headers(self):
        """A configured title is the header, derived wording and all."""
        widget = self._pivot(
            [
                {"aggregation": "count", "show_values_as": "pct_col", "title": "%"},
                {"aggregation": "count"},
            ],
            with_column=True,
        )
        widget.pivot_dimension_ids.title = "Результат"

        data = widget.get_widget_data()

        self.assertEqual(data["row_headers"], ["Результат"])
        # The share qualifier is part of what a title replaces
        self.assertEqual(
            [header[1] for header in data["col_headers"]],
            ["%", "Count"] * 2,
        )

    def test_simple_table_titles(self):
        """Simple table columns are titled the same way."""
        widget = self.Widget.create(
            {
                "name": "Titled Columns",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": self.partner_model.id,
                "domain": self.test_domain,
                "table_field_ids": [
                    (0, 0, {"field_id": self.field_name.id, "title": "Хто"}),
                    (0, 0, {"field_id": self.field_country.id, "sequence": 20}),
                ],
            }
        )

        data = widget.get_widget_data()

        self.assertEqual(data["col_headers"], ["Хто", "Country"])

    def test_empty_dimension_values_are_named(self):
        """Records with nothing set are a named group, not a blank one."""
        self.env["res.partner"].create(
            [
                {"name": "PCTNULL-1", "type": "contact"},
                {"name": "PCTNULL-2", "type": "invoice"},
            ]
        )
        domain = "[('name', 'like', 'PCTNULL-%')]"
        pivot = self._pivot([{"aggregation": "count"}], domain=domain)
        chart = self._chart(
            domain=domain,
            x_axis_field_id=self.field_type.id,
            series_field_id=self.field_country.id,
        )

        pivot_rows = pivot.get_widget_data()["rows"]
        chart_datasets = chart.get_widget_data()["datasets"]

        self.assertEqual([row["row_labels"][0] for row in pivot_rows], ["Not set"])
        self.assertEqual([dataset["label"] for dataset in chart_datasets], ["Not set"])

    def test_boolean_dimension_groups_read_yes_no(self):
        """A boolean False is "No" — it is a value, not a missing one."""
        self.env["res.partner"].create(
            [
                {"name": "PCTBOOL-company", "is_company": True},
                {"name": "PCTBOOL-person", "is_company": False},
            ]
        )
        field_is_company = self.env["ir.model.fields"]._get("res.partner", "is_company")
        pivot = self._pivot(
            [{"aggregation": "count"}],
            dimensions=[field_is_company],
            domain="[('name', 'like', 'PCTBOOL-%')]",
        )
        chart = self._chart(
            domain="[('name', 'like', 'PCTBOOL-%')]",
            x_axis_field_id=self.field_type.id,
            series_field_id=field_is_company.id,
        )

        pivot_rows = pivot.get_widget_data()["rows"]
        chart_datasets = chart.get_widget_data()["datasets"]

        self.assertEqual(
            sorted(row["row_labels"][0] for row in pivot_rows), ["No", "Yes"]
        )
        self.assertEqual(
            sorted(dataset["label"] for dataset in chart_datasets), ["No", "Yes"]
        )

    def test_chart_100_percent_stacking(self):
        """Each bar is split into shares of its own category."""
        widget = self._chart(show_stacked_100=True)

        data = widget.get_widget_data()

        self.assertEqual(data["value_format"], "percent")
        by_series = {
            dataset["raw_series_value"]: dataset for dataset in data["datasets"]
        }
        self.assertEqual(sorted(by_series), ["contact", "invoice"])
        for index in range(len(data["labels"])):
            self.assertEqual(
                round(sum(dataset["data"][index] for dataset in data["datasets"]), 2),
                100.0,
            )
        # 3 of the 4 US partners and 1 of the 6 FR ones are invoice addresses
        self.assertEqual(sorted(by_series["invoice"]["data"]), [16.67, 75.0])
        self.assertEqual(sorted(by_series["invoice"]["data_absolute"]), [1, 3])

    def test_plain_stacking_stays_absolute(self):
        """Stacking on its own does not normalize anything."""
        widget = self._chart()

        data = widget.get_widget_data()

        self.assertNotIn("value_format", data)
        counts = sorted(
            value for dataset in data["datasets"] for value in dataset["data"]
        )
        self.assertEqual(counts, [1, 1, 3, 5])
        for dataset in data["datasets"]:
            self.assertNotIn("data_absolute", dataset)

    def test_percent_rejected_for_average(self):
        """A share of a total of averages would be meaningless."""
        with self.assertRaises(ValidationError):
            self._pivot(
                [
                    {
                        "aggregation": "avg",
                        "field_id": self.field_latitude.id,
                        "show_values_as": "pct_total",
                    }
                ]
            )

    def test_measure_decimals_reach_the_table(self):
        widget = self._pivot(
            [
                {
                    "aggregation": "avg",
                    "field_id": self.field_latitude.id,
                    "decimals": "0",
                },
                {"aggregation": "count"},
            ]
        )

        data = widget.get_widget_data()

        self.assertEqual(
            [measure["decimals"] for measure in data["measure_formats"]],
            ["0", None],
        )
