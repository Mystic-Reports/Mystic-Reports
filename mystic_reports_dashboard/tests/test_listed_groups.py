"""Listed groups on pivot slots: a row dimension or the column names a group
set, and the table shows the set's groups, zeros included, folding the rest
into Others when told to."""

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestListedGroups(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.GroupSet = cls.env["dataviz.group.set"]
        cls.field_type = cls.env["ir.model.fields"]._get("res.partner", "type")
        cls.country_model = cls.env["ir.model"]._get("res.country")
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

    def _set(self, listed, field=None, model=None, name="LG set"):
        """A group set of ``listed``: records (a set of records of their
        model) or selection values (a set of values of ``field``, the
        partner type by default)."""
        values = {"name": name}
        if listed and isinstance(listed[0], str) or field is not None:
            field = field or self.field_type
            values["target_type"] = "selection"
            values["model_id"] = field.model_id.id
            values["field_id"] = field.id
            lines = [{"selection_value": value} for value in listed]
        else:
            values["target_type"] = "many2one"
            values["model_id"] = (model or self.country_model).id
            lines = [{"record_id": record.id} for record in listed]
        values["line_ids"] = [
            (0, 0, dict(line, sequence=sequence))
            for sequence, line in enumerate(lines, start=1)
        ]
        return self.GroupSet.create(values)

    def _pivot(self, dimensions, measures=None, **kwargs):
        """Pivot widget over the test partners.

        :param dimensions: list of (field, policy, listed) where listed holds
            selection values (str) or records, or a group set
        """
        if measures is None:
            measures = [{"aggregation": "count"}]
        dimension_commands = []
        for index, (field, policy, listed) in enumerate(dimensions):
            if listed and not isinstance(listed, list):
                group_set = listed
            else:
                group_set = self._set(listed) if listed else self.GroupSet
            dimension_commands.append(
                (
                    0,
                    0,
                    {
                        "field_id": field.id,
                        "sequence": (index + 1) * 10,
                        "groups_policy": policy,
                        "group_set_id": group_set.id,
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
        """Listed groups come in the set's order, zeros included; the groups
        found besides them follow as the data ordered them."""
        widget = self._pivot([(self.field_type, "listed_found", ["other", "contact"])])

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

    def test_a_line_of_several_values_is_one_group(self):
        """Two address types on one line are one row, their records folded
        together, drilled into as a whole; the first line claims a value."""
        group_set = self._set(["other"])
        group_set.line_ids.create(
            [
                {
                    "set_id": group_set.id,
                    "sequence": 2,
                    "selection_value": "invoice,delivery",
                    "label": "Shipping",
                },
                # Already in the group above: adds nothing
                {"set_id": group_set.id, "sequence": 3, "selection_value": "invoice"},
            ]
        )
        widget = self._pivot([(self.field_type, "listed_others", group_set)])

        data = widget.get_widget_data()

        self.assertEqual(
            self._rows(data),
            [
                ([self.type_labels["other"]], [0], False),
                (["Shipping"], [2], False),
                (["Others"], [6], False),
            ],
        )
        self.assertEqual(
            data["rows"][1]["raw_values"],
            [{"group_of": ["invoice", "delivery"], "label": "Shipping"}],
        )
        action = widget.dashboard_drilldown(
            {"row_values": data["rows"][1]["raw_values"]}
        )
        self.assertIn(("type", "in", ["invoice", "delivery"]), action["domain"])

    def test_a_record_with_its_subtree_is_one_group(self):
        """Grouped by parent, a company's subtree is one row: records under
        the company and under its contacts fold together, and an average
        over the group is over its records, not over the groups folded.
        The subtree alone leaves out the records directly under the
        company."""
        company = self.env["res.partner"].create({"name": "LG Co", "is_company": True})
        self.partners[0].parent_id = company
        self.partners[1:3].parent_id = self.partners[0]
        self.partners[3].parent_id = self.partners[1]
        group_set = self._set([company], model=self.partner_model)
        first_line = group_set.line_ids
        parent_field = self.env["ir.model.fields"]._get("res.partner", "parent_id")

        def rows(tree):
            first_line.tree = tree
            widget = self._pivot(
                [(parent_field, "listed_others", group_set)],
                measures=[
                    {"aggregation": "count"},
                    {"aggregation": "avg", "field_id": self.field_latitude.id},
                ],
                domain=f"[('id', 'in', {(self.partners + company).ids})]",
            )
            return self._rows(widget.get_widget_data())

        # Under the company, its contact and that contact's two: four partners
        # (10, 20, 30, 40), 25.0 on average rather than a mean of group means.
        # The company has no latitude, so it never counts in an average
        self.assertEqual(
            rows("subtree"),
            [
                ([company.display_name], [4, 25.0], False),
                (["Others"], [5, 65.0], False),
            ],
        )
        # The subtree without the company itself: records under its contacts
        self.assertEqual(
            rows("subtree_only"),
            [
                ([company.display_name], [3, 30.0], False),
                (["Others"], [6, 54.0], False),
            ],
        )
        # An archived contact leaves the data, the records under it stay in
        # the subtree
        self.partners[1].active = False
        self.assertEqual(
            rows("subtree")[0], ([company.display_name], [3, 26.67], False)
        )
        self.partners[1].active = True

        # The whole subtree listed after the company and the subtree alone
        # has nothing left: it is not a group, and the form says so
        group_set.line_ids.create(
            [
                {"set_id": group_set.id, "sequence": 2, "record_id": company.id},
                {
                    "set_id": group_set.id,
                    "sequence": 3,
                    "record_id": company.id,
                    "tree": "subtree",
                    "label": "Whole",
                },
            ]
        )
        self.assertEqual(
            [labels for labels, _cells, _subtotal in rows("subtree_only")],
            [[company.display_name], [company.display_name], ["Others"]],
        )
        self.assertEqual(
            group_set.line_ids.sorted().mapped("members"),
            ["4", "1", "Nothing: all taken by the lines above"],
        )

    def test_matching_share_of_folded_groups_and_others(self):
        """A folded group and Others count their matching records from
        their own records."""
        group_set = self._set(["contact"])
        group_set.line_ids.create(
            {
                "set_id": group_set.id,
                "sequence": 2,
                "selection_value": "invoice,delivery",
                "label": "Shipping",
            }
        )
        share = {"aggregation": "share", "condition": "[('partner_latitude', '>', 25)]"}

        folded = self._pivot([(self.field_type, "listed_found", group_set)], [share])
        rest = self._pivot([(self.field_type, "listed_others", ["contact"])], [share])

        # Latitude above 25: 4 of the 6 contacts, both shipping addresses
        self.assertEqual(
            self._rows(folded.get_widget_data()),
            [
                ([self.type_labels["contact"]], [66.67], False),
                (["Shipping"], [100.0], False),
            ],
        )
        self.assertEqual(
            self._rows(rest.get_widget_data()),
            [
                ([self.type_labels["contact"]], [66.67], False),
                (["Others"], [100.0], False),
            ],
        )

    def test_records_sharing_a_name_are_two_groups(self):
        """A group is what it is, not what it reads as."""
        twins = self.env["res.partner"].create(
            [{"name": "LG Twin", "is_company": True} for _ in range(2)]
        )
        self.partners[0].parent_id = twins[0]
        self.partners[1:3].parent_id = twins[1]
        widget = self._pivot(
            [
                (
                    self.env["ir.model.fields"]._get("res.partner", "parent_id"),
                    "found",
                    None,
                )
            ],
            domain=f"[('id', 'in', {self.partners.ids})]",
        )

        data = widget.get_widget_data()

        rows = [(labels, cells) for labels, cells, _subtotal in self._rows(data)]
        self.assertEqual(sorted(rows[:2]), [(["LG Twin"], [1]), (["LG Twin"], [2])])

    def test_a_set_line_names_its_group(self):
        """A line's *Shown As* is the group's name on the table, with or
        without data; the other lines keep the value's own name."""
        group_set = self._set(["other", "contact"])
        group_set.line_ids[0].label = "Elsewhere"
        widget = self._pivot([(self.field_type, "listed_found", group_set)])

        data = widget.get_widget_data()

        self.assertEqual(
            [labels for labels, _cells, _subtotal in self._rows(data)][:2],
            [["Elsewhere"], [self.type_labels["contact"]]],
        )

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
        action = widget.dashboard_drilldown({"row_values": others_raw})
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
        action = widget.dashboard_drilldown(
            {"row_values": data["rows"][5]["raw_values"]}
        )
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(
            opened, self.partners.filtered(lambda p: p.country_id == self.pl)
        )

    def test_a_listed_group_without_records_drills_into_none_under_another(self):
        """Its row stops at its own level, without a value of the next
        dimension: its zero opens no records, rather than failing."""
        widget = self._pivot(
            [
                (self.field_type, "listed_found", ["other", "contact"]),
                (self.field_country, "found", []),
            ]
        )
        row = widget.get_widget_data()["rows"][0]
        self.assertEqual(row["raw_values"], ["other"])

        action = widget.dashboard_drilldown({"row_values": row["raw_values"]})

        self.assertFalse(self.env["res.partner"].search(action["domain"]))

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

        # Columns in their own order, not as the rows meet them
        self.assertEqual(data["col_raw_values"], ["contact", "delivery", "invoice"])
        self.assertEqual(
            [labels for labels, _, _ in self._rows(data)],
            [[self.ua.display_name], [self.pl.display_name], ["Others"]],
        )
        self.assertEqual(
            [cells for _, cells, _ in self._rows(data)],
            [[3, 0, 1], [0, 1, 0], [3, 0, 0]],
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

    def test_others_has_the_label_it_is_given(self):
        widget = self._pivot([(self.field_country, "listed_others", [self.ua])])
        widget.pivot_dimension_ids.others_label = "Інші"

        data = widget.get_widget_data()

        self.assertEqual(
            [labels for labels, _, _ in self._rows(data)],
            [[self.ua.display_name], ["Інші"]],
        )

    def test_an_empty_set_shows_the_groups_as_found(self):
        """A shipped set an instance has not filled yet lists nothing."""
        widget = self._pivot([(self.field_country, "listed", self._set([]))])

        data = widget.get_widget_data()

        self.assertEqual(len(data["rows"]), 4)
        self.assertEqual(data["col_totals"], [8])

    def test_a_set_must_fit_the_field(self):
        """The set's target must be the field's: records of its model, or
        values it has. A listing policy needs a set; a value outside the
        set's field is refused on the line, a field outside the set's model
        on the set."""
        partner_set = self._set(
            [self.partners[0]], model=self.env["ir.model"]._get("res.partner")
        )
        company_type = self.env["ir.model.fields"]._get("res.partner", "company_type")
        with self.assertRaises(ValidationError):
            self._pivot([(self.field_type, "listed", [self.ua])])
        with self.assertRaises(ValidationError):
            self._pivot([(self.field_country, "listed", ["contact"])])
        with self.assertRaises(ValidationError):
            self._pivot([(self.field_country, "listed", partner_set)])
        with self.assertRaises(ValidationError):
            self._pivot(
                [(self.field_type, "listed", self._set(["person"], field=company_type))]
            )
        with self.assertRaises(ValidationError):
            self._pivot([(self.field_country, "listed", [])])
        with self.assertRaises(ValidationError):
            self._set(["nonsense"])
        # A set's selection field is one of its model's
        with self.assertRaises(ValidationError):
            self.GroupSet.create(
                {
                    "name": "Mismatch",
                    "target_type": "selection",
                    "model_id": self.country_model.id,
                    "field_id": self.field_type.id,
                }
            )

    def test_related_selection_is_listed_by_its_values(self):
        """A related Selection has no reflected values of its own; a set of
        the base field's values still serves it."""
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
                            "group_set_id": self._set(["other"]).id,
                        },
                    )
                ],
            }
        )

        labels = self.type_labels
        self.assertEqual(
            widget.pivot_dimension_ids.group_set_id.line_ids.name, labels["other"]
        )
        self.assertEqual(
            self._rows(widget.get_widget_data()),
            [
                ([labels["other"]], [0], False),
                ([labels["contact"]], [1], False),
                ([labels["delivery"]], [1], False),
            ],
        )

    def test_column_listed_and_found_adds_an_empty_column_first(self):
        widget = self._pivot(
            [(self.field_country, "found", [])],
            pivot_col_field_id=self.field_type.id,
            pivot_col_groups_policy="listed_found",
            pivot_col_group_set_id=self._set(["other"]).id,
        )

        data = widget.get_widget_data()

        labels = self.type_labels
        self.assertEqual(
            data["col_raw_values"], ["other", "contact", "delivery", "invoice"]
        )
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
            pivot_col_group_set_id=self._set(["contact"]).id,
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
        action = widget.dashboard_drilldown(
            {"row_values": ua_row["raw_values"], "col_value": data["col_raw_values"][1]}
        )
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(
            opened,
            self.partners.filtered(
                lambda p: p.country_id == self.ua and p.type == "invoice"
            ),
        )

    def test_column_set_must_fit_the_column_field(self):
        with self.assertRaises(ValidationError):
            self._pivot(
                [(self.field_country, "found", [])],
                pivot_col_field_id=self.field_type.id,
                pivot_col_groups_policy="listed",
                pivot_col_group_set_id=self._set([self.ua]).id,
            )
        with self.assertRaises(ValidationError):
            self._pivot(
                [(self.field_country, "found", [])],
                pivot_col_field_id=self.field_type.id,
                pivot_col_groups_policy="listed",
            )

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
            pivot_col_group_set_id=self._set([self.ua, self.de]).id,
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

    def test_dataset_follows_listed_only_but_not_others(self):
        """View dataset opens the records the table is drawn from: the listed
        ones under Listed only, every record under the other policies."""
        listed = self._pivot([(self.field_country, "listed", [self.de, self.ua])])
        folded = self._pivot([(self.field_country, "listed_others", [self.ua])])

        listed_records = self.env["res.partner"].search(
            listed.dashboard_dataset()["domain"]
        )
        folded_records = self.env["res.partner"].search(
            folded.dashboard_dataset()["domain"]
        )

        self.assertEqual(
            listed_records,
            self.partners.filtered(lambda p: p.country_id in self.de | self.ua),
        )
        self.assertEqual(folded_records, self.partners)

    def test_sets_are_shared_and_followed(self):
        """Two widgets name one set; a line added to the set shows up in
        both, and a copied widget names the same set."""
        group_set = self._set([self.pl])
        first = self._pivot([(self.field_country, "listed", group_set)])
        second = self._pivot(
            [(self.field_country, "found", [])],
            pivot_col_field_id=self.field_country.id,
            pivot_col_groups_policy="listed",
            pivot_col_group_set_id=group_set.id,
        )
        self.assertEqual(group_set.line_ids.name, self.pl.display_name)

        group_set.line_ids = [(0, 0, {"record_id": self.de.id, "sequence": 0})]

        self.assertEqual(
            [labels for labels, _, _ in self._rows(first.get_widget_data())],
            [[self.de.display_name], [self.pl.display_name]],
        )
        self.assertEqual(
            [value[0] for value in second.get_widget_data()["col_raw_values"]],
            [self.de.id, self.pl.id],
        )
        copy = first.copy()
        self.assertEqual(copy.pivot_dimension_ids.group_set_id, group_set)
        self.assertEqual(copy.pivot_dimension_ids.groups_policy, "listed")
