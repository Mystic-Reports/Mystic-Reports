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
                "system": True,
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
            "period": "custom",
            "filterType": "date",
            "customStart": str(self.date_start),
            "customEnd": str(self.date_end),
        }

    def _open_dashboard(self, dashboard):
        return {
            "type": "ir.actions.client",
            "tag": "mystic_dashboard",
            "params": {"dashboard_id": dashboard.id},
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
        # SECTION: SURVEILLANCE
        # =================================================================
        b.add_text(
            "Результати роботи БПЛА типу Mavic" " (розвідка, спостереження)",
            style="heading_3",
        )

        # 1 — Surveillance hours pivot
        b.add_pivot(
            name="Нальот розвідки",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_RECON,
            row_field="unit_id",
            measure_field="duration",
            measure_agg="sum",
            col_field="drone_type_id",
        )

        # 2 — Surveillance by unit bar chart
        b.add_chart(
            name="Нальот розвідки за підрозділами",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_RECON,
            x_field="unit_id",
            y_field="duration",
            y_agg="sum",
            chart_type="bar",
            series_field="drone_type_id",
        )

        # 3 — Surveillance daily stacked (30 days)
        b.add_chart(
            name="Нальот розвідки щоденно",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_RECON,
            x_field="date",
            y_field="duration",
            y_agg="sum",
            chart_type="bar",
            series_field="unit_id",
            override_period="last_month",
            show_stacked=True,
        )

        b.add_page_break()

        # =================================================================
        # SECTION: STRIKE RESULTS
        # =================================================================
        b.add_text(
            "Результати роботи ударних БпС за період",
            style="heading_3",
        )

        # 4 — Target hits pivot
        b.add_pivot(
            name="Ураження цілей",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_STRIKE_HITS,
            row_field="target_type_id",
            measure_field="result_quantity",
            measure_agg="sum",
            col_field="drone_type_id",
        )

        # 5 — Target distribution pie (half-width)
        b.add_chart(
            name="Розподіл уражень за типом цілі",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_STRIKE_HITS,
            x_field="target_type_id",
            y_field="result_quantity",
            y_agg="sum",
            chart_type="pie",
            size="2",
        )

        # 6 — Personnel hits pivot
        b.add_pivot(
            name="Ураження особового складу",
            model_name="bbps.drone.flight",
            domain_extra=None,
            row_field="unit_id",
            measure_field="result_200",
            measure_agg="sum",
            extra_measures=[("result_300", "sum")],
        )

        b.add_page_break()

        # =================================================================
        # SECTION: SUCCESS RATES
        # =================================================================
        b.add_text(
            "Відомості по успішності використанню БпЛА",
            style="heading_3",
        )

        # 7 — Success rates pivot
        b.add_pivot(
            name="Успішність вильотів",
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

        # 8 — FPV failure reasons pivot
        b.add_pivot(
            name="Причини невдач FPV",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_FPV_FAILURE,
            row_field="result_id",
            measure_field="id",
            measure_agg="count",
            col_field="unit_id",
        )

        b.add_page_break()

        # =================================================================
        # SECTION: FLIGHT DYNAMICS
        # =================================================================
        b.add_text(
            "Динаміка вильотів БпЛА",
            style="heading_3",
        )

        # 9 — Daily flight dynamics (30 days)
        b.add_chart(
            name="Динаміка вильотів щоденно",
            model_name="fa.drone.flight.report.view.daily",
            domain_extra=None,
            x_field="date",
            y_field="total_flights",
            y_agg="sum",
            chart_type="line",
            series_field="drone_type_id",
            override_period="last_month",
        )

        # 10 — Weekly flight dynamics (1 year)
        b.add_chart(
            name="Динаміка вильотів щотижнево",
            model_name="fa.drone.flight.report.view.weekly",
            domain_extra=None,
            x_field="week_start",
            y_field="total_flights",
            y_agg="sum",
            chart_type="line",
            series_field="drone_type_id",
            date_field="week_start",
            override_period="this_year",
        )

        b.add_page_break()

        # =================================================================
        # SECTION: SUPPORT TASKS
        # =================================================================
        b.add_text(
            "Додаткові відомості по використанню БпЛА",
            style="heading_3",
        )

        # 11 — Support tasks pivot
        b.add_pivot(
            name="Спецзавдання",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_SUPPORT_MISSIONS,
            row_field="unit_id",
            measure_field="id",
            measure_agg="count",
            col_field="mission_type_id",
        )

        # 12 — Heavy bomber daily line (30 days)
        b.add_chart(
            name="Вильоти важких бомбардувальників щоденно",
            model_name="fa.drone.flight.report.view.daily",
            domain_extra=DOMAIN_HEAVY_BOMBER,
            x_field="date",
            y_field="total_flights",
            y_agg="sum",
            chart_type="line",
            series_field="mission_type_id",
            override_period="last_month",
        )

        # 13 — Mining by unit weekly stacked (1 year)
        b.add_chart(
            name="Мінування за підрозділами щотижнево",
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
        )

        # 14 — Delivery by unit weekly stacked (1 year)
        b.add_chart(
            name="Доставки за підрозділами щотижнево",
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
        )

        b.add_page_break()

        # =================================================================
        # SECTION: LOSSES
        # =================================================================
        b.add_text(
            "Втрати БпЛА",
            style="heading_3",
        )

        # 15 — Heavy bomber losses by model
        b.add_pivot(
            name="Втрати важких бомбардувальників",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_LOST_HEAVY,
            row_field="drone_model_id",
            measure_field="id",
            measure_agg="count",
            col_field="unit_id",
        )

        # 16 — Copter losses
        b.add_pivot(
            name="Втрати розвідувальних коптерів",
            model_name="bbps.drone.flight",
            domain_extra=DOMAIN_LOST_COPTER,
            row_field="unit_id",
            measure_field="id",
            measure_agg="count",
        )

        # =================================================================
        # SECTION: E-SCORES (conditional)
        # =================================================================
        if self._is_module_installed("tau_e_score"):
            b.add_text("E-бали за період", style="heading_3")

            # 17 — E-scores by unit pivot
            b.add_pivot(
                name="E-бали за підрозділами",
                model_name="tau.e.score",
                domain_extra=None,
                row_field="unit_id",
                measure_field="score",
                measure_agg="sum",
                date_field="score_accrual_time",
            )

            # 18 — E-score distribution pie
            b.add_chart(
                name="Розподіл E-балів",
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
