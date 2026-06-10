from odoo import fields, models


class ReportTypeLine(models.Model):
    _name = "mystic.report.report"
    _order = "sequence"

    report_id = fields.Many2one("mystic.report.type")
    model_id = fields.Many2one(related="report_id.model_id")
    model = fields.Char(related="model_id.model")
    sequence = fields.Integer()
    type = fields.Selection(
        [
            ("header", "Header"),
            ("text", "Text"),
            ("table", "Table"),
            ("chart", "Chart"),
        ]
    )
    header_size = fields.Selection(
        [
            ("h1", "H1"),
            ("h2", "H2"),
            ("h3", "H3"),
            ("h4", "H4"),
            ("h5", "H5"),
            ("h6", "H6"),
        ]
    )
    text = fields.Html()
    period_type = fields.Selection(selection="_get_period_type")
    period_duration = fields.Float()
    layout = fields.Char()

    compare = fields.Boolean()
    date_field = fields.Many2one(
        "ir.model.fields", domain=[("ttype", "in", ["date", "datetime"])]
    )
    data_field = fields.Many2one(
        "ir.model.fields", domain=[("ttype", "not in", ["date", "datetime"])]
    )
    aggregate_func = fields.Selection(
        [
            ("count", "Count"),
            ("avg", "Average"),
            ("max", "Max"),
            ("min", "Min"),
        ]
    )

    def _get_period_type(self):
        return [
            ("hour", self.env._("Hour")),
            ("day", self.env._("Day")),
            ("month", self.env._("Month")),
            ("year", self.env._("Year")),
        ]
