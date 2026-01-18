"""Map widget data adapter - converts MGRS coordinates to Leaflet markers."""

from odoo import models

from ..tools.mgrs import mgrs_to_latlon


class MapDataAdapterMixin(models.AbstractModel):
    _name = "dataviz.widget.map.adapter.mixin"
    _description = "Map Data Adapter Mixin"
    _auto = False

    def _get_map_data(self):
        """Fetch records and transform MGRS coordinates to Leaflet marker data."""
        self.ensure_one()

        if self.widget_type != "map":
            return {}

        if not self.sudo().map_coordinate_field_id:
            return {"error": "No coordinate field configured"}

        coord_field = self.sudo().map_coordinate_field_id.name
        model_name = self.model_name

        if not model_name:
            return {"error": "No model configured"}

        domain = self._build_domain()
        limit = self.max_records if self.max_records > 0 else None

        records = (
            self.env[model_name]
            .sudo()
            .search_read(
                domain,
                fields=["id", coord_field, "display_name"],
                limit=limit,
            )
        )

        markers = []
        min_lat = max_lat = min_lng = max_lng = None

        for record in records:
            coord_value = record.get(coord_field)
            if not coord_value:
                continue

            result = mgrs_to_latlon(coord_value)
            if not result:
                continue

            lat, lng = result
            markers.append(
                {
                    "id": record["id"],
                    "lat": lat,
                    "lng": lng,
                    "label": record.get("display_name") or f"Record #{record['id']}",
                    "coordinate": coord_value,
                }
            )

            if min_lat is None:
                min_lat = max_lat = lat
                min_lng = max_lng = lng
            else:
                min_lat, max_lat = min(min_lat, lat), max(max_lat, lat)
                min_lng, max_lng = min(min_lng, lng), max(max_lng, lng)

        bounds = None
        if markers:
            lat_pad = (max_lat - min_lat) * 0.1 or 0.01
            lng_pad = (max_lng - min_lng) * 0.1 or 0.01
            bounds = {
                "min_lat": min_lat - lat_pad,
                "max_lat": max_lat + lat_pad,
                "min_lng": min_lng - lng_pad,
                "max_lng": max_lng + lng_pad,
            }

        return {
            "markers": markers,
            "bounds": bounds,
            "model": model_name,
        }
