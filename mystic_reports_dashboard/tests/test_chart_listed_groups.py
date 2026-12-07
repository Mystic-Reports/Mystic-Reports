"""Listed groups on a chart's axis and series: the chart shows the groups of
a group set, zeros included, and folds the rest into Others when told to."""

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DatavizTestCase


@tagged("post_install", "-at_install")
class TestChartListedGroups(DatavizTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Widget = cls.env["mystic.dashboard.widget"]
        cls.GroupSet = cls.env["dataviz.group.set"]
        cls.field_type = cls.env["ir.model.fields"]._get("res.partner", "type")
        cls.ua = cls.env.ref("base.ua")
        cls.de = cls.env.ref("base.de")
        cls.pl = cls.env.ref("base.pl")
        specs = [
            (cls.ua, "contact"),
            (cls.ua, "contact"),
            (cls.ua, "contact"),
            (cls.ua, "invoice"),
            (cls.de, "contact"),
            (cls.de, "contact"),
            (cls.pl, "delivery"),
            (None, "contact"),
        ]
        cls.partners = cls.env["res.partner"].create(
            [
                {
                    "name": f"CLG-{index}",
                    "country_id": country.id if country else False,
                    "type": partner_type,
                }
                for index, (country, partner_type) in enumerate(specs)
            ]
        )
        cls.type_labels = dict(
            cls.env["res.partner"]._fields["type"]._description_selection(cls.env)
        )

    def _countries(self, *countries):
        return self.GroupSet.create(
            {
                "name": "CLG countries",
                "target_type": "many2one",
                "model_id": self.env["ir.model"]._get("res.country").id,
                "line_ids": [
                    (0, 0, {"record_id": country.id, "sequence": index})
                    for index, country in enumerate(countries)
                ],
            }
        )

    def _types(self, *values):
        return self.GroupSet.create(
            {
                "name": "CLG types",
                "target_type": "selection",
                "model_id": self.partner_model.id,
                "field_id": self.field_type.id,
                "line_ids": [
                    (0, 0, {"selection_value": value, "sequence": index})
                    for index, value in enumerate(values)
                ],
            }
        )

    def _chart(self, **kwargs):
        values = {
            "name": "CLG chart",
            "widget_type": "chart",
            "chart_type": "bar",
            "model_id": self.partner_model.id,
            "domain": f"[('id', 'in', {self.partners.ids})]",
            "x_axis_field_id": self.field_country.id,
            "y_axis_aggregation": "count",
        }
        values.update(kwargs)
        return self.Widget.create(values)

    def test_listed_categories_come_first_zeros_included(self):
        chart = self._chart(
            x_axis_groups_policy="listed_found",
            x_axis_group_set_id=self._countries(self.pl, self.ua).id,
        )

        data = chart._format_read_group_data()

        # Poland and Ukraine as listed, then Germany and the unset country as
        # the data orders them
        self.assertEqual(
            data["labels"],
            [
                self.pl.display_name,
                self.ua.display_name,
                self.de.display_name,
                "Not set",
            ],
        )
        self.assertEqual(data["datasets"][0]["data"], [1, 4, 2, 1])

    def test_others_category_folds_the_rest_and_drills_down(self):
        chart = self._chart(
            x_axis_groups_policy="listed_others",
            x_axis_others_label="Решта",
            x_axis_group_set_id=self._countries(self.ua).id,
        )

        data = chart._format_read_group_data()

        self.assertEqual(data["labels"], [self.ua.display_name, "Решта"])
        self.assertEqual(data["datasets"][0]["data"], [4, 4])
        self.assertEqual(data["raw_x_values"][1], {"others_of": [self.ua.id]})
        action = chart.dashboard_drilldown({"x_value": data["raw_x_values"][1]})
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(
            opened, self.partners.filtered(lambda p: p.country_id != self.ua)
        )

    def test_others_series_is_one_dataset_with_its_own_drilldown(self):
        chart = self._chart(
            series_field_id=self.field_type.id,
            series_groups_policy="listed_others",
            series_others_label="інші",
            series_group_set_id=self._types("contact").id,
        )

        data = chart._format_read_group_data()

        # Categories in their own order, Poland included, which only the
        # folded records have
        self.assertEqual(
            data["labels"],
            [
                self.de.display_name,
                self.pl.display_name,
                self.ua.display_name,
                "Not set",
            ],
        )
        self.assertEqual(
            [dataset["label"] for dataset in data["datasets"]],
            [self.type_labels["contact"], "інші"],
        )
        self.assertEqual(data["datasets"][0]["data"], [2, 0, 3, 1])
        self.assertEqual(data["datasets"][1]["data"], [0, 1, 1, 0])
        self.assertEqual(
            data["datasets"][1]["raw_series_value"], {"others_of": ["contact"]}
        )
        action = chart.dashboard_drilldown(
            {
                "x_value": data["raw_x_values"][2],
                "series_value": data["datasets"][1]["raw_series_value"],
            }
        )
        opened = self.env["res.partner"].search(action["domain"])
        self.assertEqual(
            opened,
            self.partners.filtered(
                lambda p: p.country_id == self.ua and p.type == "invoice"
            ),
        )

    def test_listed_only_series_narrows_what_top_n_ranks(self):
        """Top N ranks the categories by the kept records; its Others is
        made of them too."""
        chart = self._chart(
            top_n=1,
            top_n_others=True,
            series_field_id=self.field_type.id,
            series_groups_policy="listed",
            series_group_set_id=self._types("contact").id,
        )

        data = chart._format_read_group_data()

        # Contacts only: 3 Ukrainian against 2 German and 1 without country
        self.assertEqual(data["labels"], [self.ua.display_name, "Others"])
        self.assertEqual([d["label"] for d in data["datasets"]], ["Contact"])
        self.assertEqual(data["datasets"][0]["data"], [3, 3])

    def test_listed_categories_keep_the_shape_without_data(self):
        chart = self._chart(
            domain="[('id', '=', 0)]",
            x_axis_groups_policy="listed_found",
            x_axis_group_set_id=self._countries(self.pl, self.ua).id,
        )

        data = chart._format_read_group_data()

        self.assertEqual(data["labels"], [self.pl.display_name, self.ua.display_name])
        self.assertEqual(data["datasets"][0]["data"], [0, 0])

    def test_dataset_follows_listed_only(self):
        chart = self._chart(
            x_axis_groups_policy="listed",
            x_axis_group_set_id=self._countries(self.ua).id,
        )

        opened = self.env["res.partner"].search(chart.dashboard_dataset()["domain"])

        self.assertEqual(
            opened, self.partners.filtered(lambda p: p.country_id == self.ua)
        )

    def test_set_colours_reach_the_chart(self):
        """A colour on a set line travels with its category and its series;
        unlisted ones and Others carry none."""
        countries = self._countries(self.ua, self.de)
        countries.line_ids[0].color = "#112233"
        types = self._types("contact")
        types.line_ids.color = "#445566"
        chart = self._chart(
            x_axis_groups_policy="listed_others",
            x_axis_group_set_id=countries.id,
            series_field_id=self.field_type.id,
            series_groups_policy="listed_others",
            series_group_set_id=types.id,
        )

        data = chart._format_read_group_data()

        self.assertEqual(data["label_colors"], ["#112233", None, None])
        self.assertEqual(
            [dataset["color"] for dataset in data["datasets"]], ["#445566", None]
        )

    def test_a_folded_group_is_one_category(self):
        """A line of several values is one bar, drilled into as its records."""
        types = self._types("contact")
        types.line_ids.create(
            {
                "set_id": types.id,
                "sequence": 2,
                "selection_value": "invoice,delivery",
                "label": "Shipping",
            }
        )
        chart = self._chart(
            x_axis_field_id=self.field_type.id,
            x_axis_groups_policy="listed_others",
            x_axis_group_set_id=types.id,
        )

        data = chart._format_read_group_data()

        # Nothing is left for Others, so there is no such bar
        self.assertEqual(data["labels"], [self.type_labels["contact"], "Shipping"])
        self.assertEqual(data["datasets"][0]["data"], [6, 2])
        action = chart.dashboard_drilldown({"x_value": data["raw_x_values"][1]})
        self.assertIn(("type", "in", ["invoice", "delivery"]), action["domain"])

    def test_set_labels_reach_the_chart(self):
        """A line's *Shown As* names its category and its series."""
        countries = self._countries(self.ua, self.de)
        countries.line_ids[0].label = "Home"
        types = self._types("contact")
        types.line_ids.label = "People"
        chart = self._chart(
            x_axis_groups_policy="listed_others",
            x_axis_group_set_id=countries.id,
            series_field_id=self.field_type.id,
            series_groups_policy="listed_others",
            series_group_set_id=types.id,
        )

        data = chart._format_read_group_data()

        self.assertEqual(data["labels"], ["Home", self.de.display_name, "Others"])
        self.assertEqual(
            [dataset["label"] for dataset in data["datasets"]], ["People", "Others"]
        )

    def test_a_set_must_fit_the_axis_and_the_series(self):
        with self.assertRaises(ValidationError):
            self._chart(
                x_axis_groups_policy="listed",
                x_axis_group_set_id=self._types("contact").id,
            )
        with self.assertRaises(ValidationError):
            self._chart(
                series_field_id=self.field_type.id,
                series_groups_policy="listed",
                series_group_set_id=self._countries(self.ua).id,
            )
