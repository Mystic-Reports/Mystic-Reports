import json
from urllib.parse import urlencode

from odoo import Command
from odoo.tests import HttpCase, tagged
from odoo.tests.common import TransactionCase


def add_widgets(env, dashboard):
    """A heading, and a table whose title and note follow the dashboard
    period."""
    text = env["mystic.dashboard.static.widget"].create(
        {
            "name": "Placeholder Heading",
            "static_type": "text",
            "text_style": "paragraph",
            "text_content": "<p>Report for {period} with {unknown} kept</p>",
        }
    )
    env["mystic.dashboard.item"].create(
        {"dashboard_id": dashboard.id, "item_model": text._name, "item_id": text.id}
    )
    add_table(env, dashboard, "Placeholder Table", title="Hits / misses for {period}")


def add_table(env, dashboard, name, **values):
    """A table of partners on the dashboard, its note naming its period."""
    fields_of = env["ir.model.fields"]
    table = env["mystic.dashboard.widget"].create(
        {
            "name": name,
            "widget_type": "table",
            "table_mode": "simple",
            "model_id": env["ir.model"]._get("res.partner").id,
            "table_field_ids": [
                Command.create({"field_id": fields_of._get("res.partner", "name").id})
            ],
            "date_field_id": fields_of._get("res.partner", "create_date").id,
            "note": "<p>Figures for {period_label}</p>",
            **values,
        }
    )
    env["mystic.dashboard.item"].create(
        {"dashboard_id": dashboard.id, "item_model": table._name, "item_id": table.id}
    )
    return table


class TestPlaceholderValues(TransactionCase):
    """The text placeholders read, in English (US) dates."""

    freeze_time = "2026-10-15 10:00:00"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dashboard = cls.env["mystic.dashboard"].create({"name": "Placeholders"})

    def placeholders(self, tz="UTC", **period):
        context = self.env["mystic.dashboard.period.mixin"]._dashboard_period_context(
            period
        )
        return self.dashboard.with_context(tz=tz, **context)._placeholders()

    def test_a_single_day_reads_as_one_date_and_a_longer_period_as_two(self):
        day = self.placeholders(period="yesterday")["dashboard"]
        week = self.placeholders(period="last_7_days")["dashboard"]

        self.assertEqual(
            [day["period"], day["start_date"], day["end_date"], day["period_label"]],
            ["10/14/2026", "10/14/2026", "10/14/2026", "Yesterday"],
        )
        self.assertEqual(
            [week["period"], week["start_date"], week["end_date"]],
            ["10/09/2026 – 10/15/2026", "10/09/2026", "10/15/2026"],
        )

    def test_a_range_of_moments_reads_in_the_user_s_timezone(self):
        # Kyiv is three hours ahead of UTC until the clocks go back on the 25th
        night = self.placeholders(
            tz="Europe/Kyiv",
            period="custom",
            custom_start="2026-10-13 03:00:00",
            custom_end="2026-10-14 03:00:00",
        )["dashboard"]
        shift = self.placeholders(
            tz="Europe/Kyiv",
            period="custom",
            custom_start="2026-10-14 03:00:00",
            custom_end="2026-10-14 15:00:00",
        )["dashboard"]

        self.assertEqual(night["period"], "10/13/2026 06:00 – 10/14/2026 06:00")
        self.assertEqual(
            [night["end_date"], night["end_datetime"], night["period_label"]],
            ["10/14/2026", "10/14/2026 06:00", night["period"]],
        )
        self.assertEqual(shift["period"], "10/14/2026 06:00 – 18:00")
        self.assertEqual(
            [night["date_today"], night["datetime_now"]],
            ["10/15/2026", "10/15/2026 13:00"],
        )

    def test_a_range_ending_at_midnight_ends_with_the_day_before(self):
        values = self.placeholders(
            period="custom",
            custom_start="2026-10-01 00:00:00",
            custom_end="2026-10-10 00:00:00",
        )["dashboard"]

        self.assertEqual(
            [values["period"], values["end_date"], values["end_datetime"]],
            ["10/01/2026 – 10/09/2026", "10/09/2026", "10/10/2026 00:00"],
        )

    def test_a_title_or_note_names_the_period_of_its_own_widget_s_figures(self):
        following = add_table(self.env, self.dashboard, "Following")
        own = add_table(
            self.env,
            self.dashboard,
            "Own",
            override_dashboard_period=True,
            period_type="last_month",
            title="Flights for {period}",
            note=False,
        )
        undated = add_table(self.env, self.dashboard, "Undated", date_field_id=False)

        widgets = self.placeholders(period="yesterday")["widgets"]

        self.assertEqual(widgets[f"data_{following.id}"]["period"], "10/14/2026")
        self.assertEqual(
            [
                widgets[f"data_{own.id}"]["period"],
                widgets[f"data_{own.id}"]["period_label"],
            ],
            ["09/01/2026 – 09/30/2026", "Last Month"],
        )
        # No date field: the period filters none of its records
        self.assertEqual(widgets[f"data_{undated.id}"]["period"], "")

    def test_every_kind_with_text_reads_the_values_under_its_own_key(self):
        """A text widget and a multi-source widget's title take the dashboard
        period's values, each under "<kind>_<id>" as its data go; a page
        break, or a widget with no text, has none."""
        on_dashboard = {"default_dashboard_id": self.dashboard.id}
        Static = self.env["mystic.dashboard.static.widget"].with_context(**on_dashboard)
        Multi = self.env["mystic.dashboard.multi.widget"].with_context(**on_dashboard)
        text = Static.create(
            {
                "name": "Heading",
                "static_type": "text",
                "text_content": "<p>Report for {period}</p>",
            }
        )
        Static.create({"name": "Break", "static_type": "page_break"})
        sources = Multi.create({"name": "Sources", "title": "Sources for {period}"})
        Multi.create({"name": "Silent"})

        placeholders = self.placeholders(period="yesterday")

        self.assertEqual(
            sorted(placeholders["widgets"]),
            sorted([f"static_{text.id}", f"multi_{sources.id}"]),
        )
        for values in placeholders["widgets"].values():
            self.assertEqual(values["period"], "10/14/2026")


