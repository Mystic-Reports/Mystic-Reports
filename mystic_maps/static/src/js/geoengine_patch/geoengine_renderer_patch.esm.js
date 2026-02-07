/** @odoo-module */
/* global ol */

import { GeoengineRenderer } from "@base_geoengine/js/views/geoengine/geoengine_renderer/geoengine_renderer.esm";
import { MilsymbolHelper } from "../utils/milsymbol_helper.esm";
import { patch } from "@web/core/utils/patch";

/**
 * Cache for loaded map configs keyed by config ID.
 * @type {Map<Number, Object>}
 */
const configCache = new Map();

/**
 * Cache of rendered styles per feature ID for select/hover lookup.
 * Populated by styleVectorLayer, read by selectStyle.
 * @type {Map<*, ol.style.Style>}
 */
const featureStyleCache = new Map();

/**
 * Stroke dash patterns for OL.
 */
const DASH_PATTERNS = {
    solid: null,
    dashed: [10, 6],
    dotted: [2, 4],
};

/**
 * Convert hex color + opacity to rgba string.
 * @param {String} hex - Hex color (e.g. "#3388ff")
 * @param {Number} opacity - Opacity 0-1
 * @returns {String} rgba string
 */
function hexToRgba(hex, opacity) {
    const r = parseInt(hex.slice(1, 3), 16);
    const g = parseInt(hex.slice(3, 5), 16);
    const b = parseInt(hex.slice(5, 7), 16);
    return `rgba(${r}, ${g}, ${b}, ${opacity})`;
}

