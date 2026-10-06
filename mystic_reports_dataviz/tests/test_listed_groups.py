"""Listed groups on a pivot row dimension: the table shows the groups it is
told to, zeros included, and folds the rest into Others."""

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestListedGroups(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.field_type = cls.env["ir.model.fields"]._get("res.partner", "type")
        cls.ua = cls.env.ref("base.ua")
        cls.de = cls.env.ref("base.de")
        cls.pl = cls.env.ref("base.pl")

        # Country, address type and latitude of each partner. Latitudes are
        # distinct so an average of the rest is not a sum of group averages.
        specs = [
            (cls.ua, "contact", 10.0),
            (cls.ua, "contact", 20.0),
            (cls.ua, "contact", 30.0),
            (cls.ua, "invoice", 40.0),
            (cls.de, "contact", 50.0),
            (cls.de, "contact", 60.0),
            (cls.pl, "delivery", 70.0),
            (None, "contact", 80.0),
        ]
        cls.partners = cls.env["res.partner"].create(
            [
                {
                    "name": f"LG-{index}",
                    "country_id": country.id if country else False,
                    "type": partner_type,
                    "partner_latitude": latitude,
                }
                for index, (country, partner_type, latitude) in enumerate(specs)
            ]
        )
        cls.test_domain = f"[('id', 'in', {cls.partners.ids})]"

        cls.type_labels = dict(
            cls.env["res.partner"]._fields["type"]._description_selection(cls.env)
        )

    def _pivot(self, dimensions, measures=None, **kwargs):
        """Pivot widget over the test partners.

        :param dimensions: list of (field, policy, listed) where listed holds
            selection values (str) or records
        """
        if measures is None:
            measures = [{"aggregation": "count"}]
        dimension_commands = []
        for index, (field, policy, listed) in enumerate(dimensions):
            groups = []
            for sequence, item in enumerate(listed, start=1):
                values = {"sequence": sequence}
                if isinstance(item, str):
                    values["selection_value"] = item
                else:
                    values["record_id"] = item.id
                groups.append((0, 0, values))
            dimension_commands.append(
                (
                    0,
                    0,
                    {
                        "field_id": field.id,
                        "sequence": (index + 1) * 10,
                        "groups_policy": policy,
                        "group_ids": groups,
                    },
                )
            )
        values = {
            "name": "Listed Pivot",
            "widget_type": "table",
            "table_mode": "pivot",
            "model_id": self.partner_model.id,
            "domain": self.test_domain,
            "pivot_show_row_totals": False,
            "pivot_show_col_totals": True,
            "pivot_dimension_ids": dimension_commands,
            "pivot_measure_ids": [
                (0, 0, dict(measure, sequence=(index + 1) * 10))
                for index, measure in enumerate(measures)
            ],
        }
        values.update(kwargs)
        return self.Widget.create(values)

    def _rows(self, data):
        """(labels, cells, is_subtotal) of every row, in table order."""
        return [
            (row["row_labels"], row["cells"], row["hierarchy_meta"]["is_subtotal"])
            for row in data["rows"]
        ]

    def test_listed_and_found_shows_listed_first_then_the_rest(self):
        """Listed groups come in their listed order, zeros included; the
        groups found besides them follow as the data ordered them."""
        widget = self._pivot(
            [(self.field_type, "listed_found", ["other", "contact"])],
        )

        data = widget.get_widget_data()

        labels = self.type_labels
        self.assertEqual(
            self._rows(data),
            [
                ([labels["other"]], [0], False),
                ([labels["contact"]], [6], False),
                ([labels["delivery"]], [1], False),
                ([labels["invoice"]], [1], False),
            ],
        )
        # The empty group still has a drilldown target of its own
        self.assertEqual(data["rows"][0]["raw_values"], ["other"])
        self.assertEqual(data["col_totals"], [8])

    def test_listed_only_keeps_the_listed_records_alone(self):
        """Unlisted values leave the rows, the totals and the shares."""
        widget = self._pivot(
            [(self.field_country, "listed", [self.de, self.ua])],
            measures=[
                {"aggregation": "count"},
                {"aggregation": "count", "show_values_as": "pct_col"},
            ],
        )

        data = widget.get_widget_data()

        self.assertEqual(
            self._rows(data),
            [
                ([self.de.display_name], [2, 33.33], False),
                ([self.ua.display_name], [4, 66.67], False),
            ],
        )
        # Poland and the partner without a country are not counted at all
        self.assertEqual(data["col_totals"], [6, 100.0])

    def test_others_is_aggregated_from_its_records(self):
        """The Others row averages the left-out records themselves: an
        average of the rest is not a sum of the groups' averages."""
        widget = self._pivot(
            [(self.field_country, "listed_others", [self.ua])],
            measures=[
                {"aggregation": "count"},
                {"aggregation": "avg", "field_id": self.field_latitude.id},
            ],
        )

        data = widget.get_widget_data()

        # Germany, Poland and no country: (50 + 60 + 70 + 80) / 4
        self.assertEqual(
            self._rows(data),
            [
                ([self.ua.display_name], [4, 25.0], False),
                (["Others"], [4, 65.0], False),
            ],
        )
        # Clicking Others opens exactly the records it stands for
        others_raw = data["rows"][1]["raw_values"]
        self.assertEqual(others_raw, [{"others_of": [self.ua.id]}])
        action = widget.get_cell_drilldown_action(others_raw)
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(
            opened, self.partners.filtered(lambda p: p.country_id != self.ua)
        )

    def test_others_has_sub_rows_of_the_next_dimension(self):
        """Under a second dimension, Others is split like any other group."""
        widget = self._pivot(
            [
                (self.field_country, "listed_others", [self.ua]),
                (self.field_type, "found", []),
            ],
        )

        data = widget.get_widget_data()

        labels = self.type_labels
        ua = self.ua.display_name
        self.assertEqual(
            self._rows(data),
            [
                ([ua, ""], [4], True),
                (["", labels["contact"]], [3], False),
                (["", labels["invoice"]], [1], False),
                (["Others", ""], [4], True),
                (["", labels["contact"]], [3], False),
                (["", labels["delivery"]], [1], False),
            ],
        )
        # A sub-row of Others drills down to the left-out records of its type
        action = widget.get_cell_drilldown_action(data["rows"][5]["raw_values"])
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(
            opened, self.partners.filtered(lambda p: p.country_id == self.pl)
        )

    def test_shares_with_others_add_up_to_the_whole(self):
        widget = self._pivot(
            [(self.field_country, "listed_others", [self.ua])],
            measures=[{"aggregation": "count", "show_values_as": "pct_col"}],
        )

        data = widget.get_widget_data()

        self.assertEqual([cells for _, cells, _ in self._rows(data)], [[50.0], [50.0]])
        self.assertEqual(data["col_totals"], [100.0])

    def test_listed_groups_with_a_column_dimension(self):
        """An empty listed group has a cell per column; Others' records may
        add a column of their own."""
        widget = self._pivot(
            [(self.field_country, "listed_others", [self.ua, self.pl])],
            pivot_col_field_id=self.field_type.id,
        )

        data = widget.get_widget_data()

        # Columns keep the data's order: Poland sorts before Ukraine
        self.assertEqual(data["col_keys"], ["delivery", "contact", "invoice"])
        self.assertEqual(
            [labels for labels, _, _ in self._rows(data)],
            [[self.ua.display_name], [self.pl.display_name], ["Others"]],
        )
        self.assertEqual(
            [cells for _, cells, _ in self._rows(data)],
            [[0, 3, 1], [1, 0, 0], [0, 3, 0]],
        )

    def test_blank_when_zero_empties_cells_but_not_totals(self):
        widget = self._pivot(
            [(self.field_type, "listed_found", ["other", "contact"])],
            measures=[
                {"aggregation": "count", "blank_zero": True},
                {"aggregation": "sum", "field_id": self.field_latitude.id},
            ],
        )

        data = widget.get_widget_data()

        self.assertEqual(data["rows"][0]["cells"], [None, 0.0])
        self.assertEqual(data["rows"][1]["cells"], [6, 250.0])
        self.assertEqual(data["col_totals"], [8, 360.0])
        self.assertTrue(data["measure_configs"][0]["blank_zero"])

    def test_a_group_must_match_its_field(self):
        """A record for a Selection field, a value for a Many2one field, a
        value of another field, or a policy without groups are refused."""
        with self.assertRaises(ValidationError):
            self._pivot([(self.field_type, "listed", [self.ua])])
        with self.assertRaises(ValidationError):
            self._pivot([(self.field_country, "listed", ["contact"])])
        with self.assertRaises(ValidationError):
            self._pivot([(self.field_country, "listed", [])])
        with self.assertRaises(ValidationError):
            self._pivot([(self.field_type, "listed", ["nonsense"])])

    def test_related_selection_is_listed_by_its_values(self):
        """A related Selection has no reflected values of its own; its groups
        are still named and validated from the registry field."""
        user_type = self.env["ir.model.fields"]._get("res.users", "type")
        self.assertEqual(user_type.related, "partner_id.type")
        users = self.env["res.users"].create(
            [
                {"name": "LG user", "login": "lg-user"},
                {"name": "LG delivery", "login": "lg-delivery"},
            ]
        )
        users[1].partner_id.type = "delivery"
        widget = self.Widget.create(
            {
                "name": "Users by type",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": self.user_model.id,
                "domain": f"[('id', 'in', {users.ids})]",
                "pivot_show_row_totals": False,
                "pivot_dimension_ids": [
                    (
                        0,
                        0,
                        {
                            "field_id": user_type.id,
                            "groups_policy": "listed_found",
                            "group_ids": [
                                (0, 0, {"selection_value": "other"}),
                            ],
                        },
                    )
                ],
            }
        )

        labels = self.type_labels
        self.assertEqual(widget.pivot_dimension_ids.group_ids.name, labels["other"])
        self.assertEqual(
            self._rows(widget.get_widget_data()),
            [
                ([labels["other"]], [0], False),
                ([labels["contact"]], [1], False),
                ([labels["delivery"]], [1], False),
            ],
        )

    def test_others_has_the_label_it_is_given(self):
        widget = self._pivot([(self.field_country, "listed_others", [self.ua])])
        widget.pivot_dimension_ids.others_label = "Інші"

        data = widget.get_widget_data()

        self.assertEqual(
            [labels for labels, _, _ in self._rows(data)],
            [[self.ua.display_name], ["Інші"]],
        )

    def test_column_listed_and_found_adds_an_empty_column_first(self):
        widget = self._pivot(
            [(self.field_country, "found", [])],
            pivot_col_field_id=self.field_type.id,
            pivot_col_groups_policy="listed_found",
            pivot_col_group_ids=[(0, 0, {"selection_value": "other"})],
        )

        data = widget.get_widget_data()

        labels = self.type_labels
        self.assertEqual(data["col_keys"], ["other", "contact", "delivery", "invoice"])
        self.assertEqual(data["col_headers"][0], [labels["other"]])
        # Ukraine: nothing, 3 contacts, no delivery, 1 invoice
        ua = next(
            cells
            for row_labels, cells, _ in self._rows(data)
            if row_labels == [self.ua.display_name]
        )
        self.assertEqual(ua, [0, 3, 0, 1])
        self.assertEqual(data["col_totals"], [0, 6, 1, 1])

    def test_column_others_folds_the_rest_and_drills_down(self):
        widget = self._pivot(
            [(self.field_country, "found", [])],
            pivot_col_field_id=self.field_type.id,
            pivot_col_groups_policy="listed_others",
            pivot_col_others_label="Решта",
            pivot_col_group_ids=[(0, 0, {"selection_value": "contact"})],
        )

        data = widget.get_widget_data()

        self.assertEqual(
            data["col_headers"], [[self.type_labels["contact"]], ["Решта"]]
        )
        self.assertEqual(
            data["col_raw_values"], ["contact", {"others_of": ["contact"]}]
        )
        rows = {tuple(row_labels): cells for row_labels, cells, _ in self._rows(data)}
        # Ukraine: 3 contacts and 1 invoice; Poland: 1 delivery
        self.assertEqual(rows[(self.ua.display_name,)], [3, 1])
        self.assertEqual(rows[(self.pl.display_name,)], [0, 1])
        self.assertEqual(data["col_totals"], [6, 2])
        # The Others cell of Ukraine opens its non-contact partners
        ua_row = next(
            row for row in data["rows"] if row["row_labels"] == [self.ua.display_name]
        )
        action = widget.get_cell_drilldown_action(
            ua_row["raw_values"], data["col_raw_values"][1]
        )
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(
            opened,
            self.partners.filtered(
                lambda p: p.country_id == self.ua and p.type == "invoice"
            ),
        )

    def test_column_groups_must_match_the_column_field_and_are_copied(self):
        with self.assertRaises(ValidationError):
            self._pivot(
                [(self.field_country, "found", [])],
                pivot_col_field_id=self.field_type.id,
                pivot_col_groups_policy="listed",
                pivot_col_group_ids=[(0, 0, {"record_id": self.ua.id})],
            )
        with self.assertRaises(ValidationError):
            self._pivot(
                [(self.field_country, "found", [])],
                pivot_col_field_id=self.field_type.id,
                pivot_col_groups_policy="listed",
            )
        widget = self._pivot(
            [(self.field_country, "found", [])],
            pivot_col_field_id=self.field_type.id,
            pivot_col_groups_policy="listed",
            pivot_col_group_ids=[(0, 0, {"selection_value": "contact"})],
        )

        copy = widget.copy()

        self.assertEqual(copy.pivot_col_groups_policy, "listed")
        self.assertEqual(copy.pivot_col_group_ids.selection_value, "contact")
        self.assertEqual(copy.pivot_col_group_ids.name, self.type_labels["contact"])
        self.assertNotEqual(copy.pivot_col_group_ids, widget.pivot_col_group_ids)

    def test_many2one_column_others_with_two_row_dimensions_and_shares(self):
        """The preview's shape: two found row dimensions, a Many2one column
        folding the rest into Others, a share measure beside the counts."""
        widget = self._pivot(
            [(self.field_type, "found", []), (self.field_name, "found", [])],
            measures=[
                {"aggregation": "count"},
                {"aggregation": "count", "show_values_as": "pct_col"},
                {"aggregation": "sum", "field_id": self.field_latitude.id},
            ],
            pivot_col_field_id=self.field_country.id,
            pivot_col_groups_policy="listed_others",
            pivot_col_others_label="інші",
            pivot_col_group_ids=[
                (0, 0, {"record_id": self.ua.id}),
                (0, 0, {"record_id": self.de.id}),
            ],
        )

        data = widget.get_widget_data()

        self.assertEqual(
            [header[0] for header in data["col_headers"][::3]],
            [self.ua.display_name, self.de.display_name, "інші"],
        )
        self.assertEqual(
            data["col_raw_values"][2], {"others_of": [self.ua.id, self.de.id]}
        )
        leaves = [
            row for row in data["rows"] if not row["hierarchy_meta"]["is_subtotal"]
        ]
        self.assertEqual(len(leaves), 8, "one leaf per partner")
        # Column totals: 4 Ukrainian, 2 German, 2 others; shares sum to 100
        self.assertEqual(data["col_totals"][::3], [4, 2, 2])
        self.assertEqual(data["col_totals"][1::3], [100.0, 100.0, 100.0])

    def test_group_labels_and_copy(self):
        """A listed group is named like a found one, and a copied widget
        lists the same groups."""
        widget = self._pivot(
            [
                (self.field_country, "listed_found", [self.pl]),
                (self.field_type, "listed_found", ["other"]),
            ],
        )
        dimensions = widget.pivot_dimension_ids.sorted("sequence")

        self.assertEqual(dimensions[0].group_ids.name, self.pl.display_name)
        self.assertEqual(dimensions[1].group_ids.name, self.type_labels["other"])

        copy = widget.copy()
        copied = copy.pivot_dimension_ids.sorted("sequence")
        self.assertEqual(
            [
                (d.groups_policy, d.group_ids.record_id, d.group_ids.selection_value)
                for d in copied
            ],
            [("listed_found", self.pl.id, False), ("listed_found", 0, "other")],
        )
        self.assertNotEqual(copied.group_ids, dimensions.group_ids)
