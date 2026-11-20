"""Dashboard static widget model for non-data elements (text/page breaks)."""

import logging

from odoo import api, fields, models

from .mystic_dashboard_layout import LAYOUT_COLUMNS

_logger = logging.getLogger(__name__)

TEXT_STYLE_DISPLAY = {
    "heading_1": "Heading 1",
    "heading_2": "Heading 2",
    "heading_3": "Heading 3",
    "paragraph": "Paragraph",
    "small": "Small Text",
}


class MysticDashboardStaticWidget(models.Model):
    """Dashboard static widget model for non-data dashboard elements.

    Unified model supporting multiple static widget types:
    - Text/HTML: Headings, paragraphs with customizable styling
    - Page Break: Pagination markers for print/PDF output

    This follows the same pattern as mystic.dashboard.widget which uses
    widget_type to distinguish between charts, tables, and pivots.

    Archived, a widget shows as a placeholder on its dashboard.
    """

    _name = "mystic.dashboard.static.widget"
    _inherit = ["mystic.dashboard.widget.mixin"]
    _description = "Dashboard Static Widget (Text/Page Break)"
    _order = "name,id"
    _dashboard_kind = "static"
    _dashboard_has_data = False
    # Its content is all there is to draw; archived, it is drawn as gone
    _dashboard_view_fields = [
        "name",
        "active",
        "static_type",
        "text_content",
        "text_style",
        "text_align",
        "show_background",
    ]
    _dashboard_text_fields = ["text_content"]

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    name = fields.Char(help="Internal name for this widget")

    sequence = fields.Integer(
        default=10,
        index=True,
        help="Order in which the widget appears on the dashboard",
    )

    static_type = fields.Selection(
        [
            ("text", "Text/HTML"),
            ("page_break", "Page Break"),
        ],
        string="Static Widget Type",
        default="text",
        required=True,
        help="Type of static widget determines which fields are relevant",
    )

    # Text widget fields (only relevant when static_type='text')
    text_content = fields.Html(
        sanitize=True,
        help="The text/heading to display (supports HTML formatting)",
    )

    text_style = fields.Selection(
        [
            ("heading_1", "Heading 1 (Largest)"),
            ("heading_2", "Heading 2"),
            ("heading_3", "Heading 3"),
            ("paragraph", "Paragraph"),
            ("small", "Small Text"),
        ],
        default="heading_2",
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
        help="Horizontal alignment of the text",
    )

    show_background = fields.Boolean(
        default=False,
        help="Display text with a padded background card style",
    )

    # -------------------------------------------------------------------------
    # CONSTRAINT METHODS
    # -------------------------------------------------------------------------

    @api.constrains("static_type", "text_content", "text_style")
    def _check_text_widget_requirements(self):
        """Validate that text widgets have required fields filled.

        :raises ValidationError: If text widget is missing content or style
        """
        for record in self:
            if record.static_type == "text":
                if not record.text_content:
                    raise models.ValidationError(
                        self.env._("Text content is required for text widgets")
                    )
                if not record.text_style:
                    raise models.ValidationError(
                        self.env._("Text style is required for text widgets")
                    )

    # -------------------------------------------------------------------------
    # ON A DASHBOARD
    # -------------------------------------------------------------------------

    @api.model
    def _dashboard_new_widget_action(self, dashboard):
        action = super()._dashboard_new_widget_action(dashboard)
        action["name"] = self.env._("Add Static Widget")
        action["context"].update(
            default_static_type="text", default_text_content="<p>Heading Text</p>"
        )
        return action

    def _dashboard_type_label(self):
        if self.static_type == "text":
            return TEXT_STYLE_DISPLAY.get(self.text_style, "Heading")
        if self.static_type == "page_break":
            return "Page Break"
        return super()._dashboard_type_label()

    def _dashboard_sketch_kind(self):
        return "text"

    def _dashboard_min_size(self):
        if self.static_type == "page_break":
            return (LAYOUT_COLUMNS, 1)
        return (2, 1)

    def _dashboard_default_height(self, size):
        return 1 if self.static_type == "page_break" else 2
