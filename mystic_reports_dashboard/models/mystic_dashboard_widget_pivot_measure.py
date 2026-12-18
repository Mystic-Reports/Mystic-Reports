from odoo import api, exceptions, fields, models
from odoo.tools.safe_eval import safe_eval

from odoo.addons.mystic_reports_utils.models.domain_mixin import domain_eval_context


class MysticDashboardWidgetPivotMeasure(models.Model):
    """A measure of a pivot table: what is aggregated, of which records (its
    condition), and how its figures are shown."""

    _name = "mystic.dashboard.widget.pivot.measure"
    _description = "Dashboard Widget Pivot Measure"
    _order = "sequence, id"

    widget_id = fields.Many2one(
        "mystic.dashboard.widget",
        required=True,
        ondelete="cascade",
        index=True,
    )
    # The model the condition's domain editor offers fields of
    model_name = fields.Char(related="widget_id.model_name")

    sequence = fields.Integer(
        default=10,
        help="Display order (lower numbers appear first)",
    )

    title = fields.Char(
        string="Column Title",
        help="Header for this measure's column. Leave empty to build one from "
        "the aggregation and the field.",
    )

    field_id = fields.Many2one(
        "ir.model.fields",
        help="Numeric field to aggregate; for a distinct count, the many2one "
        "whose different values are counted (leave empty for record count)",
        ondelete="cascade",
    )

    aggregation = fields.Selection(
        [
            ("count", "Count"),
            ("share", "% Matching"),
            ("sum", "Sum"),
            ("avg", "Average"),
            ("min", "Minimum"),
            ("max", "Maximum"),
            ("count_distinct", "Distinct Count"),
        ],
        default="sum",
        required=True,
        help="How to aggregate values",
    )

    condition = fields.Char(
        help="Only the records this domain matches are aggregated; for % "
        "Matching, the records counted as matching. The current user is "
        "uid.",
    )

    field_type = fields.Selection(
        related="field_id.ttype",
        string="Field Type",
        readonly=True,
    )

    format_as_time = fields.Boolean(
        string="Format as Time (HH:mm)",
        default=False,
        help="Display decimal hours as HH:mm format (e.g., 1.5 → 01:30)",
    )

    decimals = fields.Selection(
        [
            ("0", "0"),
            ("1", "1"),
            ("2", "2"),
            ("3", "3"),
        ],
        help="Digits after the decimal point. Leave empty to print whole "
        "numbers as such and anything else with two.",
    )

    blank_zero = fields.Boolean(
        string="Blank When Zero",
        help="Print nothing instead of 0: a listed group the data has nothing "
        "for and a real zero look the same. Totals are never blanked.",
    )

    show_values_as = fields.Selection(
        [
            ("absolute", "Absolute Value"),
            ("pct_col", "% of Column"),
            ("pct_row", "% of Row"),
            ("pct_total", "% of Total"),
            ("pct_parent", "% of Parent Group"),
        ],
        default="absolute",
        required=True,
        help="Display each value as a share of its column, of its row, of the "
        "whole table, or of the row group above it (within the same column) "
        "instead of the absolute aggregate",
    )

    comparison = fields.Selection(
        [
            ("none", "None"),
            ("previous", "The other period's figure"),
            ("difference", "Difference"),
            ("change", "% change"),
        ],
        default="none",
        required=True,
        help="Show the figure of another period instead of the period shown, "
        "or how the period shown differs from it: by how much, or by what "
        "percentage. The other period comes before the one the widget shows "
        "(its own or the dashboard's), on the widget's date field.",
    )

    comparison_period_id = fields.Many2one(
        "mystic.period",
        string="Compared with",
        ondelete="restrict",
        domain="[('kind', 'in', ('previous', 'shifted'))]",
        help="The period compared with, counted from the period the widget "
        "shows. Leave empty for the period just before it: as many whole "
        "months before a period of whole months (November before December, "
        "the quarter before a quarter), otherwise as long.",
    )

    color_scale = fields.Selection(
        [
            ("none", "None"),
            ("row", "Relative to the row"),
            ("column", "Relative to the column"),
            ("table", "Relative to the dataset"),
        ],
        default="none",
        required=True,
        help="Shade each figure of this measure from the first colour of its "
        "palette to the last, by where its value sits between the smallest "
        "and the largest of this measure's figures: in its row, in its "
        "column, or in the whole dataset. Totals, subtotals and blank cells "
        "stay plain.",
    )

    palette_id = fields.Many2one(
        "mystic.dashboard.palette",
        ondelete="set null",
        help="The colours of the scale, the first for the smallest figure. "
        "Leave empty for Red-Yellow-Green.",
    )

    @api.constrains("aggregation", "show_values_as", "comparison")
    def _check_show_values_as(self):
        """Only additive aggregates can be expressed as a share of a total,
        and no difference or change is a share of anything."""
        for record in self:
            if record.show_values_as == "absolute":
                continue
            if record.comparison in ("difference", "change"):
                raise exceptions.ValidationError(
                    self.env._(
                        "A difference or a change from another period is "
                        "shown as it is, not as a percentage of a total."
                    )
                )
            if record.aggregation not in ("count", "sum"):
                raise exceptions.ValidationError(
                    self.env._(
                        "Percentages are only available for Count and Sum "
                        "measures; %(agg)s cannot be expressed as a share of "
                        "a total.",
                        agg=record.aggregation,
                    )
                )

    @api.constrains("aggregation", "field_id", "condition")
    def _check_measure_config(self):
        """Validate measure configuration"""
        for record in self:
            try:
                condition = record._condition_domain()
            except Exception:
                condition = None
            if not isinstance(condition, list):
                raise exceptions.ValidationError(
                    self.env._(
                        "%(condition)s is not a domain.", condition=record.condition
                    )
                )
            if record.aggregation == "share" and not condition:
                raise exceptions.ValidationError(
                    self.env._(
                        "% Matching needs a condition: the records it counts as "
                        "matching."
                    )
                )
            if record.aggregation not in ("count", "share") and not record.field_id:
                raise exceptions.ValidationError(
                    self.env._(
                        "%(agg)s aggregation requires a field", agg=record.aggregation
                    )
                )
            if record.aggregation == "count" and record.field_id:
                raise exceptions.ValidationError(
                    self.env._(
                        "Count aggregation should not have a field selected. "
                        "Use the field's aggregation (sum, avg, etc.) instead."
                    )
                )

    def _condition_domain(self):
        """The condition as a domain, evaluated like a widget's own."""
        self.ensure_one()
        if not self.condition:
            return []
        return safe_eval(self.condition, domain_eval_context(self.env))

    @api.onchange("aggregation")
    def _onchange_aggregation(self):
        """Clear what the new aggregation does not use"""
        if self.aggregation in ("count", "share"):
            self.field_id = False
        elif (self.aggregation == "count_distinct") != (
            self.field_id.ttype == "many2one"
        ):
            # A distinct count takes a many2one, the other aggregates a number
            self.field_id = False
        if self.aggregation not in ("count", "sum"):
            self.show_values_as = "absolute"

    @api.onchange("comparison")
    def _onchange_comparison(self):
        """A difference or a change is shown as it is"""
        if self.comparison in ("difference", "change"):
            self.show_values_as = "absolute"