patch(GeoengineRenderer.prototype, {
    /**
     * Load mystic map config for a vector layer cfg.
     * Returns cached config or fetches from server.
     * @param {Number} configId - Map config ID
     * @returns {Object|null} Parsed config
     */
    async loadMysticMapConfig(configId) {
        if (configCache.has(configId)) {
            return configCache.get(configId);
        }

        try {
            const [data] = await this.orm.read(
                "mystic.map.config",
                [configId],
                ["config_json"]
            );
            const config = JSON.parse(data.config_json);
            configCache.set(configId, config);
            return config;
        } catch (e) {
            console.warn("Failed to load mystic map config:", e);
            return null;
        }
    },

    /**
     * Find the field name on data records that is a Many2one to the
     * category model. Uses the view's field definitions.
     * @param {String} categoryModel - Target model name (e.g. "bbps.target.type")
     * @param {Object} fields - Field definitions from props.data.fields
     * @returns {String|null} Field name or null
     */
    findCategoryField(categoryModel, fields) {
        if (!categoryModel || !fields) {
            return null;
        }
        for (const [fieldName, fieldDef] of Object.entries(fields)) {
            if (
                fieldDef.type === "many2one" &&
                fieldDef.relation === categoryModel
            ) {
                return fieldName;
            }
        }
        return null;
    },

    /**
     * Override createVectorLayer to preload mystic config.
     * @param {Object} cfg - Vector layer configuration
     * @returns {ol.layer.Vector}
     */
    async createVectorLayer(cfg) {
        // If vector layer has map_config_id, preload the config
        if (cfg.map_config_id) {
            const configId =
                typeof cfg.map_config_id === "object"
                    ? cfg.map_config_id[0]
                    : cfg.map_config_id;
            cfg._mysticConfig = await this.loadMysticMapConfig(configId);

            if (cfg._mysticConfig) {
                this._hasMysticConfig = true;
                this._mysticConfigData = cfg._mysticConfig;
            }

            // Find category field on the source model
            if (cfg._mysticConfig?.categoryModel && this.props.data?.fields) {
                cfg._categoryField = this.findCategoryField(
                    cfg._mysticConfig.categoryModel,
                    this.props.data.fields
                );
            }
        }
        return super.createVectorLayer(cfg);
    },

    /**
     * Override renderVectorLayers to apply mystic config base layers
     * and hide the default layers panel when a config is active.
     */
    async renderVectorLayers() {
        await super.renderVectorLayers();
        if (!this._hasMysticConfig || !this._mysticConfigData) {
            return;
        }
        // Hide the geoengine layers panel — mystic config owns layers
        const panel = document.querySelector(".menu.border-end");
        if (panel) {
            panel.style.display = "none";
        }
        // Replace geoengine raster layers with mystic config layers
        this._applyMysticBaseLayers(this._mysticConfigData);
    },

    /**
     * Replace geoengine tile layers with mystic config layers.
     * Base layers go into a "Base maps" group at index 0.
     * Overlay layers (e.g. labels) are added on top of base but below vectors.
     * @param {Object} config - Parsed mystic map config
     */
    _applyMysticBaseLayers(config) {
        const allLayers = config.layers || [];
        if (!allLayers.length) {
            return;
        }
        const baseLayers = allLayers.filter((l) => l.isBaseLayer);
        const overlayLayers = allLayers.filter((l) => !l.isBaseLayer);

        // Remove existing base map group
        const toRemove = [];
        this.map.getLayers().forEach((layer) => {
            if (
                layer.get("title") === "Base maps" ||
                layer.get("title") === "mystic-overlay"
            ) {
                toRemove.push(layer);
            }
        });
        toRemove.forEach((layer) => this.map.removeLayer(layer));

        // Insert base layers at index 0
        if (baseLayers.length) {
            const olBase = baseLayers.map((l) =>
                this._createMysticTileLayer(l)
            );
            this.map
                .getLayers()
                .insertAt(
                    0,
                    new ol.layer.Group({ title: "Base maps", layers: olBase })
                );
        }

        // Insert overlay tile layers (labels, etc.) at index 1 — above base, below vectors
        if (overlayLayers.length) {
            const olOverlays = overlayLayers.map((l) =>
                this._createMysticTileLayer(l)
            );
            this.map.getLayers().insertAt(
                1,
                new ol.layer.Group({
                    title: "mystic-overlay",
                    layers: olOverlays,
                })
            );
        }
    },

    /**
     * Create an OL tile layer from a mystic layer config dict.
     * @param {Object} cfg - Layer config from config_json
     * @returns {ol.layer.Tile}
     */
    _createMysticTileLayer(cfg) {
        const opts = {
            title: cfg.name,
            visible: cfg.isVisible,
            opacity: cfg.opacity || 1.0,
        };
        switch (cfg.sourceType) {
            case "OSM":
                return new ol.layer.Tile({
                    ...opts,
                    source: new ol.source.OSM(),
                });
            case "XYZ":
                return new ol.layer.Tile({
                    ...opts,
                    source: new ol.source.XYZ({ url: cfg.url }),
                });
            case "WMS":
                return new ol.layer.Tile({
                    ...opts,
                    source: new ol.source.TileWMS({
                        url: cfg.url,
                        params: cfg.wmsParams || {},
                    }),
                });
            default:
                return new ol.layer.Tile({
                    ...opts,
                    source: new ol.source.OSM(),
                });
        }
    },

    /**
     * Override selectStyle to use a larger hit area for Point features.
     * The base uses a 6px circle which causes a hit-detection jitter loop
     * with large SVG icons (milsymbol).
     * Note: this is called as a plain callback (no `this` binding).
     * @param {ol.Feature} feature - The selected feature
     * @returns {ol.style.Style}
     */
    selectStyle(feature) {
        var geomType = feature.getGeometry().getType();
        if (geomType === "Point" || geomType === "MultiPoint") {
            var cached = featureStyleCache.get(feature.getId());
            if (cached) {
                var image = cached.getImage();
                if (image && image.getSrc) {
                    return new ol.style.Style({
                        image: new ol.style.Icon({
                            src: image.getSrc(),
                            scale: (image.getScale() || 1) * 1.2,
                        }),
                        zIndex: Infinity,
                    });
                }
            }
            // Fallback for non-milsymbol points
            return new ol.style.Style({
                image: new ol.style.Circle({
                    radius: 6,
                    fill: new ol.style.Fill({
                        color: [0, 153, 255, 1],
                    }),
                    stroke: new ol.style.Stroke({
                        color: [255, 255, 255, 1],
                        width: 1.5,
                    }),
                }),
                zIndex: Infinity,
            });
        }
        if (geomType === "MultiPolygon" || geomType === "Polygon") {
            return new ol.style.Style({
                fill: new ol.style.Fill({
                    color: "rgba(0, 153, 255, 0.2)",
                }),
                stroke: new ol.style.Stroke({
                    color: "rgba(0, 153, 255, 0.8)",
                    width: 2,
                }),
            });
        }
    },

    /**
     * Override styleVectorLayer to apply mystic_maps styles when configured.
     * @param {Object} cfg - Vector layer configuration
     * @param {Array} data - Record data
     * @returns {Object} Style info with {style, legend}
     */
    styleVectorLayer(cfg, data) {
        if (!cfg._mysticConfig) {
            return super.styleVectorLayer(cfg, data);
        }

        const config = cfg._mysticConfig;
        const iconMappings = config.iconMappings || [];
        const polygonStyles = config.polygonStyles || [];
        const categoryField = cfg._categoryField;

        // Build lookup maps: categoryId -> mapping/style
        const iconByCategoryId = new Map();
        const polyByCategoryId = new Map();
        let defaultIcon = null;
        let defaultPoly = null;

        iconMappings.forEach((m) => {
            if (m.categoryId) {
                iconByCategoryId.set(m.categoryId, m);
            } else if (!defaultIcon) {
                defaultIcon = m;
            }
        });

        polygonStyles.forEach((s) => {
            if (s.categoryId) {
                polyByCategoryId.set(s.categoryId, s);
            } else if (!defaultPoly) {
                defaultPoly = s;
            }
        });

        // Pre-generate OL styles for icons (cached by SIDC)
        const milsymbolHelper = new MilsymbolHelper();
        const iconStyleCache = new Map();

        /**
         * Get or create OL style for an icon mapping at given resolution.
         * Icons scale down at lower zooms (higher resolutions).
         * @param {Object} mapping - Icon mapping config
         * @param {Number} resolution - Map view resolution
         * @returns {ol.style.Style|null}
         */
        const getIconStyle = (mapping, resolution) => {
            if (!mapping?.sidc || !MilsymbolHelper.isAvailable()) {
                return null;
            }
            // Clamp scale: full size at res<=100, half size at res>=5000
            const scale = Math.max(
                0.5,
                Math.min(1, 100 / (resolution || 100))
            );
            const key = `${mapping.sidc}_${mapping.iconSize || 35}_${scale.toFixed(2)}`;
            if (iconStyleCache.has(key)) {
                return iconStyleCache.get(key);
            }
            const baseStyle = milsymbolHelper.getOlStyle(mapping.sidc, {
                size: mapping.iconSize || 35,
            });
            if (!baseStyle) {
                return null;
            }
            const baseImage = baseStyle.getImage();
            const scaledStyle = new ol.style.Style({
                image: new ol.style.Icon({
                    src: baseImage.getSrc(),
                    scale: scale,
                }),
            });
            iconStyleCache.set(key, scaledStyle);
            return scaledStyle;
        };

        // Pre-generate OL styles for polygons
        const polyStyleCache = new Map();

        /**
         * Get or create OL style for a polygon style config.
         * @param {Object} polyStyle - Polygon style config
         * @returns {Array<ol.style.Style>}
         */
        const getPolyOlStyle = (polyStyle) => {
            if (!polyStyle) {
                return null;
            }
            const key = JSON.stringify(polyStyle);
            if (polyStyleCache.has(key)) {
                return polyStyleCache.get(key);
            }

            const fillColor = hexToRgba(
                polyStyle.fillColor || "#3388ff",
                polyStyle.fillOpacity !== null &&
                    polyStyle.fillOpacity !== undefined
                    ? polyStyle.fillOpacity
                    : 0.3
            );
            const lineDash = DASH_PATTERNS[polyStyle.strokeDash] || null;

            const styles = [
                new ol.style.Style({
                    fill: new ol.style.Fill({ color: fillColor }),
                    stroke: new ol.style.Stroke({
                        color: polyStyle.strokeColor || "#333333",
                        width: polyStyle.strokeWidth || 2,
                        lineDash: lineDash,
                    }),
                }),
            ];

            // Add icon at centroid if icon overlay is configured
            if (polyStyle.iconMappingSidc && MilsymbolHelper.isAvailable()) {
                const iconStyle = milsymbolHelper.getOlStyle(
                    polyStyle.iconMappingSidc,
                    { size: 30 }
                );
                if (iconStyle) {
                    // Clone with geometry function for centroid placement
                    styles.push(
                        new ol.style.Style({
                            image: iconStyle.getImage(),
                            geometry: (feature) => {
                                const extent = feature.getGeometry().getExtent();
                                return new ol.geom.Point(
                                    ol.extent.getCenter(extent)
                                );
                            },
                        })
                    );
                }
            }

            polyStyleCache.set(key, styles);
            return styles;
        };

        // Pre-compute fallback style (super not available in closures)
        const fallbackStyleInfo = super.styleVectorLayer(cfg, data);
        const fallbackStyleFn = fallbackStyleInfo.style;

        return {
            style: (feature, resolution) => {
                const geomType = feature.getGeometry().getType();
                const attrs = feature.get("attributes") || {};

                // Resolve category ID from the record's category field
                let categoryId = null;
                if (categoryField && attrs[categoryField]) {
                    const val = attrs[categoryField];
                    categoryId = typeof val === "object" ? val[0] : val;
                }

                if (geomType === "Point" || geomType === "MultiPoint") {
                    // Point: use icon mapping with resolution-based scaling
                    const mapping =
                        iconByCategoryId.get(categoryId) || defaultIcon;
                    const iconStyle = getIconStyle(mapping, resolution);
                    if (iconStyle) {
                        featureStyleCache.set(feature.getId(), iconStyle);
                        return iconStyle;
                    }
                }

                if (
                    geomType === "Polygon" ||
                    geomType === "MultiPolygon"
                ) {
                    // Polygon: use polygon style
                    const polyStyle =
                        polyByCategoryId.get(categoryId) || defaultPoly;
                    const olStyles = getPolyOlStyle(polyStyle);
                    if (olStyles) {
                        // Add label at centroid when display_polygon_labels is on
                        const label = attrs.label;
                        if (label) {
                            return [
                                ...olStyles,
                                new ol.style.Style({
                                    text: new ol.style.Text({
                                        text: String(label),
                                        fill: new ol.style.Fill({
                                            color: "#000000",
                                        }),
                                        stroke: new ol.style.Stroke({
                                            color: "#FFFFFF",
                                            width: 3,
                                        }),
                                    }),
                                    geometry: (feat) => {
                                        const ext = feat
                                            .getGeometry()
                                            .getExtent();
                                        return new ol.geom.Point(
                                            ol.extent.getCenter(ext)
                                        );
                                    },
                                }),
                            ];
                        }
                        return olStyles;
                    }
                }

                // Fallback to default geoengine style
                return fallbackStyleFn(feature);
            },
            legend: "",
        };
    },
});
