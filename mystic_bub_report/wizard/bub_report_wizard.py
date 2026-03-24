from odoo import fields, models

from ..tools.dashboard_builder import BubDashboardBuilder

# ---------------------------------------------------------------------------
# Domain-extra constants (raw strings — the builder wraps them)
# ---------------------------------------------------------------------------

DOMAIN_RECON = (
    "('drone_type_id.code', 'in'," " ['reconnaissance-copter', 'reconnaissance-wing'])"
)

DOMAIN_STRIKE_HITS = (
    "('result_id.code', 'in', ['destroyed', 'damaged']),"
    " ('target_type_id.code', 'not in',"
    " ['personnel', 'mine-layering', 'delivery'])"
)

DOMAIN_FPV_FAILURE = (
    "('drone_type_id.code', '=', 'fpv-kamikaze'),"
    " ('result_id.category', '=', 'failure')"
)

DOMAIN_SUPPORT_MISSIONS = (
    "('mission_type_id.code', 'in'," " ['mine-layering', 'delivery', 'interception'])"
)

DOMAIN_HEAVY_BOMBER = "('drone_type_id.code', '=', 'heavy-bomber')"

DOMAIN_LOST_HEAVY = (
    "('is_drone_lost', '=', True)," " ('drone_type_id.code', '=', 'heavy-bomber')"
)

DOMAIN_LOST_COPTER = (
    "('is_drone_lost', '=', True),"
    " ('drone_type_id.code', '=', 'reconnaissance-copter')"
)


