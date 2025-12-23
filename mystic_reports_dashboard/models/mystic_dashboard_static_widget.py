"""Dashboard static widget model for non-data elements (text/page breaks)."""

import logging

from odoo import _, api, fields, models

from .mystic_dashboard import FEATURE_FLAGS

_logger = logging.getLogger(__name__)


class MysticDashboardStaticWidget(models.Model):
    """Dashboard static widget model for non-data dashboard elements.

    Unified model supporting multiple static widget types:
    - Text/HTML: Headings, paragraphs with customizable styling
    - Page Break: Pagination markers for print/PDF output

    This follows the same pattern as mystic.dashboard.widget which uses
    widget_type to distinguish between charts, tables, and pivots.

    Supports cloning widgets with:
    - Smart naming with (copy) suffix
    - Archive/restore functionality with frontend placeholder
    """

    _name = "mystic.dashboard.static.widget"
    _inherit = ["mystic.dashboard.widget.mixin"]
    _description = "Dashboard Static Widget (Text/Page Break)"
    _order = "name,id"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    name = fields.Char(
        required=True,
        index=True,
        help="Internal name for this widget",
    )

    sequence = fields.Integer(
        default=10,
        index=True,
        help="Order in which the widget appears on the dashboard",
    )

    static_type = fields.Selection(
        [
            ("text", _("Text/HTML")),
            ("page_break", _("Page Break")),
        ],
        string=_("Static Widget Type"),
        default="text",
        required=True,
        help=_("Type of static widget determines which fields are relevant"),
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
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to auto-create dashboard items.

        TRANSITION: direct_widget_configuration
        When widget is created directly (legacy flow), auto-creates the
        dashboard item wrapper for proper dashboard integration.

        :param list vals_list: List of value dictionaries for creating widgets
        :return: Created widget records
        :rtype: mystic.dashboard.static.widget
        """
        # Extract dashboard_id from context for legacy flow
        ctx_dashboard_id = self.env.context.get("default_dashboard_id")
        ctx_sequence = self.env.context.get("default_sequence", 10)

        records = super().create(vals_list)

        # TRANSITION: direct_widget_configuration
        # Auto-create dashboard items when widget is created directly
        if FEATURE_FLAGS.get("direct_widget_configuration") and ctx_dashboard_id:
            for record in records:
                # Check if item already exists (to avoid duplicates)
                existing_item = self.env["mystic.dashboard.item"].search(
                    [
                        ("item_model", "=", self._name),
                        ("item_id", "=", record.id),
                    ],
                    limit=1,
                )
                if not existing_item:
                    self.env["mystic.dashboard.item"].create(
                        {
                            "dashboard_id": ctx_dashboard_id,
                            "item_model": self._name,
                            "item_id": record.id,
                            "sequence": ctx_sequence,
                            "size": "4",  # Static widgets default to full width
                        }
                    )

        return records

    def copy(self, default=None):
        """Override copy to handle widget cloning with smart naming.

        Implements smart cloning:
        - Generates unique name with (copy) or (copy N) suffix
          (skipped when copied as part of dashboard copy)

        :param dict default: Optional default values for copied record
        :return: Newly created widget copy
        :rtype: mystic.dashboard.static.widget
        """
        self.ensure_one()
        if default is None:
            default = {}

        # Generate smart copy name if not provided
        # Skip copy suffix when copying as part of dashboard copy
        if "name" not in default:
            if self.env.context.get("from_dashboard_copy"):
                default["name"] = self.name
            else:
                default["name"] = self._generate_copy_name(self.name)

        return super().copy(default)

    # -------------------------------------------------------------------------
    # HELPER METHODS
    # -------------------------------------------------------------------------

    def get_widget_data(self):
        """Return widget data for frontend rendering.

        Overrides parent to return placeholder data for archived widgets.
        Returns different structure based on static_type field.

        :return: Widget configuration and data
        :rtype: dict
        """
        self.ensure_one()

        # Return placeholder for archived widgets
        if not self.active:
            return {
                "id": self.id,
                "is_deleted": True,
                "widget_type": "deleted",
                "name": self.name,
            }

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
