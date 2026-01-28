"""Dashboard Map Widget for geospatial visualization."""

import logging

from odoo import api, fields, models
from odoo.osv import expression
from odoo.tools.safe_eval import safe_eval

from .mystic_dashboard import FEATURE_FLAGS

_logger = logging.getLogger(__name__)

# Default SIDC for unknown target types (Unknown affiliation)
DEFAULT_UNKNOWN_SIDC = "10010000000000000000"


class MysticDashboardWidgetMap(models.Model):
    """Dashboard widget for displaying markers on an interactive map.

    Uses mystic.map.config for layer and icon configuration.
    Supports MGRS and lat/lon coordinate formats with server-side conversion.
    """

    _name = "mystic.dashboard.widget.map"
    _inherit = ["mystic.dashboard.widget.mixin", "mystic.domain.builder.mixin"]
    _description = "Dashboard Map Widget"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    name = fields.Char(required=True, default="New Map Widget")

    # Map configuration (layers, icons, center, zoom)
    map_config_id = fields.Many2one(
        "mystic.map.config",
        string="Map Configuration",
        required=True,
        ondelete="restrict",
        help="Map configuration with layers and icon mappings",
    )

    # Coordinate field configuration
    coordinate_field_id = fields.Many2one(
        "ir.model.fields",
        string="Coordinate Field",
        domain="[('model_id', '=', model_id), ('ttype', '=', 'char'), ('store', '=', True)]",
        ondelete="cascade",
        help="Field containing coordinates (MGRS or lat/lon string)",
    )
    coordinate_field_name = fields.Char(
        related="coordinate_field_id.name",
        string="Coordinate Field Name",
        readonly=True,
        store=True,
    )
    coordinate_format = fields.Selection(
        [
            ("mgrs", "MGRS"),
            ("latlon", "Lat/Lon"),
        ],
        string="Coordinate Format",
        default="mgrs",
        required=True,
        help="Format of coordinate data in the source field",
    )

    # Target type field for icon mapping
    target_type_field_id = fields.Many2one(
        "ir.model.fields",
        string="Target Type Field",
        domain="[('model_id', '=', model_id), ('ttype', '=', 'many2one'), "
        "('store', '=', True)]",
        ondelete="cascade",
        help="Many2one field linking to bbps.target.type for icon mapping. "
        "Leave empty to use 'target_type_id' by default.",
    )
    target_type_field_name = fields.Char(
        related="target_type_field_id.name",
        string="Target Type Field Name",
        readonly=True,
        store=True,
    )

    # -------------------------------------------------------------------------
    # ONCHANGE METHODS
    # -------------------------------------------------------------------------

    @api.onchange("model_id")
    def _onchange_model_id_reset_fields(self):
        """Reset field selections when model changes."""
        self.coordinate_field_id = False
        self.target_type_field_id = False
        # Domain reset is handled by domain builder mixin

    # -------------------------------------------------------------------------
    # DATA RETRIEVAL METHODS
    # -------------------------------------------------------------------------

    def get_widget_data(self):
        """Return map configuration and markers for frontend rendering.

        Returns:
            dict: {
                'mapConfig': serialized map configuration,
                'markers': list of marker data with coordinates and SIDC,
                'totalCount': total number of markers,
            }
        """
        self.ensure_one()

        # Build map configuration
        map_config = (
            self.map_config_id._serialize_config() if self.map_config_id else {}
        )

        # Build SIDC lookup from map config icon mappings
        sidc_lookup = self._build_sidc_lookup()

        # Fetch and process markers
        markers = []
        if self.model_id and self.coordinate_field_name:
            markers = self._fetch_markers(sidc_lookup)

        return {
            "mapConfig": map_config,
            "markers": markers,
            "totalCount": len(markers),
        }

    def _build_sidc_lookup(self):
        """Build target_type_id -> SIDC code lookup dict.

        Returns:
            dict: {target_type_id: sidc_code}
        """
        lookup = {}

        # From map config icon mappings
        if self.map_config_id:
            for mapping in self.map_config_id.icon_mapping_ids:
                if mapping.target_type_id:
                    lookup[mapping.target_type_id.id] = mapping.sidc

        return lookup

    def _fetch_markers(self, sidc_lookup):
        """Fetch records and convert to marker data.

        Args:
            sidc_lookup: dict mapping target_type_id to SIDC code

        Returns:
            list: Marker dictionaries with coordinates and SIDC
        """
        Model = self.env[self.model_name]

        # Build domain
        domain = self._build_marker_domain()

        # Determine fields to read
        fields_to_read = [self.coordinate_field_name, "display_name"]
        target_field = self.target_type_field_name or "target_type_id"

        # Check if target type field exists on model
        has_target_type = target_field in Model._fields

        if has_target_type:
            fields_to_read.append(target_field)

        # Fetch records (limit to prevent performance issues)
        records = Model.search_read(domain, fields_to_read, limit=1000)

        markers = []
        for rec in records:
            coord_value = rec.get(self.coordinate_field_name)
            if not coord_value:
                continue

            # Convert coordinates
            lonlat = self._convert_to_lonlat(coord_value)
            if not lonlat:
                continue

            # Get SIDC from target type
            sidc = DEFAULT_UNKNOWN_SIDC
            target_type_id = None
            target_type_name = None

            if has_target_type:
                target_type_data = rec.get(target_field)
                if target_type_data:
                    # Many2one returns (id, name) tuple in search_read
                    target_type_id = (
                        target_type_data[0]
                        if isinstance(target_type_data, (list, tuple))
                        else target_type_data
                    )
                    target_type_name = (
                        target_type_data[1]
                        if isinstance(target_type_data, (list, tuple))
                        else None
                    )
                    sidc = sidc_lookup.get(target_type_id, DEFAULT_UNKNOWN_SIDC)

            markers.append(
                {
                    "id": rec["id"],
                    "coordinates": lonlat,
                    "sidc": sidc,
                    "label": rec.get("display_name", ""),
                    "targetTypeId": target_type_id,
                    "targetTypeName": target_type_name,
                }
            )

        return markers

    def _build_marker_domain(self):
        """Build complete domain for marker query.

        Combines:
        - Custom domain filter
        - Period domain from dashboard context

        Returns:
            list: Combined domain
        """
        domain = []

        # Add custom domain
        if self.domain and self.domain != "[]":
            try:
                custom_domain = safe_eval(
                    self.domain,
                    {
                        "time": __import__("time"),
                        "datetime": __import__("datetime"),
                        "user": self.env.user,
                        "env": self.env,
                    },
                )
                if custom_domain:
                    domain = expression.AND([domain, custom_domain])
            except Exception as e:
                _logger.warning(
                    "Failed to evaluate domain for map widget %s: %s", self.id, e
                )

        # Add period domain from dashboard context
        dashboard_period_config = self._get_dashboard_period_config()
        if dashboard_period_config:
            period_domain = self._build_period_domain(dashboard_period_config)
            if period_domain:
                domain = expression.AND([domain, period_domain])

        # Filter out records without coordinates
        if self.coordinate_field_name:
            domain = expression.AND(
                [domain, [(self.coordinate_field_name, "!=", False)]]
            )

        return domain

    def _get_dashboard_period_config(self):
        """Extract dashboard period configuration from context.

        Returns:
            dict or None: Period config if available
        """
        ctx = self.env.context
        if not ctx.get("dashboard_period"):
            return None

        return {
            "period": ctx.get("dashboard_period"),
            "custom_start": ctx.get("dashboard_custom_start"),
            "custom_end": ctx.get("dashboard_custom_end"),
            "filter_type": ctx.get("dashboard_filter_type", "datetime"),
        }

    # -------------------------------------------------------------------------
    # COORDINATE CONVERSION
    # -------------------------------------------------------------------------

    def _convert_to_lonlat(self, value):
        """Convert coordinate value to [lon, lat] format for OpenLayers.

        Args:
            value: Coordinate string (MGRS or lat/lon)

        Returns:
            list: [longitude, latitude] or None if conversion fails
        """
        if not value:
            return None

        value = str(value).strip()
        if not value:
            return None

        try:
            if self.coordinate_format == "mgrs":
                return self._convert_mgrs_to_lonlat(value)
            elif self.coordinate_format == "latlon":
                return self._convert_latlon_string(value)
        except Exception as e:
            _logger.debug("Coordinate conversion failed for '%s': %s", value, e)
            return None

        return None

    def _convert_mgrs_to_lonlat(self, mgrs_string):
        """Convert MGRS string to [lon, lat].

        Args:
            mgrs_string: MGRS coordinate string (e.g., "37U DQ 12345 54321")

        Returns:
            list: [longitude, latitude]
        """
        import mgrs

        # Clean up MGRS string (remove spaces, uppercase)
        clean_mgrs = mgrs_string.replace(" ", "").upper()

        m = mgrs.MGRS()
        lat, lon = m.toLatLon(clean_mgrs)

        return [lon, lat]

    def _convert_latlon_string(self, latlon_string):
        """Convert lat/lon string to [lon, lat].

        Supports formats:
        - "lat,lon" (comma-separated)
        - "lat lon" (space-separated)

        Args:
            latlon_string: Coordinate string

        Returns:
            list: [longitude, latitude]
        """
        # Try comma separator first
        if "," in latlon_string:
            parts = latlon_string.split(",")
        else:
            parts = latlon_string.split()

        if len(parts) != 2:
            return None

        lat = float(parts[0].strip())
        lon = float(parts[1].strip())

        # Validate ranges
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            return None

        return [lon, lat]

    # -------------------------------------------------------------------------
    # CRUD OVERRIDES
    # -------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to auto-create dashboard item when using direct config flow.

        When created via the dashboard's "Add Map Widget" button (with default_dashboard_id
        in context), automatically creates a mystic.dashboard.item linking this widget
        to the dashboard.
        """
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
                            "size": "4",  # Default to full width for maps
                        }
                    )

        return records

    def copy(self, default=None):
        """Override copy to add '(copy)' suffix to name."""
        default = dict(default or {})
        if "name" not in default:
            default["name"] = self._generate_copy_name(self.name)
        return super().copy(default)