class BubReportWizard(models.TransientModel):
    _name = "mystic.bub.report.wizard"
    _description = "BUB Report Generator"

    unit_id = fields.Many2one(
        "tau.unit",
        string="L2 Unit",
        required=True,
        domain="[('subordination_level', '=', 'l2')]",
    )
    date_start = fields.Date(required=True)
    date_end = fields.Date(required=True)

    def action_generate(self):
        self.ensure_one()
        dashboard = self._find_or_create_dashboard()
        self._clear_dashboard(dashboard)
        self._populate_dashboard(dashboard)
        self._set_period(dashboard)
        return self._open_dashboard(dashboard)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _find_or_create_dashboard(self):
        name = f"БУБ: {self.unit_id.name}"
        existing = self.env["mystic.dashboard"].search(
            [("name", "=", name)],
            limit=1,
        )
        if existing:
            return existing
        return self.env["mystic.dashboard"].create(
            {
                "name": name,
                "visibility": "shared",
                "viewer_group_ids": [
                    (4, self.env.ref("base.group_user").id),
                ],
            }
        )

    def _clear_dashboard(self, dashboard):
        """Delete all existing items and their underlying widgets."""
        for item in dashboard.item_ids:
            widget = self.env[item.item_model].browse(item.item_id)
            if widget.exists():
                widget.unlink()
            item.unlink()

    def _set_period(self, dashboard):
        dashboard.default_config = {
            "period": "this_month",
            "filterType": "date",
            "customStart": f"{self.date_start} 00:00:00",
            "customEnd": f"{self.date_end} 23:59:59",
        }

    def _open_dashboard(self, dashboard):
        return {
            "type": "ir.actions.client",
            "tag": "mystic_dashboard.dashboard_action",
            "context": {"active_id": dashboard.id},
        }

    # ------------------------------------------------------------------
    # Dashboard population
    # ------------------------------------------------------------------

    def _populate_dashboard(self, dashboard):  # noqa: C901
        b = BubDashboardBuilder(self.env, dashboard, self.unit_id.id)
        unit_name = self.unit_id.name

        # =================================================================
        # HEADER
        # =================================================================
        b.add_text(
            f"Ключові показники ефективності БпС {unit_name}"
            f" за період {self.date_start} - {self.date_end}",
            style="heading_2",
        )

        # =================================================================
        # SURVEILLANCE
        # =================================================================
        b.add_text(
            "Результати роботи БПЛА типу Mavic"
            " (розвідка, корегування, спостереження)",
            style="heading_3",
        )

        b.add_pivot(
            name="Забезпечення спостереження розрахунками БпЛА за період",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_RECON,
            row_field="unit_id",
            measure_field="duration",
            measure_agg="sum",
            col_field="drone_type_id",
        )

        b.add_chart(
            name="Забезпечення спостереження підрозділами за тиждень",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_RECON,
            x_field="unit_id",
            y_field="duration",
            y_agg="sum",
            chart_type="bar",
            series_field="drone_type_id",
        )

        b.add_chart(
            name="Кількість годин спостереження по підрозділах (по днях)",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_RECON,
            x_field="date",
            y_field="duration",
            y_agg="sum",
            chart_type="bar",
            series_field="unit_id",
            override_period="last_month",
            show_stacked=True,
            x_axis_interval="day",
        )

        b.add_chart(
            name="Кількість годин спостереження по підрозділах (по тижнях)",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_RECON,
            x_field="date",
            y_field="duration",
            y_agg="sum",
            chart_type="bar",
            series_field="unit_id",
            override_period="this_year",
            show_stacked=True,
            x_axis_interval="week",
        )

        b.add_page_break()

        # =================================================================
        # STRIKE RESULTS
        # =================================================================
        b.add_text(
            "Результати роботи ударних БпС за період",
            style="heading_3",
        )

        b.add_pivot(
            name="Результати роботи ударних БпС за період",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_STRIKE_HITS,
            row_field="target_type_id",
            measure_field="result_quantity",
            measure_agg="sum",
            col_field="drone_type_id",
        )

        b.add_chart(
            name="Розподіл уражень",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_STRIKE_HITS,
            x_field="target_type_id",
            y_field="result_quantity",
            y_agg="sum",
            chart_type="pie",
            size="2",
        )

        b.add_pivot(
            name="Ураження особового складу",
            model_name="bbps.drone.flight",
            domain_extra=None,
            row_field="unit_id",
            measure_field="result_200",
            measure_agg="sum",
            extra_measures=[("result_300", "sum")],
        )

        # =================================================================
        # SUCCESS RATES
        # =================================================================
        b.add_text(
            "Відомості по успішності використанню БпЛА",
            style="heading_3",
        )

        b.add_pivot(
            name="Відомості по успішності використанню БпЛА за період",
            model_name="mystic.bub.success.rate",
            domain_extra=None,
            row_field="drone_type_id",
            measure_field="total_flights",
            measure_agg="sum",
            col_field="unit_id",
            extra_measures=[
                ("successful_flights", "sum"),
                ("fired_at_flights", "sum"),
                ("failed_flights", "sum"),
            ],
        )

        b.add_page_break()

        # =================================================================
        # FLIGHT DYNAMICS
        # =================================================================
        b.add_text(
            "Кількість вильотів БпЛА у динаміці",
            style="heading_3",
        )

        b.add_chart(
            name="Кількість вильотів БпЛА у динаміці (по днях)",
            model_name="fa.drone.flight.report.view.daily",
            domain_extra=None,
            x_field="date",
            y_field="total_flights",
            y_agg="sum",
            chart_type="line",
            series_field="drone_type_id",
            override_period="last_month",
            x_axis_interval="day",
        )

        b.add_chart(
            name="Кількість вильотів БпЛА у динаміці (по тижнях)",
            model_name="fa.drone.flight.report.view.weekly",
            domain_extra=None,
            x_field="week_start",
            y_field="total_flights",
            y_agg="sum",
            chart_type="line",
            series_field="drone_type_id",
            date_field="week_start",
            override_period="this_year",
            x_axis_interval="week",
        )

        # FPV failure reasons — after flight dynamics
        b.add_pivot(
            name=(
                "Частка та співвідношення кількості"
                " неуспішних вильотів FPV за звітний період"
            ),
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_FPV_FAILURE,
            row_field="result_id",
            measure_field=None,
            measure_agg="count",
            col_field="unit_id",
        )

        b.add_page_break()

        # =================================================================
        # SUPPORT TASKS
        # =================================================================
        b.add_text(
            "Додаткові відомості по використанню всіх типів БпЛА",
            style="heading_3",
        )

        b.add_pivot(
            name="Задачі підтримки та показники за період",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_SUPPORT_MISSIONS,
            row_field="unit_id",
            measure_field=None,
            measure_agg="count",
            col_field="mission_type_id",
        )

        b.add_chart(
            name=("Динаміка вильотів по типам місій" " для важких бомберів (по днях)"),
            model_name="fa.drone.flight.report.view.daily",
            domain_extra=DOMAIN_HEAVY_BOMBER,
            x_field="date",
            y_field="total_flights",
            y_agg="sum",
            chart_type="line",
            series_field="mission_type_id",
            override_period="last_month",
            x_axis_interval="day",
        )

        b.add_chart(
            name=(
                "Динаміка вильотів по типам місій" " для важких бомберів (по тижнях)"
            ),
            model_name="fa.drone.flight.report.view.weekly",
            domain_extra=DOMAIN_HEAVY_BOMBER,
            x_field="week_start",
            y_field="total_flights",
            y_agg="sum",
            chart_type="line",
            series_field="mission_type_id",
            date_field="week_start",
            override_period="this_year",
            x_axis_interval="week",
        )

        b.add_chart(
            name=(
                "Кількість успішних вильотів"
                " по задачам мінування за період (по днях)"
            ),
            model_name="fa.drone.flight.report.view.daily",
            domain_extra=None,
            x_field="date",
            y_field="mine_layering_flights",
            y_agg="sum",
            chart_type="bar",
            series_field="unit_id",
            override_period="last_month",
            show_stacked=True,
            x_axis_interval="day",
        )

        b.add_chart(
            name=(
                "Кількість успішних вильотів"
                " по задачам мінування за період (по тижнях)"
            ),
            model_name="fa.drone.flight.report.view.weekly",
            domain_extra=None,
            x_field="week_start",
            y_field="mine_layering_flights",
            y_agg="sum",
            chart_type="bar",
            series_field="unit_id",
            date_field="week_start",
            override_period="this_year",
            show_stacked=True,
            x_axis_interval="week",
        )

        b.add_chart(
            name=(
                "Кількість успішних вильотів" " по задачам доставки за період (по днях)"
            ),
            model_name="fa.drone.flight.report.view.daily",
            domain_extra=None,
            x_field="date",
            y_field="delivery_flights",
            y_agg="sum",
            chart_type="bar",
            series_field="unit_id",
            override_period="last_month",
            show_stacked=True,
            x_axis_interval="day",
        )

        b.add_chart(
            name=("Кількість успішних вильотів" " по задачам доставки (по тижнях)"),
            model_name="fa.drone.flight.report.view.weekly",
            domain_extra=None,
            x_field="week_start",
            y_field="delivery_flights",
            y_agg="sum",
            chart_type="bar",
            series_field="unit_id",
            date_field="week_start",
            override_period="this_year",
            show_stacked=True,
            x_axis_interval="week",
        )

        b.add_page_break()

        # =================================================================
        # LOSSES
        # =================================================================
        b.add_text(
            "Втрати БпЛА",
            style="heading_3",
        )

        b.add_pivot(
            name="Втрати важких бомберів",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_LOST_HEAVY,
            row_field="drone_model_id",
            measure_field=None,
            measure_agg="count",
            col_field="unit_id",
        )

        b.add_pivot(
            name="Втрати важких бомберів по підрозділах",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_LOST_HEAVY,
            row_field="unit_id",
            measure_field=None,
            measure_agg="count",
            col_field="drone_model_id",
        )

        b.add_pivot(
            name="Втрати розвідувальних коптерів",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_LOST_COPTER,
            row_field="unit_id",
            measure_field=None,
            measure_agg="count",
        )

        # =================================================================
        # E-SCORES (conditional)
        # =================================================================
        if self._is_module_installed("tau_e_score"):
            b.add_page_break()
            b.add_text(
                "Участь у програмі по підтвердженню ураження"
                " противника засобами БпС від ДСЗІ",
                style="heading_3",
            )

            b.add_pivot(
                name="Участь у програмі ДСЗІ за період",
                model_name="tau.e.score",
                domain_extra=None,
                row_field="unit_id",
                measure_field="score",
                measure_agg="sum",
                date_field="score_accrual_time",
            )

            b.add_chart(
                name="Участь у програмі ДСЗІ (розподіл)",
                model_name="tau.e.score",
                domain_extra=None,
                x_field="unit_id",
                y_field="score",
                y_agg="sum",
                chart_type="pie",
                date_field="score_accrual_time",
            )

    def _is_module_installed(self, module_name):
        """Check whether an Odoo module is installed."""
        module = self.env["ir.module.module"].search(
            [("name", "=", module_name), ("state", "=", "installed")],
            limit=1,
        )
        return bool(module)
