# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import Command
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
                {"chart_type": "line", "x_axis_interval": "month"},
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
