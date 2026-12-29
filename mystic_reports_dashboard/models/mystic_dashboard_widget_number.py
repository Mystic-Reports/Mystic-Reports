from datetime import time, timedelta

import babel.dates

from odoo import api, exceptions, fields, models
from odoo.osv import expression
from odoo.tools.misc import babel_locale_parse, get_lang, posix_to_ldml

from odoo.addons.mystic_reports_utils.models.domain_mixin import eval_domain
from odoo.addons.mystic_reports_utils.models.mystic_period import (
    TICK,
    same_point_bounds,
)

from ..tools.aggregates import DECIMALS, MEASURE_AGGREGATIONS, Change, Share, settle
from ..tools.settings import Measure


class MysticDashboardWidgetNumber(models.Model):
    """A big number: one figure of the records, how it differs from another
    period's, and whether it is good."""

    # A file per type of widget (`mystic.dashboard.widget`)
    # pylint: disable-next=consider-merging-classes-inherited
    _inherit = "mystic.dashboard.widget"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    number_aggregation = fields.Selection(
        MEASURE_AGGREGATIONS,
        string="Aggregation",
        default="count",
        required=True,
        help="How the figure is made of the records",
    )
    number_measure_id = fields.Many2one(
        "ir.model.fields",
        string="Measure",
        ondelete="cascade",
        help="Numeric field to aggregate; for a distinct count, the many2one "
        "whose different values are counted",
    )
    number_measure_type = fields.Selection(
        related="number_measure_id.ttype", string="Measure Type"
    )
    number_condition = fields.Char(
        string="Matching",
        help="The records counted as matching, out of all the widget's "
        "records. The current user is uid.",
    )
    number_decimals = fields.Selection(
        DECIMALS,
        string="Figure Decimals",
        help="Digits after the decimal point. Leave empty to print whole "
        "numbers as such and anything else with two.",
    )
    number_format_as_time = fields.Boolean(
        string="Format as Time (HH:mm)",
        help="Display decimal hours as HH:mm format (e.g., 1.5 → 01:30)",
    )
    number_unit = fields.Char(string="Unit", help="Printed after the figure")

    number_comparison = fields.Selection(
        [
            ("none", "None"),
            ("difference", "Difference"),
            ("change", "% change"),
        ],
        string="Comparison",
        default="none",
        required=True,
        help="Show how the figure differs from another period's, and that "
        "period's figure beside it. The periods are read on the widget's date "
        "field.",
    )
    number_comparison_period_id = fields.Many2one(
        "mystic.period",
        string="Compared with",
        ondelete="restrict",
        domain="[('kind', 'in', ('previous', 'shifted'))]",
        help="The period compared with, counted from the period the widget "
        "shows. Leave empty for the period just before it: as many whole "
        "months before a period of whole months (November before December, "
        "the quarter before a quarter), otherwise as long.",
    )
    number_same_point = fields.Boolean(
        string="Up to the same point",
        default=True,
        help="While the period shown is still running, compare it with as much "
        "of the other period: on the 10th, with the other month up to its "
        "10th. Turn it off for records dated ahead, such as plans: they are in "
        "the figure already, and would have nothing to compare with.",
    )
    number_better = fields.Selection(
        [
            ("neutral", "Neither"),
            ("higher", "Higher"),
            ("lower", "Lower"),
        ],
        string="Which way is better",
        default="neutral",
        required=True,
        help="Colours a rise and a fall as good or bad, and says which side "
        "of the thresholds is",
    )

    # Another way to judge the figure is one more value here, with its fields
    # and its answer in `_number_status`: what draws the status knows no rule
    number_highlight = fields.Selection(
        [
            ("none", "None"),
            ("thresholds", "By thresholds"),
        ],
        string="Highlighting",
        default="none",
        required=True,
    )
    number_highlight_on = fields.Selection(
        [
            ("figure", "The figure"),
            ("change", "Its % change"),
        ],
        string="Thresholds on",
        default="figure",
        required=True,
        help="A count or a sum grows with the period shown, so a fixed "
        "threshold fits one length of period only; its % change fits any.",
    )
    number_warning = fields.Float(
        string="Warning",
        digits=(16, 3),
        help="A figure worse than this one is a warning",
    )
    number_critical = fields.Float(
        string="Critical",
        digits=(16, 3),
        help="A figure worse than this one is critical. The same as the "
        "warning, there is no warning.",
    )
    number_highlight_style = fields.Selection(
        [
            ("figure", "The figure"),
            ("background", "The background"),
        ],
        string="Colour",
        default="figure",
        required=True,
    )

    # -------------------------------------------------------------------------
    # ONCHANGES AND CHECKS
    # -------------------------------------------------------------------------

    @api.onchange("model_id")
    def _number_reset_model_fields(self):
        """A new model: the measure and the condition name the old one's
        fields."""
        self.number_measure_id = False
        self.number_condition = False

    @api.onchange("number_aggregation")
    def _onchange_number_aggregation(self):
        """Clear a field the new aggregation does not take."""
        distinct = self.number_aggregation == "count_distinct"
        if (
            self.number_aggregation in ("count", "share")
            or (self.number_measure_id.ttype == "many2one") != distinct
        ):
            self.number_measure_id = False

    @api.constrains("model_id", "number_aggregation", "number_measure_id")
    def _check_number_selectable_fields(self):
        """Refuse a field the aggregation cannot read."""
        for record in self:
            field = record.sudo().number_measure_id
            if record.number_aggregation == "count_distinct":
                record._validate_distinct_countable(field)
            else:
                record._validate_aggregatable(field)

    @api.constrains(
        "widget_type",
        "date_field_id",
        "number_aggregation",
        "number_measure_id",
        "number_condition",
        "number_comparison",
        "number_better",
        "number_highlight",
        "number_highlight_on",
        "number_warning",
        "number_critical",
    )
    def _check_number_config(self):
        """Refuse a figure that cannot be read, compared or judged."""
        for record in self.filtered(lambda widget: widget.widget_type == "number"):
            record._number_check()

    def _number_check(self):
        self._number_check_figure()
        self._number_check_comparison()
        self._number_check_thresholds()

    def _number_check_figure(self):
        if self.number_aggregation == "share":
            if not self._number_condition_domain():
                raise exceptions.ValidationError(
                    self.env._(
                        "% Matching needs a condition: the records it counts as "
                        "matching."
                    )
                )
        elif self.number_aggregation != "count" and not self.sudo().number_measure_id:
            raise exceptions.ValidationError(
                self.env._("The figure's aggregation needs a field to aggregate.")
            )

    def _number_check_comparison(self):
        if self.number_comparison != "none" and not self.sudo().date_field_id:
            raise exceptions.ValidationError(
                self.env._(
                    "A figure compared with another period needs the widget's "
                    "date field: the periods are read on it."
                )
            )

    def _number_check_thresholds(self):
        if self.number_highlight != "thresholds":
            return
        if self.number_better == "neutral":
            raise exceptions.ValidationError(
                self.env._(
                    "Thresholds need a side: choose Higher or Lower in "
                    "“Which way is better”."
                )
            )
        if self.number_highlight_on == "change" and self.number_comparison == "none":
            raise exceptions.ValidationError(
                self.env._(
                    "Thresholds on the figure's % change: compare it with "
                    "another period first."
                )
            )
        if self._number_is_worse(self.number_warning, self.number_critical):
            raise exceptions.ValidationError(
                self.env._(
                    "The figure must reach the warning before the critical "
                    "threshold: when higher is better the warning is the higher "
                    "of the two, when lower is better the lower."
                )
            )

    def _number_is_worse(self, value, than):
        return value < than if self.number_better == "higher" else value > than

    def _number_condition_domain(self):
        """The condition of a share, as a domain."""
        try:
            return eval_domain(self.env, self.number_condition)
        except Exception as error:
            raise exceptions.ValidationError(
                self.env._(
                    "%(condition)s is not a domain.", condition=self.number_condition
                )
            ) from error

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

    def _number_measure(self):
        """What the figure is read as, from the widget's fields."""
        self.ensure_one()
        self_sudo = self.sudo()
        aggregation = self.number_aggregation
        # The records are counted, whatever the field was before
        counted = aggregation in ("count", "share")
        comparison_period = self_sudo.number_comparison_period_id
        return Measure(
            aggregation=aggregation,
            field_name="__count" if counted else self_sudo.number_measure_id.name,
            condition=self._number_condition_domain() if aggregation == "share" else [],
            decimals=self.number_decimals or None,
            format_as_time=self.number_format_as_time
            and self_sudo.number_measure_id.ttype == "float",
            comparison=self.number_comparison,
            compared_with=(
                self._number_compared_bounds(comparison_period)
                if self.number_comparison != "none"
                else None
            ),
            compared_name=comparison_period.name or "",
        )

    def _number_compared_bounds(self, period):
        """The period compared with (`_compared_bounds`), up to the same
        point when asked to."""
        compared = self._compared_bounds(period)
        if not compared or not self.number_same_point:
            return compared
        now = self._utc_to_user_datetime(fields.Datetime.now())
        return same_point_bounds(self._period_bounds(), compared, now)

    @api.private
    def get_widget_data(self):
        if self.widget_type == "number":
            return self._number_data()
        return super().get_widget_data()

    def _number_data(self):
        """The figure with its comparison and its status."""
        # An unsaved widget's preview has not been through the checks
        self._number_check()
        measure = self._number_measure()
        value = self._number_read(self._build_domain(), measure)

        compared = change = percent = None
        if measure.compared_with:
            other = self._number_read(
                expression.AND(
                    [
                        self._period_domain(measure.compared_with),
                        self._build_custom_domain(),
                    ]
                ),
                measure,
            )
            compared = {
                "value": other,
                "name": measure.compared_name,
                "dates": self.env["mystic.dashboard"]._placeholder_values(
                    measure.compared_with, ""
                )["period"],
                "days": self._number_compared_days(measure.compared_with),
            }
            if value is not None and other is not None:
                percent = Change(True, value, other).settle()
                change = percent if measure.comparison == "change" else value - other
        return {
            "value": value,
            "unit": self.number_unit or "",
            "format": {
                "aggregation": measure.aggregation,
                "decimals": measure.decimals,
                "format_as_time": measure.format_as_time,
            },
            "comparison": measure.comparison,
            "compared": compared,
            "change": (
                {"value": change, "trend": self._number_trend(change)}
                if change is not None
                else None
            ),
            "status": self._number_status(value, percent),
            "highlight_style": self.number_highlight_style,
        }

    def _number_compared_days(self, bounds):
        """The days compared with, as short as they are clear: "Nov 1 – 29",
        with the year when it is not that of the period shown. Beside a figure
        they say more than the period's name, which would promise all of a
        period compared in part.

        A range of two days at most says its hours too, unless its days are
        whole: "Dec 28" would promise all of the day."""
        first, end = bounds
        last = end - TICK
        shown_last = self._period_bounds()[1] - TICK
        same_year = first.year == last.year == shown_last.year
        skeleton = "MMMd" if same_year else "yMMMd"
        lang = get_lang(self.env)
        locale = babel_locale_parse(lang.code)

        whole_days = first.time() == end.time() == time.min
        # Records with a date are compared by whole days, whatever the hours
        dated = self.sudo().date_field_id.ttype == "date"
        if whole_days or dated or end - first > timedelta(days=2):
            return babel.dates.format_interval(
                first.date(), last.date(), skeleton, locale=locale
            )

        time_format = posix_to_ldml(lang.short_time_format, locale=locale)

        def as_day(value):
            return babel.dates.format_skeleton(skeleton, value, locale=locale)

        def as_time(value):
            return babel.dates.format_time(value.time(), time_format, locale=locale)

        if first.date() == last.date():
            return f"{as_day(first)}, {as_time(first)}–{as_time(end)}"
        return f"{as_day(first)} {as_time(first)} – {as_day(end)} {as_time(end)}"

    def _number_read(self, domain, measure):
        """One period's figure; ``None`` when no record has a value to take
        an average, an extreme or a share of."""
        model = self.env[self.model_name]
        if measure.aggregation == "share":
            total = model.search_count(domain)
            if not total:
                return None
            matching = expression.AND([domain, measure.condition])
            return settle(Share(model.search_count(matching), total))
        if measure.distinct:
            specs = [f"__m0:count_distinct({measure.field_name})"]
        else:
            specs = measure.specs(0) or ["__count"]
        [group] = model.read_group(domain, specs, [], lazy=False)
        if measure.distinct:
            return group["__m0"]
        value = measure.value(0, group)
        if (measure.aggregation == "avg" and not value.count) or (
            measure.aggregation in ("min", "max") and value.value is None
        ):
            return None
        return settle(value)

    def _number_trend(self, change):
        """Whether the figure went the better way: good, bad, or ``None``
        when it did not move or neither way is better."""
        if not change or self.number_better == "neutral":
            return None
        return "good" if (change > 0) == (self.number_better == "higher") else "bad"

    def _number_status(self, value, percent):
        """What the figure is judged to be: good, warning, critical, or
        ``None`` when nothing judges it.

        :param value: the figure, ``None`` without one
        :param percent: its % change, ``None`` without one
        """
        if self.number_highlight != "thresholds":
            return None
        judged = value if self.number_highlight_on == "figure" else percent
        if judged is None:
            return None
        if self._number_is_worse(judged, self.number_critical):
            return "critical"
        if self._number_is_worse(judged, self.number_warning):
            return "warning"
        return "good"

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    def _dashboard_sketch_kind(self):
        if self.widget_type == "number":
            return "number"
        return super()._dashboard_sketch_kind()

    def _dashboard_min_size(self):
        if self.widget_type == "number":
            # One row high, the title and the figure share a line
            return (2, 1)
        return super()._dashboard_min_size()

    def _dashboard_default_width(self, size):
        if self.widget_type == "number":
            return 3
        return super()._dashboard_default_width(size)

    def _dashboard_default_height(self, size):
        if self.widget_type == "number":
            return 3
        return super()._dashboard_default_height(size)

    def _dashboard_drilldown_action(self, target):
        """The records of the figure clicked: ``shown``, or ``compared``."""
        if self.widget_type != "number":
            return super()._dashboard_drilldown_action(target)
        measure = self._number_measure()
        period_domain = None
        if target.get("figure") == "compared" and measure.compared_with:
            period_domain = self._period_domain(measure.compared_with)
        return self._records_action(measure.condition, period_domain=period_domain)

    def _dataset_view(self):
        """The records of one figure open as a list."""
        if self.widget_type == "number":
            return "list", {}, ()
        return super()._dataset_view()
