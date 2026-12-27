"""A pivot's distinct count: how many different values of a many2one its
records hold, in every cell, subtotal and total. No figure is the sum of the
ones under it: a company with contacts in two rows counts once in their
total."""

from datetime import datetime

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestPivotDistinctCount(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Widget = cls.env["mystic.dashboard.widget"]
        fields_of = cls.env["ir.model.fields"]
        cls.field_type = fields_of._get("res.partner", "type")
        cls.field_parent = fields_of._get("res.partner", "parent_id")
        ua, de, pl = (cls.env.ref(f"base.{code}") for code in ("ua", "de", "pl"))
        cls.ua = ua
        cls.companies = cls.env["res.partner"].create(
            [{"name": f"DC {name}", "is_company": True} for name in "ABC"]
        )
        a, b, c = cls.companies
        # Company, address type and country of each contact: A has contacts
        # in two types and two countries, C in two of each, B in one
        cls.contacts = cls.env["res.partner"].create(
            [
                {
                    "name": f"DC contact {index}",
                    "parent_id": company.id if company else False,
                    "type": partner_type,
                    "country_id": country.id,
                }
                for index, (company, partner_type, country) in enumerate(
                    [
                        (a, "contact", ua),
                        (a, "invoice", ua),
                        (a, "contact", de),
                        (b, "contact", ua),
                        (b, "contact", ua),
                        (c, "delivery", pl),
                        (c, "delivery", de),
                        (c, "invoice", pl),
                        # No company: nothing to count
                        (None, "contact", ua),
                    ]
                )
            ]
        )
        cls.type_labels = dict(
            cls.env["res.partner"]._fields["type"]._description_selection(cls.env)
        )

    def _pivot(self, rows, measures=None, column=None, **values):
        """A pivot of the contacts; it counts their companies by default.

        :param rows: the row dimensions' values
        :param column: the column field, an ``ir.model.fields`` record
        """
        if measures is None:
            measures = [
                {"aggregation": "count_distinct", "field_id": self.field_parent.id}
            ]
        return self.Widget.create(
            {
                "name": "Companies",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.partner_model.id,
                "domain": f"[('id', 'in', {self.contacts.ids})]",
                "pivot_dimension_ids": [
                    Command.create({"sequence": index, **row})
                    for index, row in enumerate(rows)
                ],
                "pivot_col_field_id": column.id if column else False,
                "pivot_measure_ids": [
                    Command.create({"sequence": index, **measure})
                    for index, measure in enumerate(measures)
                ],
                **values,
            }
        )

    def _set(self, values, **line):
        """A group set of one line: selection values of the address type, or
        countries."""
        if isinstance(values, str):
            target = {
                "target_type": "selection",
                "model_id": self.partner_model.id,
                "field_id": self.field_type.id,
            }
            line = {"selection_value": values, **line}
        else:
            target = {
                "target_type": "many2one",
                "model_id": self.env["ir.model"]._get("res.country").id,
            }
            line = {"record_id": values.id, **line}
        return self.env["dataviz.group.set"].create(
            {"name": "DC set", **target, "line_ids": [Command.create(line)]}
        )

    def _grid(self, data):
        """The table as ``{row: {column: figure}}``, empty cells left out.

        A row is named by its labels, an outer group's carried down to the
        rows under it (``Ukraine / Contact``); a column by its header, the
        measure's when there is no column field; ``Total`` is a row's total
        and the column totals' row.
        """
        columns = [header[0] for header in data["col_headers"]]
        grid = {}
        path = []
        for index, row in enumerate(data["rows"]):
            level = row["hierarchy_meta"]["level"]
            path = path[:level] + [row["row_labels"][level]]
            figures = {
                column: value
                for column, value in zip(columns, row["cells"], strict=True)
                if value
            }
            if data["show_row_totals"]:
                figures["Total"] = data["row_totals"][index][0]
            grid[" / ".join(path)] = figures
        if data["show_col_totals"]:
            totals = dict(zip(columns, data["col_totals"], strict=True))
            if data["grand_total"]:
                totals["Total"] = data["grand_total"][0]
            grid["Total"] = totals
        return grid

    def test_totals_count_each_value_once(self):
        """A's contacts are in two types and two countries, C's in two of
        each: each counts once in a row's, a column's and the grand total."""
        widget = self._pivot(
            [{"field_id": self.field_type.id}], column=self.field_country
        )

        data = widget.get_widget_data()

        labels = self.type_labels
        self.assertEqual(
            self._grid(data),
            {
                labels["contact"]: {"Germany": 1, "Ukraine": 2, "Total": 2},
                labels["invoice"]: {"Poland": 1, "Ukraine": 1, "Total": 2},
                labels["delivery"]: {"Germany": 1, "Poland": 1, "Total": 1},
                "Total": {"Germany": 2, "Poland": 1, "Ukraine": 2, "Total": 3},
            },
        )
        self.assertEqual(data["measure_labels"], ["Distinct count: Related Company"])

    def test_without_row_dimensions_each_value_is_counted_once(self):
        """Over every contact, whether a column splits them or not."""
        companies = len(self.contacts.parent_id)
        by_country = self._pivot([], column=self.field_country).get_widget_data()
        alone = self._pivot([]).get_widget_data()

        self.assertEqual(alone["rows"][0]["cells"], [companies])
        self.assertEqual(by_country["row_totals"], [[companies]])
        # Else a sum of the columns would do as well
        self.assertGreater(sum(by_country["rows"][0]["cells"]), companies)

    def test_a_subtotal_counts_each_value_once(self):
        """Under Ukraine, A is both a contact and an invoice address: the
        country's subtotal counts it once."""
        widget = self._pivot(
            [{"field_id": self.field_country.id}, {"field_id": self.field_type.id}],
            pivot_show_row_totals=False,
        )

        data = widget.get_widget_data()

        labels = self.type_labels
        self.assertEqual(
            {
                row: figures
                for row, figures in self._grid(data).items()
                if "/" not in row
            },
            {
                "Germany": {"Distinct count: Related Company": 2},
                "Poland": {"Distinct count: Related Company": 1},
                "Ukraine": {"Distinct count: Related Company": 2},
                "Total": {"Distinct count: Related Company": 3},
            },
        )
        self.assertEqual(
            self._grid(data)[f"Ukraine / {labels['invoice']}"],
            {"Distinct count: Related Company": 1},
        )

    def test_a_folded_group_counts_each_value_once(self):
        """C has an invoice and a delivery address, one shipping company."""
        group_set = self._set("invoice,delivery", label="Shipping")
        widget = self._pivot(
            [
                {
                    "field_id": self.field_type.id,
                    "groups_policy": "listed_found",
                    "group_set_id": group_set.id,
                }
            ],
            pivot_show_row_totals=False,
        )

        data = widget.get_widget_data()

        self.assertEqual(
            self._grid(data),
            {
                "Shipping": {"Distinct count: Related Company": 2},
                self.type_labels["contact"]: {"Distinct count: Related Company": 2},
                "Total": {"Distinct count: Related Company": 3},
            },
        )

    def test_others_counts_each_value_once(self):
        """C is in Germany and Poland, one company among the Others."""
        widget = self._pivot(
            [
                {
                    "field_id": self.field_country.id,
                    "groups_policy": "listed_others",
                    "group_set_id": self._set(self.ua).id,
                }
            ],
            pivot_show_row_totals=False,
        )

        data = widget.get_widget_data()

        self.assertEqual(
            self._grid(data),
            {
                "Ukraine": {"Distinct count: Related Company": 2},
                "Others": {"Distinct count: Related Company": 2},
                "Total": {"Distinct count: Related Company": 3},
            },
        )

    def test_an_empty_number_is_one_group_with_zero(self):
        """Odoo reads an empty number as 0 and a domain on 0 finds both, so
        the table shows A's contacts at latitude 0 and B's without one as
        one row, which counts both companies."""
        latitudes = [
            (self.contacts[:3], 0),
            (self.contacts[3:5] | self.contacts[8], None),
            (self.contacts[5:8], 50.45),
        ]
        for contacts, latitude in latitudes:
            self.env.cr.execute(
                "UPDATE res_partner SET partner_latitude = %s WHERE id IN %s",
                (latitude, tuple(contacts.ids)),
            )
        self.env.invalidate_all()
        widget = self._pivot(
            [{"field_id": self.field_latitude.id}], pivot_show_row_totals=False
        )

        data = widget.get_widget_data()

        self.assertEqual(
            self._grid(data),
            {
                "0.0": {"Distinct count: Related Company": 2},
                "50.45": {"Distinct count: Related Company": 1},
                "Total": {"Distinct count: Related Company": 3},
            },
        )

    def test_a_condition_counts_the_values_of_its_records(self):
        """Counted among the contact addresses alone, beside the count of
        every address."""
        widget = self._pivot(
            [{"field_id": self.field_country.id}],
            measures=[
                {"aggregation": "count_distinct", "field_id": self.field_parent.id},
                {
                    "aggregation": "count_distinct",
                    "field_id": self.field_parent.id,
                    "condition": "[('type', '=', 'contact')]",
                    "title": "Contacts",
                },
            ],
            pivot_show_row_totals=False,
        )

        data = widget.get_widget_data()

        self.assertEqual(
            self._grid(data),
            {
                "Germany": {"Distinct count: Related Company": 2, "Contacts": 1},
                "Poland": {"Distinct count: Related Company": 1},
                "Ukraine": {"Distinct count: Related Company": 2, "Contacts": 2},
                "Total": {"Distinct count: Related Company": 3, "Contacts": 2},
            },
        )

    def test_a_date_column_is_grouped_in_the_users_timezone(self):
        """Created at 22:30 UTC on 30 September, A's Ukrainian contact is of
        October in Kyiv; B's two contacts are of September."""
        contacts = self.contacts
        moments = {
            contacts[0]: datetime(2026, 9, 30, 22, 30),
            contacts[3]: datetime(2026, 9, 15, 10, 0),
            contacts[4]: datetime(2026, 9, 15, 10, 0),
        }
        for contact in contacts:
            self.env.cr.execute(
                "UPDATE res_partner SET create_date = %s WHERE id = %s",
                (moments.get(contact, datetime(2026, 10, 15, 10, 0)), contact.id),
            )
        self.env.invalidate_all()
        widget = self._pivot(
            [{"field_id": self.field_country.id}],
            column=self.field_create_date,
            pivot_col_date_granularity="month",
        ).with_context(tz="Europe/Kyiv")

        data = widget.get_widget_data()

        self.assertEqual(
            self._grid(data)["Ukraine"],
            {"September 2026": 1, "October 2026": 1, "Total": 2},
        )

    def test_records_the_user_may_not_read_are_not_counted(self):
        """The viewer may not see B's contacts: B is not counted."""
        viewer_group = self.env.ref(
            "mystic_reports_dashboard.group_mystic_dashboard_viewer"
        )
        viewer = self.env["res.users"].create(
            {
                "name": "DC viewer",
                "login": "dc_viewer",
                "groups_id": [Command.set(viewer_group.ids)],
            }
        )
        self.env["ir.rule"].create(
            {
                "name": "Not B's contacts",
                "model_id": self.partner_model.id,
                "groups": [Command.link(viewer_group.id)],
                "domain_force": f"[('id', 'not in', {self.contacts[3:5].ids})]",
            }
        )
        widget = self._pivot(
            [{"field_id": self.field_country.id}], pivot_show_row_totals=False
        )

        data = widget.with_user(viewer).get_widget_data()

        self.assertEqual(
            self._grid(data),
            {
                "Germany": {"Distinct count: Related Company": 2},
                "Poland": {"Distinct count: Related Company": 1},
                "Ukraine": {"Distinct count: Related Company": 1},
                "Total": {"Distinct count: Related Company": 2},
            },
        )

    def test_only_a_many2one_is_counted_distinctly(self):
        with self.assertRaises(ValidationError):
            self._pivot(
                [{"field_id": self.field_country.id}],
                measures=[
                    {
                        "aggregation": "count_distinct",
                        "field_id": self.field_latitude.id,
                    }
                ],
            )
