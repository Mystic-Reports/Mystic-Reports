import odoo.tests


@odoo.tests.tagged("post_install", "-at_install")
class TestDashboardLayoutTour(odoo.tests.HttpCase):
    """Drive layout mode in a real browser: place, move, remove, place again."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        partner_model = cls.env["ir.model"].search([("model", "=", "res.partner")])
        field_country = cls.env["ir.model.fields"].search(
            [("model_id", "=", partner_model.id), ("name", "=", "country_id")]
        )
        field_name = cls.env["ir.model.fields"].search(
            [("model_id", "=", partner_model.id), ("name", "=", "name")]
        )

        # Admin is a dashboard manager, which the layout button asks for
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {"name": "Layout Tour Dashboard", "visibility": "public"}
        )

        chart = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partners by Country",
                "widget_type": "chart",
                "chart_type": "bar",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "x_axis_field_id": field_country.id,
                "y_axis_aggregation": "count",
            }
        )
        table = cls.env["mystic.dashboard.widget"].create(
            {
                "name": "Partner List",
                "widget_type": "table",
                "table_mode": "simple",
                "model_id": partner_model.id,
                "model_name": "res.partner",
                "table_field_ids": [
                    (0, 0, {"field_id": field_name.id, "sequence": 10})
                ],
            }
        )

        for sequence, widget in enumerate([chart, table], start=1):
            cls.env["mystic.dashboard.item"].create(
                {
                    "dashboard_id": cls.dashboard.id,
                    "sequence": sequence * 10,
                    "item_model": "mystic.dashboard.widget",
                    "item_id": widget.id,
                    "size": "2",
                }
            )

    def test_dashboard_layout_tour(self):
        self.start_tour("/odoo", "dashboard_layout_tour", login="admin")

        # What the browser arranged has to be what the database holds
        layout = self.dashboard._get_layout("screen")
        self.assertTrue(layout, "layout mode should have created a layout")
        placements = layout.placement_ids.sorted(lambda p: (p.y, p.x))
        self.assertEqual(len(placements), 2)
        self.assertEqual(
            [(p.x, p.y, p.w, p.h) for p in placements],
            [(0, 0, 6, 8), (6, 0, 6, 6)],
        )

    def test_a_widget_in_no_layout_can_be_removed(self):
        self.start_tour("/odoo", "dashboard_layout_remove_tour", login="admin")

        self.assertEqual(
            sorted(self.dashboard.item_ids.mapped("item_name")),
            ["Partners by Country", "Partners by Country copy"],
        )

    def test_layout_taller_than_the_viewport_scrolls(self):
        """A grid taller than the screen (two tall columns, two beneath, one
        full-width) scrolls to its last widget."""
        geometry = [
            (0, 0, 6, 23),
            (6, 0, 6, 25),
            (0, 23, 6, 12),
            (6, 25, 6, 10),
            (0, 35, 12, 11),
        ]
        widgets = self.dashboard.item_ids
        items = widgets + self.env["mystic.dashboard.item"].create(
            [
                {
                    "dashboard_id": self.dashboard.id,
                    "sequence": 30 + index * 10,
                    "item_model": widgets[index % len(widgets)].item_model,
                    "item_id": widgets[index % len(widgets)].item_id,
                    "size": "2",
                }
                for index in range(len(geometry) - len(widgets))
            ]
        )

        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "screen"}
        )
        for item, (x, y, w, h) in zip(items, geometry, strict=True):
            self.env["mystic.dashboard.layout.placement"].create(
                {
                    "layout_id": layout.id,
                    "item_id": item.id,
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                }
            )

        self.start_tour("/odoo", "dashboard_layout_scroll_tour", login="admin")

    def test_multi_source_widget_fits_its_cell(self):
        """The multi-source widget fits its cell as the data widgets do."""
        partner_model = self.env["ir.model"].search([("model", "=", "res.partner")])
        create_date = self.env["ir.model.fields"].search(
            [("model_id", "=", partner_model.id), ("name", "=", "create_date")]
        )
        multi = self.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Partners over time",
                "x_axis_interval": "month",
                "data_source_ids": [
                    (
                        0,
                        0,
                        {
                            "label": "Partners",
                            "model_id": partner_model.id,
                            "model_name": "res.partner",
                            "date_field_id": create_date.id,
                            "aggregation": "count",
                            "chart_type": "bar",
                        },
                    )
                ],
            }
        )
        item = self.env["mystic.dashboard.item"].create(
            {
                "dashboard_id": self.dashboard.id,
                "sequence": 30,
                "item_model": "mystic.dashboard.multi.widget",
                "item_id": multi.id,
                "size": "4",
            }
        )
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "screen"}
        )
        self.env["mystic.dashboard.layout.placement"].create(
            {
                "layout_id": layout.id,
                "item_id": item.id,
                "x": 0,
                "y": 0,
                "w": 12,
                "h": 6,
            }
        )

        self.start_tour("/odoo", "dashboard_multi_widget_fit_tour", login="admin")

    def test_a_table_grows_with_its_rows(self):
        """A table fitting its content pushes the chart below down; its
        stored height is unchanged."""
        chart, table = self.dashboard.item_ids.sorted("sequence")
        layout = self.env["mystic.dashboard.layout"].create(
            {"dashboard_id": self.dashboard.id, "kind": "screen"}
        )
        self.env["mystic.dashboard.layout.placement"].create(
            [
                {
                    "layout_id": layout.id,
                    "item_id": table.id,
                    "x": 0,
                    "y": 0,
                    "w": 6,
                    "h": 2,
                },
                {
                    "layout_id": layout.id,
                    "item_id": chart.id,
                    "x": 0,
                    "y": 2,
                    "w": 6,
                    "h": 6,
                },
            ]
        )

        self.start_tour("/odoo", "dashboard_fit_content_tour", login="admin")

        placement = layout.placement_ids.filtered(lambda p: p.item_id == table)
        self.assertTrue(placement.fit_content)
        self.assertEqual((placement.y, placement.h), (0, 2))
        # Dropped just below the grown table: stored just below its two rows
        below = layout.placement_ids.filtered(lambda p: p.item_id == chart)
        self.assertEqual((below.x, below.y), (0, 2))

    def test_print_layout_tour(self):
        """Edit the print layout: pages, paper, the layout the dashboard opens
        on, and back to the screen one."""
        self.start_tour("/odoo", "dashboard_print_layout_tour", login="admin")

        layout = self.dashboard._get_layout("print")
        self.assertEqual(layout.paper, "a2")
        self.assertEqual(layout.orientation, "landscape")
        self.assertEqual(layout.placement_ids.allow_page_break, False)
        self.assertEqual(self.dashboard._opening_layout(), layout)
