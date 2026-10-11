"""Palettes: the colours dashboard charts are drawn with."""

import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError

# The ir.config_parameter naming the default palette
DEFAULT_PALETTE_PARAM = "mystic_reports_dashboard.default_palette_id"
# The charts compute hover and label colours from the channels of the code
COLOR_CODE = re.compile(r"#[0-9a-fA-F]{6}")


class MysticDashboardPalette(models.Model):
    """The colours a chart gives its categories and series."""

    _name = "mystic.dashboard.palette"
    _description = "Chart Palette"
    _order = "name, id"

    name = fields.Char(required=True, translate=True)
    kind = fields.Selection(
        [("categorical", "Categorical"), ("sequential", "Sequential")],
        string="Type",
        default="categorical",
        required=True,
        help="Categorical: each value keeps its own colour on every chart. "
        "Sequential: the values take colours along a gradient through the "
        "colours, in their order; for dates and other ordered values.",
    )
    color_ids = fields.One2many(
        "mystic.dashboard.palette.color",
        "palette_id",
        string="Colors",
        copy=True,
    )

    @api.constrains("kind", "color_ids")
    def _check_color_ids(self):
        for palette in self:
            if not palette.color_ids:
                raise ValidationError(
                    self.env._(
                        "The palette %s needs at least one colour.", palette.name
                    )
                )
            if palette.kind == "sequential" and len(palette.color_ids) < 2:
                raise ValidationError(
                    self.env._(
                        "The sequential palette %s needs at least two colours "
                        "to blend.",
                        palette.name,
                    )
                )

    @api.model
    def _get_default(self):
        """The palette set in the settings, if it still exists."""
        palette_id = (
            self.env["ir.config_parameter"].sudo().get_param(DEFAULT_PALETTE_PARAM)
        )
        return self.browse(int(palette_id)).exists() if palette_id else self.browse()

    def _chart_data(self):
        """The palette as a chart reads it; None for no palette. A colour is
        keyed by its line, so editing its code keeps its values."""
        if not self:
            return None
        self.ensure_one()
        colors = self.color_ids
        return {
            "sequential": self.kind == "sequential",
            "colors": colors.mapped("color"),
            "dark_colors": [color.dark_color or color.color for color in colors],
            "keys": colors.ids,
        }


class MysticDashboardPaletteColor(models.Model):
    _name = "mystic.dashboard.palette.color"
    _description = "Chart Palette Color"
    _order = "sequence, id"

    palette_id = fields.Many2one(
        "mystic.dashboard.palette",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sequence = fields.Integer(default=10)
    color = fields.Char(
        required=True,
        help="The colour on a light page and on paper.",
    )
    dark_color = fields.Char(
        string="Dark Mode Color",
        help="The colour in dark mode. Empty: the same colour.",
    )

    @api.constrains("color", "dark_color")
    def _check_color_codes(self):
        for line in self:
            for code in (line.color, line.dark_color):
                if code and not COLOR_CODE.fullmatch(code):
                    raise ValidationError(
                        self.env._("%s is not a colour code such as #c9daf8.", code)
                    )


class MysticDashboardPaletteMixin(models.AbstractModel):
    """A chart that can name a palette of its own."""

    _name = "mystic.dashboard.palette.mixin"
    _description = "Chart With a Palette"

    palette_id = fields.Many2one(
        "mystic.dashboard.palette",
        ondelete="set null",
        help="The colours of this chart. Empty: those of the dashboard it is on.",
    )

    def _chart_palette(self, dashboard_palette):
        """The palette this chart is drawn with, as the chart reads it, on a
        dashboard whose charts take ``dashboard_palette``."""
        self.ensure_one()
        return (self.palette_id or dashboard_palette)._chart_data()
