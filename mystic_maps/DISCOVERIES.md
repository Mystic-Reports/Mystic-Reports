# Boundary Map: OCA vs Direct PostGIS vs In-House

## What OCA `base_geoengine` Covers

**Storage & field types** — `fields.GeoPoint`, `GeoPolygon`, `GeoMultiLine`, etc. Under the hood: PostGIS columns with GIST indexes, SRID 3857 (Web Mercator). Shapely for Python geometry objects.

**Read/write pipeline** — `convert_to_read()` returns GeoJSON strings (via `geojson.dumps()`), `convert_to_column()` accepts GeoJSON/WKT/Shapely and writes `SRID=3857;WKT`. `from_latlon()`/`to_latlon()` handle 4326<->3857 transforms via PostGIS `ST_Transform`.

**Domain operators** — Monkey-patches Odoo's `_condition_to_sql` to support: `geo_intersect` (`ST_Intersects`), `geo_within` (`ST_Within`), `geo_contains` (`ST_Contains`), `geo_touch` (`ST_Touches`), `geo_greater`/`geo_lesser`/`geo_equal` (area comparison). Accepts Shapely objects, WKT strings, or GeoJSON as operands.

**JS** — Bundles OpenLayers 10.5.0 at `/base_geoengine/static/lib/ol-10.5.0/ol.js`. Has geoengine view type with vector/raster layer models, but those are tied to `ir.ui.view` FK (not usable without geoengine views).

## What's Missing from OCA (Must Go Direct PostGIS)

| Gap | Why OCA can't | What's needed |
|-----|---------------|---------------|
| `ST_ClusterDBSCAN` | No analytical functions, only predicates | Server-side clustering for 10K+ points |
| `ST_Buffer`, `ST_ConvexHull` | Not exposed as operators | Buffer zones, operational boundaries |
| `ST_DWithin`, KNN `<->` | No distance/proximity operators | Index-accelerated proximity queries |
| `ST_VoronoiPolygons` | Not exposed | Territory/influence modeling |
| `ST_HexagonGrid`/`ST_SquareGrid` | Not exposed | Server-side heatmap density |
| `ST_Transform` at query time | Hardcoded SRID 3857 | Precision distance in UTM zones |
| Raster layers without geoengine views | `geoengine.raster.layer` requires `view_id` FK | Standalone OWL map actions need XYZ/WMS layers |

## What We Built

### Reusing OCA

- **`geo_field_id` on map widget** — reads GeoPoint via OCA's `convert_to_read()` pipeline, skips MGRS text parsing entirely
- **`geo_intersect` domain operator** for viewport bbox spatial filtering (wired up server-side, JS side reserved for Phase 3 clustering)
- **Batch `ST_Transform`** (3857->4326) via single `UNNEST` SQL call for all markers — OCA's `to_latlon()` is per-point, we go direct for bulk

### Covering OCA Gaps (In-House)

- **`mystic.map.config.layer`** — decoupled from geoengine views, supports XYZ/WMS/WMTS tile sources (Esri Satellite, CartoDB Dark, Stadia Terrain)
- **`mystic.map.icon.mapping`** — SIDC <-> category linkage via `Many2oneReference`, milsymbol rendering (MIL-STD-2525D)
- **MGRS conversion** — Python (`mgrs` lib) and JS (`mgrs.esm.js`) for cursor display and text field fallback
- **Map sandbox client action** — standalone OWL, not a geoengine view type

### Phase 3 Hooks (API Ready, Not Wired to UI)

- **`viewport_bbox`** parameter on controller + `_build_marker_domain_geo()` with Shapely `box` — ready for when server-side clustering replaces client-side rendering at scale
- **Direct PostGIS analytical functions** (`ST_ClusterDBSCAN`, etc.) — will be `cr.execute()` wrappers, not ORM

---

## `mystic_maps` Module Audit: What Stays and Why

`mystic_maps` depends on `base_geoengine` for exactly one thing: the OpenLayers 10.5.0 JS bundle. It does not use GeoPoint fields, `convert_to_read()`, domain operators, or any OCA Python-side spatial logic. This is by design — the module is a UI/configuration layer, not a spatial data layer.

**Nothing in `mystic_maps` duplicates or should be replaced by OCA:**

**`mystic.map.config.layer`** — Cannot use OCA's `geoengine.raster.layer` because that model requires a FK to `ir.ui.view` of type geoengine. We use standalone OWL client actions, not geoengine views. Our layer model also supports XYZ tile presets (Esri Satellite, CartoDB Dark, Stadia Terrain) which OCA doesn't cover.

**`mystic.map.icon.mapping`** — Military domain. SIDC code composition (MIL-STD-2525D), milsymbol SVG rendering, `Many2oneReference` for flexible category linkage. OCA has no concept of military symbology.

**`mgrs.esm.js`** — Client-side MGRS/DMS/decimal coordinate formatting for cursor display. Pure math, no PostGIS involvement. The Python `mgrs` lib is used separately for text field parsing on the server side.

**`milsymbol_helper.esm.js`** — Wrapper around `milsymbol.js` with OL style caching. Converts 20-char SIDC codes to SVG data URIs. Domain-specific, nothing to do with OCA.

**`sandbox_config_store.esm.js`** — Reactive OWL store for layer visibility/opacity toggling in the sandbox UI. Pure client-side state management.

**`preview_map.esm.js`** — Sandbox preview with sample points and popup interaction. Uses OL directly (`ol.Feature`, `ol.geom.Point`, `ol.proj.fromLonLat`). Creates demo features in JS, does not read spatial data from the database.

**Map sandbox client action** — Registered as `ir.actions.client`, not an `ir.ui.view`. This is the right pattern for a custom OWL interaction that doesn't fit Odoo's standard view types.

**`default_center_lon`/`lat` on `mystic.map.config`** — Float pair for UI configuration. Converting to GeoPoint would add a PostGIS round-trip for zero benefit (not queryable spatial data).

> **Summary:** `mystic_maps` is a clean UI layer on top of OpenLayers. It fills the gap between "OCA gives me PostGIS fields and `ol.js`" and "I need a military map configuration UI with layer presets, SIDC editing, and a sandbox." No code to remove, no OCA overlap to resolve.
