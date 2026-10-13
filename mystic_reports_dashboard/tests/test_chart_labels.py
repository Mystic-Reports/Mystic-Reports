# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestChartLabels(HttpCase):
    def test_only_the_charts_showing_labels_draw_them(self):
        """Value labels on the bars that ask for them, with a series or
        without, slice labels on the pies without a legend: a label plugin
        draws on every chart it is given to."""
        self.env["res.partner"].create(
            [
                {"name": f"LBL-{kind}", "type": kind, "is_company": company}
                for kind, company in (("contact", True), ("invoice", False))
            ]
        )
        fields_of = self.env["ir.model.fields"]
        chart = {
            "widget_type": "chart",
            "model_id": self.env["ir.model"]._get("res.partner").id,
            "x_axis_field_id": fields_of._get("res.partner", "type").id,
            "domain": "[('name', 'like', 'LBL-')]",
        }
        Widget = self.env["mystic.dashboard.widget"]
        widgets = Widget.create(
            [
                {
                    **chart,
                    "name": "Labels Tour Values",
                    "chart_type": "bar",
                    "show_value_labels": True,
                },
                {
                    **chart,
                    "name": "Labels Tour Series Values",
                    "chart_type": "bar",
                    "series_field_id": fields_of._get("res.partner", "is_company").id,
                    "show_value_labels": True,
                },
                {**chart, "name": "Labels Tour Bars", "chart_type": "bar"},
                {
                    **chart,
                    "name": "Labels Tour Named Slices",
                    "chart_type": "pie",
                    "show_legend": False,
                },
                {**chart, "name": "Labels Tour Legend", "chart_type": "pie"},
            ]
        )
        dashboard = self.env["mystic.dashboard"].create(
            {"name": "Labels Tour Dashboard", "visibility": "public"}
        )
        self.env["mystic.dashboard.item"].create(
            [
                {
                    "dashboard_id": dashboard.id,
                    "item_model": widget._name,
                    "item_id": widget.id,
                }
                for widget in widgets
            ]
        )

        self.start_tour("/odoo", "chart_labels_tour", login="admin")

    def test_slice_labels_stay_within_the_chart(self):
        """A narrow pie names only the slices whose labels fit beside it: the
        chart's canvas cuts whatever runs past its edge."""
        self.env["res.partner"].create(
            [{"name": f"FIT-{number:02} with a longer name"} for number in range(20)]
        )
        widget = self.env["mystic.dashboard.widget"].create(
            {
                "name": "Narrow Pie Tour Slices",
                "widget_type": "chart",
                "chart_type": "pie",
                "show_legend": False,
                "model_id": self.env["ir.model"]._get("res.partner").id,
                "x_axis_field_id": self.env["ir.model.fields"]
                ._get("res.partner", "name")
                .id,
                "domain": "[('name', 'like', 'FIT-')]",
            }
        )
        dashboard = self.env["mystic.dashboard"].create(
            {"name": "Narrow Pie Tour Dashboard", "visibility": "public"}
        )
        item = self.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": dashboard.id,
                "item_model": widget._name,
                "item_id": widget.id,
            }
        )
        # Narrow and tall, as on paper: a wide box gives the labels room
        # whatever the pie leaves them
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": dashboard.id, "kind": "screen"}
        )
        self.env["mystic.dashboard.layout.placement"].create(
            {"layout_id": layout.id, "item_id": item.id, "w": 4, "h": 8}
        )

        self.start_tour("/odoo", "slice_labels_fit_tour", login="admin")
