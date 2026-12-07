"""Which palette a chart is drawn with, as the dashboard and the preview send it."""

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestChartPalette(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Palette = cls.env["mystic.dashboard.palette"]
        cls.default, cls.dashboard_palette, cls.own = (
            cls._palette(name, colors)
            for name, colors in [
                ("Default", ["#111111", "#222222"]),
                ("Dashboard", ["#333333"]),
                ("Own", ["#444444", "#555555", "#666666"]),
            ]
        )
        cls._set_default(cls.default)

        partner_model = cls.env["ir.model"]._get("res.partner")
        name_field = cls.env["ir.model.fields"]._get("res.partner", "name")
        cls.dashboard = cls.env["mystic.dashboard"].create(
            {"name": "Palettes", "palette_id": cls.dashboard_palette.id}
        )
        chart = {
            "widget_type": "chart",
            "chart_type": "bar",
            "model_id": partner_model.id,
            "x_axis_field_id": name_field.id,
        }
        cls.own_chart = cls.env["mystic.dashboard.widget"].create(
            {**chart, "name": "Own palette", "palette_id": cls.own.id}
        )
        cls.chart = cls.env["mystic.dashboard.widget"].create(
            {**chart, "name": "No palette"}
        )
        cls.multi = cls.env["mystic.dashboard.multi.widget"].create(
            {"name": "Sources", "x_axis_interval": "month"}
        )
        cls._place(cls.dashboard, cls.own_chart, cls.chart, cls.multi)

    @classmethod
    def _palette(cls, name, colors):
        return cls.Palette.create(
            {
                "name": name,
                "color_ids": [(0, 0, {"color": color}) for color in colors],
            }
        )

    @classmethod
    def _set_default(cls, palette):
        """Choose the default palette in the settings."""
        cls.env["res.config.settings"].create(
            {"mystic_dashboard_palette_id": palette.id}
        ).execute()

    @classmethod
    def _place(cls, dashboard, *widgets):
        cls.env["mystic.dashboard.item"].create(
            [
                {
                    "dashboard_id": dashboard.id,
                    "item_model": widget._name,
                    "item_id": widget.id,
                }
                for widget in widgets
            ]
        )

    def _palettes_on(self, dashboard):
        result = self.make_jsonrpc_request(
            "/web/dataset/call_kw/get_view_data",
            {
                "model": "mystic.dashboard",
                "method": "get_view_data",
                "args": [dashboard.ids],
                "kwargs": {},
            },
        )
        return {widget["name"]: widget["palette"] for widget in result["widgets"]}

    def _preview_palette(self, widget, **config):
        return self.make_jsonrpc_request(
            "/web/dataset/call_kw/dashboard_preview",
            {
                "model": widget._name,
                "method": "dashboard_preview",
                "args": [
                    {
                        "widget_id": widget.id,
                        "widget_type": "chart",
                        "chart_type": "bar",
                        "model_id": widget.model_id.id,
                        "x_axis_field_id": widget.x_axis_field_id.id,
                        **config,
                    }
                ],
                "kwargs": {},
            },
        )["palette"]

    def test_a_chart_takes_its_own_palette_else_the_dashboard_s(self):
        self.authenticate("admin", "admin")
        palettes = self._palettes_on(self.dashboard)
        self.assertEqual(
            palettes["Own palette"]["colors"], self.own.color_ids.mapped("color")
        )
        self.assertEqual(palettes["No palette"]["colors"], ["#333333"])
        self.assertEqual(palettes["Sources"]["colors"], ["#333333"])

    def test_a_colour_scale_without_a_palette_uses_red_yellow_green(self):
        """A scale is a gradient, so an empty one takes Red-Yellow-Green
        rather than the dashboard's chart palette."""
        self.authenticate("admin", "admin")
        partner_model = self.env["ir.model"]._get("res.partner")
        name_field = self.env["ir.model.fields"]._get("res.partner", "name")
        pivot = self.env["mystic.dashboard.widget"].create(
            {
                "name": "Scale",
                "widget_type": "table",
                "table_mode": "pivot",
                "model_id": partner_model.id,
                "pivot_color_scale": "row",
                "pivot_dimension_ids": [(0, 0, {"field_id": name_field.id})],
                "pivot_measure_ids": [(0, 0, {"aggregation": "count"})],
            }
        )
        self._place(self.dashboard, pivot)
        scale = self.env.ref("mystic_reports_dashboard.palette_red_yellow_green")

        def colors():
            return self._palettes_on(self.dashboard)["Scale"]["colors"]

        self.assertEqual(colors(), scale.color_ids.mapped("color"))
        self.assertTrue(self._palettes_on(self.dashboard)["Scale"]["sequential"])
        preview = self.make_jsonrpc_request(
            "/web/dataset/call_kw/dashboard_preview",
            {
                "model": pivot._name,
                "method": "dashboard_preview",
                "args": [
                    {
                        "widget_id": pivot.id,
                        "widget_type": "table",
                        "table_mode": "pivot",
                        "model_id": partner_model.id,
                        "pivot_color_scale": "row",
                    }
                ],
                "kwargs": {},
            },
        )
        self.assertEqual(preview["palette"]["colors"], scale.color_ids.mapped("color"))

        pivot.pivot_color_scale = "none"
        self.assertEqual(colors(), ["#333333"])

        pivot.pivot_color_scale = "table"
        pivot.palette_id = self.own
        self.assertEqual(colors(), ["#444444", "#555555", "#666666"])

    def test_a_dashboard_without_palette_draws_with_the_default_one(self):
        self.authenticate("admin", "admin")
        self.dashboard.palette_id = False
        self.assertEqual(
            self._palettes_on(self.dashboard)["No palette"]["colors"],
            ["#111111", "#222222"],
        )
        self._set_default(self.Palette)
        self.assertIsNone(self._palettes_on(self.dashboard)["No palette"])
        # A deleted default palette leaves the built-in one
        self._set_default(self.own)
        self.own.unlink()
        self.assertIsNone(self._palettes_on(self.dashboard)["No palette"])

    def test_a_colour_without_dark_value_is_the_same_in_dark_mode(self):
        self.own.color_ids[1].dark_color = "#ababab"
        self.assertEqual(
            self.own._chart_data(),
            {
                "sequential": False,
                "colors": ["#444444", "#555555", "#666666"],
                "dark_colors": ["#444444", "#ababab", "#666666"],
                "keys": self.own.color_ids.ids,
            },
        )

    def test_a_palette_needs_a_colour(self):
        with self.assertRaises(ValidationError):
            self.Palette.create({"name": "Empty", "color_ids": []})
        with self.assertRaises(ValidationError):
            self.dashboard_palette.color_ids = [(5, 0, 0)]
        with self.assertRaises(ValidationError):
            self.dashboard_palette.kind = "sequential"

    def test_the_shipped_palettes_pass_the_checks(self):
        shipped = self.Palette.search([]).filtered("is_system")
        self.assertEqual(len(shipped), 5)
        shipped._check_color_ids()
        shipped.color_ids._check_color_codes()

    def test_a_shipped_palette_is_archived_or_duplicated_not_changed(self):
        admin = self.env.ref("base.user_admin")
        blues = self.env.ref("mystic_reports_dashboard.palette_blues").with_user(admin)
        Colors = self.env["mystic.dashboard.palette.color"].with_user(admin)
        changes = {
            "rename": lambda: blues.write({"name": "Mine"}),
            "recolour": lambda: blues.color_ids[0].write({"color": "#000000"}),
            "add a colour": lambda: Colors.create(
                {"palette_id": blues.id, "color": "#000000"}
            ),
            "add through the palette": lambda: blues.write(
                {"color_ids": [Command.create({"color": "#000000"})]}
            ),
            "remove a colour": lambda: blues.color_ids[0].unlink(),
            "delete": blues.unlink,
        }
        for change, run in changes.items():
            with self.subTest(change=change), self.assertRaises(UserError):
                run()
        blues.action_archive()
        self.assertFalse(blues.active)
        variant = blues.copy()
        self.assertFalse(variant.is_system)
        self.assertEqual(variant.name, "Blues (copy)")
        variant.color_ids[0].color = "#000000"
        self.assertEqual(variant.color_ids[0].color, "#000000")

    def test_a_colour_is_a_six_digit_code(self):
        for code in ("red", "#abc", "c9daf8"):
            with self.subTest(code=code), self.assertRaises(ValidationError):
                self.own.color_ids[0].dark_color = code

    def test_a_colour_is_typed_as_its_code(self):
        self.start_tour("/odoo", "palette_form_tour", login="admin")
        colors = self.Palette.search([("name", "=", "Tour Codes")]).color_ids
        self.assertEqual(colors.mapped("color"), ["#c9daf8"])
        self.assertEqual(colors.mapped("dark_color"), ["#aabbcc"])

    def test_the_preview_draws_with_the_palette_of_the_widget_s_dashboard(self):
        self.authenticate("admin", "admin")
        self.assertEqual(self._preview_palette(self.chart)["colors"], ["#333333"])
        self.assertEqual(
            self._preview_palette(self.chart, palette_id=self.own.id)["colors"],
            ["#444444", "#555555", "#666666"],
        )
        # On two dashboards there is no telling which one: the default palette
        self._place(self.env["mystic.dashboard"].create({"name": "Second"}), self.chart)
        self.assertEqual(
            self._preview_palette(self.chart)["colors"], ["#111111", "#222222"]
        )

    def test_charts_are_drawn_with_the_palette(self):
        """The palette reaches the browser: the slices of a pie, the sources
        of a multi-source chart and the pie's preview take its colours."""
        self.env["res.partner"].create(
            [
                {"name": f"PLT-{kind}", "type": kind}
                for kind in ("contact", "invoice", "delivery")
            ]
        )
        palette = self._palette("Tour", ["#aa0000", "#00aa00", "#0000aa"])
        dashboard = self.env["mystic.dashboard"].create(
            {
                "name": "Palette Tour Dashboard",
                "visibility": "public",
                "palette_id": palette.id,
            }
        )
        partner_model = self.env["ir.model"]._get("res.partner")
        fields_of = self.env["ir.model.fields"]
        pie = self.env["mystic.dashboard.widget"].create(
            {
                "name": "Palette Tour Pie",
                "widget_type": "chart",
                "chart_type": "pie",
                "model_id": partner_model.id,
                "x_axis_field_id": fields_of._get("res.partner", "type").id,
                "domain": "[('name', 'like', 'PLT-')]",
            }
        )
        source = {
            "model_id": partner_model.id,
            "model_name": "res.partner",
            "date_field_id": fields_of._get("res.partner", "create_date").id,
            "aggregation": "count",
            "chart_type": "bar",
        }
        sources = self.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Palette Tour Sources",
                "x_axis_interval": "month",
                "data_source_ids": [
                    (0, 0, {**source, "label": label, "sequence": sequence})
                    for sequence, label in enumerate(["First", "Second"])
                ],
            }
        )
        self._place(dashboard, pie, sources, *self._ordered_pies(pie))
        self.start_tour("/odoo", "chart_palette_tour", login="admin")

    def test_a_multi_source_widget_previews_as_its_dashboard_draws_it(self):
        """Its form's preview draws its sources, a bar and a line, in order and
        in the palette of the dashboard it is on: the sources travel from the
        form to the server as the form holds them. A source changed in its
        own form is drawn changed once saved."""
        palette = self._palette("Preview", ["#aa0000", "#00aa00", "#0000aa"])
        dashboard = self.env["mystic.dashboard"].create(
            {
                "name": "Preview Tour Dashboard",
                "visibility": "public",
                "palette_id": palette.id,
            }
        )
        partner_model = self.env["ir.model"]._get("res.partner")
        create_date = self.env["ir.model.fields"]._get("res.partner", "create_date")
        sources = self.env["mystic.dashboard.multi.widget"].create(
            {
                "name": "Preview Tour Sources",
                "x_axis_interval": "month",
                "data_source_ids": [
                    (
                        0,
                        0,
                        {
                            "label": label,
                            "sequence": sequence,
                            "model_id": partner_model.id,
                            "date_field_id": create_date.id,
                            "aggregation": "count",
                            "chart_type": chart_type,
                        },
                    )
                    for sequence, (label, chart_type) in enumerate(
                        [("First", "bar"), ("Second", "line")]
                    )
                ],
            }
        )
        self._place(dashboard, sources)
        self.start_tour("/odoo", "multi_source_preview_tour", login="admin")

    def test_a_value_takes_the_same_colour_whatever_the_chart_s_order(self):
        """A pie sorts its slices by size, a chart its series by name: two
        names ranking the same hue of the built-in palette first take the
        same colours on both."""
        self._set_default(self.Palette)
        self.env["res.partner"].create(
            [{"name": name} for name in ("PCO-A", "PCO-I", "PCO-I")]
        )
        fields_of = self.env["ir.model.fields"]
        name_field = fields_of._get("res.partner", "name")
        chart = {
            "widget_type": "chart",
            "model_id": self.env["ir.model"]._get("res.partner").id,
            "domain": "[('name', 'like', 'PCO-')]",
        }
        widgets = self.env["mystic.dashboard.widget"].create(
            [
                {
                    **chart,
                    "name": "Colour Tour Slices",
                    "chart_type": "pie",
                    "x_axis_field_id": name_field.id,
                },
                {
                    **chart,
                    "name": "Colour Tour Series",
                    "chart_type": "bar",
                    "x_axis_field_id": fields_of._get("res.partner", "type").id,
                    "series_field_id": name_field.id,
                },
            ]
        )
        dashboard = self.env["mystic.dashboard"].create(
            {"name": "Colour Tour Dashboard", "visibility": "public"}
        )
        self._place(dashboard, *widgets)
        self.start_tour("/odoo", "chart_colour_order_tour", login="admin")

    def _ordered_pies(self, pie):
        """Two pies whose slices, sorted by size, would not be in data order:
        partners per month on a sequential palette, and per type with a
        group set pinning the colour of the type listed first."""
        counts = {"2026-01-15": 1, "2026-02-15": 3, "2026-03-15": 2}
        for day, count in counts.items():
            partners = self.env["res.partner"].create(
                [{"name": f"PSQ-{day}-{index}"} for index in range(count)]
            )
            self.env.cr.execute(
                "UPDATE res_partner SET create_date = %s WHERE id IN %s",
                (day, tuple(partners.ids)),
            )
        self.env["res.partner"].invalidate_model(["create_date"])
        sequential = self._palette("Months", ["#c9daf8", "#1c4587"])
        sequential.kind = "sequential"
        fields_of = self.env["ir.model.fields"]
        months = pie.copy(
            {
                "name": "Palette Tour Months",
                "x_axis_field_id": fields_of._get("res.partner", "create_date").id,
                "x_axis_interval": "month",
                "domain": "[('name', 'like', 'PSQ-')]",
                "palette_id": sequential.id,
            }
        )
        self.env["res.partner"].create(
            [
                {"name": f"PPN-{kind}-{index}", "type": kind}
                for kind, count in (("contact", 3), ("delivery", 2), ("invoice", 1))
                for index in range(count)
            ]
        )
        types = self.env["dataviz.group.set"].create(
            {
                "name": "Pinned invoice",
                "target_type": "selection",
                "model_id": pie.model_id.id,
                "field_id": pie.x_axis_field_id.id,
                "line_ids": [
                    (0, 0, {"selection_value": "invoice", "color": "#123456"})
                ],
            }
        )
        pinned = pie.copy(
            {
                "name": "Palette Tour Pinned",
                "domain": "[('name', 'like', 'PPN-')]",
                "x_axis_groups_policy": "listed_found",
                "x_axis_group_set_id": types.id,
            }
        )
        return months, pinned