# Run on the print page once ``expected`` is set: the page's text, as written
# (the header's capitals are only its style), holds each of them
PRINT_PAGE_CHECK = """
const started = Date.now();
(function check() {
    if (!document.body.dataset.printReady) {
        if (Date.now() - started > 20000) {
            throw new Error("the page never became ready");
        }
        return setTimeout(check, 50);
    }
    const text = document.querySelector(".o_dashboard_canvas").textContent;
    for (const line of expected) {
        if (!text.includes(line)) {
            throw new Error(`"${line}" is not on the page: ${text}`);
        }
    }
    console.log("test successful");
})();
"""


@tagged("post_install", "-at_install")
class TestPlaceholdersShown(HttpCase):
    """The placeholders as a viewer reads them, on screen and on paper."""

    def setUp(self):
        super().setUp()
        self.env.ref("base.user_admin").tz = "UTC"
        self.dashboard = self.env["mystic.dashboard"].create(
            {
                "name": "Placeholder Tour Dashboard",
                "visibility": "public",
                "default_config": {
                    "period": "custom",
                    "customStart": "2026-10-13 06:00:00",
                    "customEnd": "2026-10-14 06:00:00",
                    "filterType": "datetime",
                },
            }
        )
        add_widgets(self.env, self.dashboard)

    def test_the_text_follows_the_period_on_screen(self):
        self.start_tour("/odoo", "placeholders_tour", login="admin")

    def test_the_print_page_fills_the_placeholders(self):
        add_table(
            self.env,
            self.dashboard,
            "Placeholder Own",
            title="Flights for {period}",
            override_dashboard_period=True,
            period_type="custom",
            custom_start_date="2026-09-01 00:00:00",
            custom_end_date="2026-10-01 00:00:00",
        )
        self.env["mystic.dashboard.multi.widget"].with_context(
            default_dashboard_id=self.dashboard.id
        ).create(
            {
                "name": "Placeholder Sources",
                "title": "Sources for {period}",
                "data_source_ids": [
                    Command.create(
                        {
                            "label": "Partners",
                            "model_id": self.env["ir.model"]._get("res.partner").id,
                            "date_field_id": self.env["ir.model.fields"]
                            ._get("res.partner", "create_date")
                            .id,
                        }
                    )
                ],
            }
        )
        period = {
            "period": "custom",
            "custom_start": "2026-10-13 06:00:00",
            "custom_end": "2026-10-14 06:00:00",
            "filter_type": "datetime",
        }
        self._check_print_page(
            urlencode(period),
            [
                "Report for 10/13/2026 06:00 – 10/14/2026 06:00 with {unknown} kept",
                "Figures for 10/13/2026 06:00 – 10/14/2026 06:00",
                "Figures for 09/01/2026 – 09/30/2026",
                "Flights for 09/01/2026 – 09/30/2026",
                "Hits / misses for 10/13/2026 06:00 – 10/14/2026 06:00",
                "Sources for 10/13/2026 06:00 – 10/14/2026 06:00",
            ],
        )

    def test_a_print_naming_no_period_shows_the_one_the_dashboard_opens_with(self):
        self._check_print_page(
            "",
            [
                "Report for 10/13/2026 06:00 – 10/14/2026 06:00 with {unknown} kept",
                "Hits / misses for 10/13/2026 06:00 – 10/14/2026 06:00",
            ],
        )

    def _check_print_page(self, query, expected):
        """Open the print page at ``query`` and, once it is ready, check that
        its text holds each of ``expected``."""
        self.browser_js(
            f"/mystic_dashboard/print/{self.dashboard.id}?{query}",
            f"const expected = {json.dumps(expected)};" + PRINT_PAGE_CHECK,
            login="admin",
        )


@tagged("post_install", "-at_install")
class TestExcelSheetName(HttpCase):
    def test_a_title_excel_refuses_as_a_sheet_name_still_exports(self):
        """The export names its sheet after the widget's title, and Excel
        refuses some characters a title holds, as dates do in English (US)."""
        self.browser_js(
            "/odoo",
            """
            const {buildExcelExportPayload} = odoo.loader.modules.get(
                "@mystic_reports_dashboard/dashboard/data_widget"
            );
            const payload = buildExcelExportPayload(
                {type: "simple_table", col_headers: ["Name"], rows: [{cells: ["A"]}]},
                "'Hits / misses [all]: 10/14/2026 – 10/15/2026?'"
            );
            const body = new FormData();
            body.append("data", JSON.stringify(payload));
            body.append("csrf_token", odoo.csrf_token);
            fetch("/mystic_dashboard/pivot/export_xlsx", {
                method: "POST",
                body,
            }).then((response) => {
                if (!response.ok) {
                    throw new Error(`the export failed: ${response.status}`);
                }
                console.log("test successful");
            });
            """,
            ready="odoo.isReady",
            login="admin",
        )
