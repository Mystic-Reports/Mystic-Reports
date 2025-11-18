import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class MysticDashboardTextWidget(models.Model):
    """
    Lightweight text widget for dashboard headings and labels.

    This widget intentionally does NOT inherit from domain_builder_mixin
    as it doesn't need data filtering capabilities - it's purely presentational.
    """

    _name = "mystic.dashboard.text.widget"
    _description = "Dashboard Text Widget (Heading/Label)"
    _order = "dashboard_id,sequence,id"

    # Core fields
    name = fields.Char(
        required=True,
        index=True,
        help="Internal name for this text widget",
    )
    text_content = fields.Html(
        string="Text Content",
        required=True,
        sanitize=True,
        help="The text/heading to display (supports HTML formatting)",
    )

    # Dashboard relationship
    dashboard_id = fields.Many2one(
        "mystic.dashboard",
        string="Dashboard",
        required=True,
        ondelete="cascade",
        index=True,
    )

    sequence = fields.Integer(
        default=10,
        index=True,
        help="Order in which the widget appears on the dashboard",
    )
    active = fields.Boolean(
        default=True,
        index=True,
        help="Inactive widgets are hidden from the dashboard",
    )

    # Display configuration
    text_style = fields.Selection(
        [
            ("heading_1", "Heading 1 (Largest)"),
            ("heading_2", "Heading 2"),
            ("heading_3", "Heading 3"),
            ("paragraph", "Paragraph"),
            ("small", "Small Text"),
        ],
        string="Text Style",
        default="heading_2",
        required=True,
        help="Visual style for the text",
    )

    text_align = fields.Selection(
        [
            ("left", "Left"),
            ("center", "Center"),
            ("right", "Right"),
        ],
        string="Text Alignment",
        default="left",
        required=True,
        help="Horizontal alignment of the text",
    )

    show_background = fields.Boolean(
        string="Show Background",
        default=False,
        help="Display text with a padded background card style",
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to auto-create dashboard.item wrapper"""
        records = super().create(vals_list)

        for record in records:
            # Auto-create dashboard.item wrapper if widget has a dashboard
            if record.dashboard_id:
                self.env["mystic.dashboard.item"].create(
                    {
                        "dashboard_id": record.dashboard_id.id,
                        "sequence": record.sequence,
                        "item_model": "mystic.dashboard.text.widget",
                        "item_id": record.id,
                        "size": "4",  # Default 100% width for text widgets
                    }
                )
        return records

    def get_widget_data(self):
        """Return text widget data for frontend rendering"""
        self.ensure_one()
        return {
            "widget_type": "text_line",
            "name": self.name,
            "text_content": self.text_content,
            "text_style": self.text_style,
            "text_align": self.text_align,
        }
