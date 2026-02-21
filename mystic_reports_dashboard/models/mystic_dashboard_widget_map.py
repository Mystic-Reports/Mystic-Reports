"""Dashboard Map Widget for geospatial visualization."""

import json
import logging

from shapely.geometry import box

from odoo import api, fields, models
from odoo.osv import expression
from odoo.tools.safe_eval import safe_eval

from .mystic_dashboard import FEATURE_FLAGS

_logger = logging.getLogger(__name__)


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

    # GeoPoint field (preferred — uses PostGIS spatial queries)
    geo_field_id = fields.Many2one(
        "ir.model.fields",
        string="GeoPoint Field",
        domain="[('model_id', '=', model_id), ('ttype', '=', 'geo_point'),"
        " ('store', '=', True)]",
        ondelete="cascade",
        help="GeoPoint field for spatial queries (preferred over text coordinates)",
    )
    geo_field_name = fields.Char(
        related="geo_field_id.name",
        string="GeoPoint Field Name",
        readonly=True,
        store=True,
    )

    # Text coordinate field (fallback when GeoPoint not available)
    coordinate_field_id = fields.Many2one(
        "ir.model.fields",
        string="Coordinate Field",
        domain="[('model_id', '=', model_id), ('ttype', '=', 'char'), ('store', '=', True)]",
        ondelete="cascade",
        help="Text field with coordinates (MGRS or lat/lon). "
        "Used only when GeoPoint Field is not set.",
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

    # Category field for icon mapping
    target_type_field_id = fields.Many2one(
        "ir.model.fields",
        string="Category Field",
        domain="[('model_id', '=', model_id), ('ttype', '=', 'many2one'), "
        "('store', '=', True)]",
        ondelete="cascade",
        help="Many2one field pointing to the map config's category model. "
        "Auto-detected if left empty.",
    )
    target_type_field_name = fields.Char(
        related="target_type_field_id.name",
        string="Category Field Name",
        readonly=True,
        store=True,
    )

    # Fields to display in click popup
    display_field_ids = fields.Many2many(
        "ir.model.fields",
        string="Popup Display Fields",
        domain="[('model_id', '=', model_id), ('store', '=', True),"
        " ('ttype', 'not in', ['one2many', 'many2many', 'binary', 'geo_point'])]",
    )

    # Base layer override (if unset, uses the config's default visible layer)
    base_layer_id = fields.Many2one(
        "mystic.map.config.layer",
        string="Base Map Layer",
        domain="[('config_id', '=', map_config_id), ('is_base_layer', '=', True)]",
        ondelete="set null",
        help="Which base map to display. Leave empty for the config default.",
    )

    # Labels overlay toggle
    show_labels_overlay = fields.Boolean(
        string="Show Labels Overlay",
        default=False,
        help="Add a transparent toponyms layer on top of the base map. "
        "Useful with satellite or dark base layers to keep place names visible.",
    )

    # -------------------------------------------------------------------------
    # ONCHANGE METHODS
    # -------------------------------------------------------------------------

    @api.onchange("model_id")
    def _onchange_model_id_reset_fields(self):
        """Reset field selections when model changes."""
        self.geo_field_id = False
        self.coordinate_field_id = False
        self.target_type_field_id = False
        self.display_field_ids = False
        # Domain reset is handled by domain builder mixin

    # -------------------------------------------------------------------------
    # DATA RETRIEVAL METHODS
    # -------------------------------------------------------------------------

    def _resolve_category_field(self):
        """Resolve which Many2one field links to the map config's category model.

        Uses explicit target_type_field_id if set. Otherwise auto-detects from
        the source model by finding a stored Many2one pointing to the
        config's category_model.

        Returns field name (str) or None.
        """
        if self.target_type_field_name:
            return self.target_type_field_name

        category_model = self.map_config_id.category_model
        if not category_model or not self.model_id:
            return None

        Model = self.env[self.model_name]
        for fname, field in Model._fields.items():
            if (
                field.type == "many2one"
                and field.comodel_name == category_model
                and field.store
            ):
                return fname
        return None

    def get_widget_data(self, viewport_bbox=None):
        """Return map configuration and markers for frontend rendering.

        Args:
            viewport_bbox: optional [minLon, minLat, maxLon, maxLat] in EPSG:4326

        Returns:
            dict: {
                'mapConfig': serialized map configuration,
                'markers': list of marker data with coordinates and SIDC,
                'totalCount': total number of markers,
                'useGeoField': whether GeoPoint path is active,
                'displayFieldLabels': {field_name: field_description},
            }
        """
        self.ensure_one()

        # Build map configuration
        map_config = (
            self.map_config_id._serialize_config() if self.map_config_id else {}
        )

        # Override base layer visibility when widget specifies a preference
        if self.base_layer_id and map_config.get("layers"):
            chosen_id = self.base_layer_id.id
            for layer in map_config["layers"]:
                if layer.get("isBaseLayer"):
                    layer["isVisible"] = layer["id"] == chosen_id

        # Inject labels overlay when enabled
        if self.show_labels_overlay:
            self._inject_labels_overlay(map_config)

        # Build SIDC lookup from map config icon mappings
        sidc_lookup = self._build_sidc_lookup()

        # Fetch and process markers
        markers = []
        use_geo = bool(self.geo_field_name)
        has_coord_source = use_geo or self.coordinate_field_name

        if self.model_id and has_coord_source:
            if use_geo:
                markers = self._fetch_markers_geo(sidc_lookup, viewport_bbox)
            else:
                markers = self._fetch_markers(sidc_lookup)

        # Build display field labels
        display_field_labels = {}
        for f in self.display_field_ids:
            display_field_labels[f.name] = f.field_description

        return {
            "mapConfig": map_config,
            "markers": markers,
            "totalCount": len(markers),
            "useGeoField": use_geo,
            "displayFieldLabels": display_field_labels,
        }

    def _build_sidc_lookup(self):
        """Build category_id -> SIDC code lookup dict from icon mappings.

        Returns:
            dict: {category_id: sidc_code}
        """
        lookup = {}
        if not self.map_config_id:
            return lookup

        for mapping in self.map_config_id.icon_mapping_ids:
            if mapping.category_id:
                lookup[mapping.category_id] = mapping.sidc

        return lookup

    def _inject_labels_overlay(self, map_config):
        """Append a CartoDB labels overlay to the config layers if not present.

        Checks whether the config already contains a labels layer to avoid
        duplicates, then appends a synthetic overlay entry.

        Args:
            map_config: serialized map config dict (mutated in place)
        """
        layers = map_config.setdefault("layers", [])
        label_types = {"labels_cartodb_light", "labels_cartodb_dark"}
        if any(ly.get("layerType") in label_types for ly in layers):
            return

        layers.append(
            {
                "id": "labels_overlay",
                "name": "Labels (CartoDB Light)",
                "layerType": "labels_cartodb_light",
                "sourceType": "XYZ",
                "url": "https://{a-c}.basemaps.cartocdn.com/light_only_labels/{z}/{x}/{y}.png",
                "isBaseLayer": False,
                "isVisible": True,
                "opacity": 1.0,
                "sequence": 999,
            }
        )

    def _get_display_field_names(self):
        """Return list of display field names configured for popup."""
        return [f.name for f in self.display_field_ids]

    def _extract_display_attributes(self, rec, display_fields):
        """Extract display field values from a record dict.

        Args:
            rec: Record dict from search_read
            display_fields: list of field names

        Returns:
            dict: {field_name: display_value}
        """
        attrs = {}
        for fname in display_fields:
            val = rec.get(fname)
            if isinstance(val, (list, tuple)) and len(val) == 2:
                # Many2one → use display name
                val = val[1]
            attrs[fname] = val
        return attrs

    def _fetch_markers(self, sidc_lookup):
        """Fetch records and convert to marker data.

        Args:
            sidc_lookup: dict mapping category_id to SIDC code

        Returns:
            list: Marker dictionaries with coordinates and SIDC
        """
        Model = self.env[self.model_name]

        # Build domain
        domain = self._build_marker_domain()

        # Determine fields to read
        fields_to_read = [self.coordinate_field_name, "display_name"]
        category_field = self._resolve_category_field()
        has_category = category_field and category_field in Model._fields

        if has_category:
            fields_to_read.append(category_field)

        display_fields = self._get_display_field_names()
        for df in display_fields:
            if df not in fields_to_read and df in Model._fields:
                fields_to_read.append(df)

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

            # Get SIDC from category
            sidc = None
            category_id = None
            category_name = None

            if has_category:
                category_data = rec.get(category_field)
                if category_data:
                    category_id = (
                        category_data[0]
                        if isinstance(category_data, (list, tuple))
                        else category_data
                    )
                    category_name = (
                        category_data[1]
                        if isinstance(category_data, (list, tuple))
                        else None
                    )
                    sidc = sidc_lookup.get(category_id)

            markers.append(
                {
                    "id": rec["id"],
                    "coordinates": lonlat,
                    "sidc": sidc,
                    "label": rec.get("display_name", ""),
                    "categoryId": category_id,
                    "categoryName": category_name,
                    "attributes": self._extract_display_attributes(rec, display_fields),
                }
            )

        return markers

    def _fetch_markers_geo(self, sidc_lookup, viewport_bbox=None):
        """Fetch records using GeoPoint field — returns GeoJSON directly.

        Reads the geo field via OCA's convert_to_read() pipeline
        (PostGIS WKB -> Shapely -> GeoJSON) then batch-transforms
        coordinates from SRID 3857 to lon/lat (EPSG:4326).

        Args:
            sidc_lookup: dict mapping category_id to SIDC code
            viewport_bbox: optional [minLon, minLat, maxLon, maxLat] (EPSG:4326)

        Returns:
            list: Marker dictionaries with coordinates and SIDC
        """
        Model = self.env[self.model_name]
        geo_fname = self.geo_field_name

        # Build domain (period + custom + geo not-null + optional viewport)
        domain = self._build_marker_domain_geo(viewport_bbox)

        # Fields to read — include the geo field for coordinates
        fields_to_read = [geo_fname, "display_name"]
        category_field = self._resolve_category_field()
        has_category = category_field and category_field in Model._fields
        if has_category:
            fields_to_read.append(category_field)

        display_fields = self._get_display_field_names()
        for df in display_fields:
            if df not in fields_to_read and df in Model._fields:
                fields_to_read.append(df)

        records = Model.search_read(domain, fields_to_read)
        if not records:
            return []

        # Extract 3857 coordinates from GeoJSON, keyed by record id
        coords_3857 = {}
        for rec in records:
            geojson_str = rec.get(geo_fname)
            if not geojson_str:
                continue
            try:
                geojson_obj = json.loads(geojson_str)
                xy = geojson_obj.get("coordinates")
                if xy and len(xy) >= 2:
                    coords_3857[rec["id"]] = (xy[0], xy[1])
            except (json.JSONDecodeError, TypeError):
                continue

        if not coords_3857:
            return []

        # Batch transform 3857 -> 4326 in one SQL call
        lonlat_map = self._batch_transform_3857_to_4326(coords_3857)

        markers = []
        for rec in records:
            lonlat = lonlat_map.get(rec["id"])
            if not lonlat:
                continue

            # SIDC from category
            sidc = None
            category_id = None
            category_name = None

            if has_category:
                category_data = rec.get(category_field)
                if category_data:
                    category_id = (
                        category_data[0]
                        if isinstance(category_data, (list, tuple))
                        else category_data
                    )
                    category_name = (
                        category_data[1]
                        if isinstance(category_data, (list, tuple))
                        else None
                    )
                    sidc = sidc_lookup.get(category_id)

            markers.append(
                {
                    "id": rec["id"],
                    "coordinates": lonlat,
                    "sidc": sidc,
                    "label": rec.get("display_name", ""),
                    "categoryId": category_id,
                    "categoryName": category_name,
                    "attributes": self._extract_display_attributes(rec, display_fields),
                }
            )

        return markers

    def _batch_transform_3857_to_4326(self, coords_3857):
        """Batch-transform {id: (x, y)} from SRID 3857 to [lon, lat].

        Uses a single SQL query with UNNEST for efficiency.

        Args:
            coords_3857: dict {record_id: (x, y)} in EPSG:3857

        Returns:
            dict: {record_id: [lon, lat]} in EPSG:4326
        """
        ids = list(coords_3857.keys())
        xs = [coords_3857[rid][0] for rid in ids]
        ys = [coords_3857[rid][1] for rid in ids]

        self.env.cr.execute(
            """
            SELECT
                rid,
                ST_X(ST_Transform(ST_SetSRID(ST_MakePoint(x, y), 3857), 4326)),
                ST_Y(ST_Transform(ST_SetSRID(ST_MakePoint(x, y), 3857), 4326))
            FROM UNNEST(%s::int[], %s::float8[], %s::float8[])
                AS t(rid, x, y)
            """,
            (ids, xs, ys),
        )
        return {row[0]: [row[1], row[2]] for row in self.env.cr.fetchall()}

    def _build_marker_domain_geo(self, viewport_bbox=None):
        """Build domain for GeoPoint-based marker query.

        Includes period domain, custom domain, geo-not-null,
        and optional viewport bbox spatial filter via geo_intersect.

        Args:
            viewport_bbox: [minLon, minLat, maxLon, maxLat] in EPSG:4326

        Returns:
            list: Combined domain
        """
        domain = self._build_marker_domain_base()

        # Filter out records without geo data
        geo_fname = self.geo_field_name
        domain = expression.AND([domain, [(geo_fname, "!=", False)]])

        # Viewport spatial filter
        if viewport_bbox and len(viewport_bbox) == 4:
            try:
                bbox_polygon = self._viewport_to_bbox_3857(viewport_bbox)
                if bbox_polygon:
                    domain = expression.AND(
                        [domain, [(geo_fname, "geo_intersect", bbox_polygon)]]
                    )
            except Exception:
                _logger.debug("Viewport bbox conversion failed", exc_info=True)

        return domain

    def _viewport_to_bbox_3857(self, viewport_bbox):
        """Convert [minLon, minLat, maxLon, maxLat] (4326) to Shapely box (3857).

        Args:
            viewport_bbox: [minLon, minLat, maxLon, maxLat]

        Returns:
            shapely.geometry.Polygon in SRID 3857, or None
        """
        min_lon, min_lat, max_lon, max_lat = viewport_bbox

        self.env.cr.execute(
            "SELECT "
            "  ST_X(ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 3857)),"
            "  ST_Y(ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 3857)),"
            "  ST_X(ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 3857)),"
            "  ST_Y(ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 3857))",
            (min_lon, min_lat, min_lon, min_lat, max_lon, max_lat, max_lon, max_lat),
        )
        row = self.env.cr.fetchone()
        if not row:
            return None
        return box(row[0], row[1], row[2], row[3])

    def _build_marker_domain_base(self):
        """Build base domain shared by both geo and text coordinate paths.

        Combines custom domain filter and period domain from dashboard context.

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

        return domain

    def _build_marker_domain(self):
        """Build domain for text-coordinate marker query (fallback path).

        Returns:
            list: Combined domain including coordinate not-null filter
        """
        domain = self._build_marker_domain_base()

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
