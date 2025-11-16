import logging

from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)


class MysticDashboardStaticWidget(models.Model):
    """
    Unified static widget model for non-data dashboard elements.

    Supports multiple static widget types via static_type field:
    - 'text': HTML content with styling (headings, paragraphs, etc.)
    - 'page_break': Pagination marker for print/PDF output

    This follows the same pattern as mystic.dashboard.widget which uses
    widget_type to distinguish between charts, tables, and pivots.
    """

    _name = "mystic.dashboard.static.widget"
    _description = "Dashboard Static Widget (Text/Page Break)"
    _order = "dashboard_id,sequence,id"

    # Core fields (all types)
    name = fields.Char(
        required=True,
        index=True,
        help="Internal name for this widget",
    )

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

    # Type selector (determines which fields are relevant)
    static_type = fields.Selection(
        [
            ("text", _("Text/HTML")),
            ("page_break", _("Page Break")),
        ],
        string=_("Static Widget Type"),
        default="text",
        required=True,
        help=_("Type of static widget"),
    )

    # Text widget fields (only relevant when static_type='text')
    text_content = fields.Html(
        string=_("Text Content"),
        sanitize=True,
        help=_("The text/heading to display (supports HTML formatting)"),
    )

    text_style = fields.Selection(
        [
            ("heading_1", _("Heading 1 (Largest)")),
            ("heading_2", _("Heading 2")),
            ("heading_3", _("Heading 3")),
            ("paragraph", _("Paragraph")),
            ("small", _("Small Text")),
        ],
        string=_("Text Style"),
        default="heading_2",
        help=_("Visual style for the text"),
    )

    text_align = fields.Selection(
        [
            ("left", _("Left")),
            ("center", _("Center")),
            ("right", _("Right")),
        ],
        string=_("Text Alignment"),
        default="left",
        help=_("Horizontal alignment of the text"),
    )

    show_background = fields.Boolean(
        string=_("Show Background"),
        default=False,
        help=_("Display text with a padded background card style"),
    )

    @api.constrains("static_type", "text_content", "text_style")
    def _check_text_widget_requirements(self):
        """Ensure text widgets have required fields filled"""
        for record in self:
            if record.static_type == "text":
                if not record.text_content:
                    raise models.ValidationError(
                        _("Text content is required for text widgets")
                    )
                if not record.text_style:
                    raise models.ValidationError(
                        _("Text style is required for text widgets")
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
                        "item_model": "mystic.dashboard.static.widget",
                        "item_id": record.id,
                        "size": "4",  # Default 100% width for static widgets
                    }
                )
        return records

    def get_widget_data(self):
        """Return widget data for frontend rendering based on static_type"""
        self.ensure_one()

        if self.static_type == "text":
            return {
                "id": self.id,
                "widget_type": "text_line",
                "name": self.name,
                "text_content": self.text_content,
                "text_style": self.text_style,
                "text_align": self.text_align,
                "show_background": self.show_background,
            }
        elif self.static_type == "page_break":
            return {
                "id": self.id,
                "widget_type": "page_break",
                "name": self.name,
            }
        else:
            return {
                "id": self.id,
                "widget_type": "unknown",
                "name": self.name,
            }
