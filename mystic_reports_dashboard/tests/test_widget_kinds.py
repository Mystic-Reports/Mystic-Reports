from odoo import Command
from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase


class TestWidgetKinds(TransactionCase):
    """What each kind of widget is on a dashboard: the room it starts with
    and can shrink to, how a sketch draws it, what the item list calls it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        dashboard = cls.env["mystic.dashboard"].create({"name": "Kinds"})
        partner = cls.env["ir.model"]._get("res.partner").id
        field = cls.env["ir.model.fields"]._get
        country = field("res.partner", "country_id").id
        chart = {
            "widget_type": "chart",
            "model_id": partner,
            "x_axis_field_id": country,
        }
        table = {"widget_type": "table", "model_id": partner}
        # By name: the model, the item's width in quarters, the widget
        widgets = {
            "bar": ("mystic.dashboard.widget", "1", {**chart, "chart_type": "bar"}),
            "line": ("mystic.dashboard.widget", "2", {**chart, "chart_type": "line"}),
            "table": (
                "mystic.dashboard.widget",
                "2",
                {
                    **table,
                    "table_mode": "simple",
                    "table_field_ids": [
                        Command.create({"field_id": field("res.partner", "name").id})
                    ],
                },
            ),
            "pivot": (
                "mystic.dashboard.widget",
                "3",
                {
                    **table,
                    "table_mode": "pivot",
                    "pivot_dimension_ids": [Command.create({"field_id": country})],
                },
            ),
            "sources": (
                "mystic.dashboard.multi.widget",
                "4",
                {
                    "x_axis_interval": "month",
                    "data_source_ids": [
                        Command.create(cls._source("Partners", "line")),
                        Command.create(cls._source("Countries", "line")),
                    ],
                },
            ),
            "heading": (
                "mystic.dashboard.static.widget",
                "2",
                {
                    "static_type": "text",
                    "text_style": "heading_1",
                    "text_content": "<p>Kinds</p>",
                },
            ),
            "page_break": (
                "mystic.dashboard.static.widget",
                "1",
                {"static_type": "page_break"},
            ),
        }
        cls.items = {}
        for name, (model, size, values) in widgets.items():
            widget = cls.env[model].create({"name": name, **values})
            cls.items[name] = cls.env["mystic.dashboard.item"].create(
                {
                    "dashboard_id": dashboard.id,
                    "item_model": model,
                    "item_id": widget.id,
                    "size": size,
                }
            )

    @classmethod
    def _source(cls, label, chart_type):
        """A multi-source widget's source, drawn as ``chart_type``."""
        return {
            "label": label,
            "model_id": cls.env["ir.model"]._get("res.partner").id,
            "date_field_id": cls.env["ir.model.fields"]
            ._get("res.partner", "create_date")
            .id,
            "chart_type": chart_type,
        }

    def test_a_multi_source_widget_is_the_kind_its_sources_make(self):
        """It is drawn as its sources are: its name and its sketch follow
        them, as they change."""
        widget = self.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Changing",
                "data_source_ids": [Command.create(self._source("Bars", "bar"))],
            }
        )
        item = self.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": self.items["sources"].dashboard_id.id,
                "item_model": widget._name,
                "item_id": widget.id,
            }
        )

        def kind():
            item.invalidate_recordset(["item_type_display"])
            return item.item_type_display, item._sketch_kind()

        self.assertEqual(kind(), ("Multi-Bar Chart", "bar"))
        widget.data_source_ids = [Command.create(self._source("Line", "line"))]
        self.assertEqual(kind(), ("Mixed Chart", "bar"))
        widget.data_source_ids.filtered(lambda s: s.chart_type == "bar").unlink()
        self.assertEqual(kind(), ("Multi-Line Chart", "line"))
        widget.data_source_ids.unlink()
        self.assertEqual(kind(), ("Multi-Source Chart", "bar"))

    def test_each_kind_starts_and_shrinks_to_its_own_room(self):
        """In cells, (width, height): a chart needs the room to draw, a table
        scrolls inside its box, a page break spans the page."""
        drawn = {
            name: (
                (hints["default_w"], hints["default_h"]),
                (hints["min_w"], hints["min_h"]),
                item._sketch_kind(),
            )
            for name, item in self.items.items()
            for hints in [item._layout_hints()]
        }

        self.assertEqual(
            drawn,
            {
                # A quarter of the width is narrower than a chart can be
                "bar": ((4, 6), (4, 4), "bar"),
                "line": ((6, 8), (4, 4), "line"),
                "table": ((6, 6), (4, 2), "table"),
                "pivot": ((9, 6), (4, 2), "table"),
                "sources": ((12, 11), (4, 4), "line"),
                "heading": ((6, 2), (2, 1), "text"),
                "page_break": ((12, 1), (12, 1), "text"),
            },
        )

    def test_the_layout_editor_adds_a_widget_by_its_kind(self):
        """The editor names a kind; the form opened is its model's, with the
        dashboard to put the new widget on."""
        dashboard = self.env["mystic.dashboard"].create({"name": "Adding"})
        for kind, model in (
            ("data", "mystic.dashboard.widget"),
            ("multi", "mystic.dashboard.multi.widget"),
            ("static", "mystic.dashboard.static.widget"),
        ):
            action = dashboard.action_add_item(kind)
            self.assertEqual(action["res_model"], model, kind)
            self.assertEqual(action["context"]["default_dashboard_id"], dashboard.id)
        with self.assertRaises(UserError):
            dashboard.action_add_item("res.partner")

    def test_the_item_list_names_each_kind(self):
        self.assertEqual(
            {name: item.item_type_display for name, item in self.items.items()},
            {
                "bar": "Bar Chart",
                "line": "Line Chart",
                "table": "Table",
                "pivot": "Pivot Table",
                "sources": "Multi-Line Chart",
                "heading": "Heading 1",
                "page_break": "Page Break",
            },
        )
