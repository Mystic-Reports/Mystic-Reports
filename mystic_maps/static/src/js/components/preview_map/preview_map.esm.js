/** @odoo-module */
/* global ol ms */

import { Component, onMounted, onPatched, reactive, useRef } from "@odoo/owl";

import { MilsymbolHelper } from "../../utils/milsymbol_helper.esm";
import { sandboxConfigStore } from "../../stores/sandbox_config_store.esm";
import { toDecimal, toMGRS } from "../../utils/mgrs.esm";

/**
 * Preview map component using OpenLayers.
 * Renders the map with the currently selected base layer.
 * Uses a layer cache to preload all layers and toggle visibility for smooth switching.
 */
export class PreviewMap extends Component {
    static template = "mystic_maps.PreviewMap";

    setup() {
        this.mapRef = useRef("mapContainer");
        this.coordsDisplayRef = useRef("coordsDisplay");
        this.map = null;
        // Cache of layer ID -> OL layer
        this.layerCache = new Map();
        this.activeLayerId = null;
        this.markersLayer = null;
        this.milsymbolHelper = new MilsymbolHelper();

        // Subscribe to store changes
        this.configStore = reactive(sandboxConfigStore, () => {
            this.onConfigChange();
        });

        onMounted(() => {
            this.initMap();
        });

        onPatched(() => {
            // Ensure map size is correct after DOM updates
            if (this.map) {
                this.map.updateSize();
            }
        });
    }

    /**
     * Initialize OpenLayers map.
     */
    initMap() {
        if (!this.mapRef.el || !window.ol) {
            console.error("Map container or OpenLayers not available");
            return;
        }

        const mapConfig = this.configStore.getMapConfig();

        // Create map without layers first
        this.map = new ol.Map({
            target: this.mapRef.el,
            layers: [],
            view: new ol.View({
                center: ol.proj.fromLonLat(mapConfig.center),
                zoom: mapConfig.zoom,
            }),
            controls: ol.control.defaults.defaults().extend([
                new ol.control.ScaleLine(),
                new ol.control.FullScreen(),
            ]),
        });

        // Pre-create all base layers (hidden) for smooth switching
        this.initBaseLayers();

        // Add sample points for demonstration
        this.addSamplePoints();

        // Add coordinate tracking
        this.initCoordinateTracking();
    }

    /**
     * Initialize mouse coordinate tracking.
     */
    initCoordinateTracking() {
        this.map.on("pointermove", (evt) => {
            if (evt.dragging) return;

            const coord = ol.proj.toLonLat(evt.coordinate);
            this.updateCoordinateDisplay(coord[1], coord[0]);
        });

        // Clear on mouse leave
        this.map.getViewport().addEventListener("mouseout", () => {
            if (this.coordsDisplayRef.el) {
                this.coordsDisplayRef.el.textContent = "Move cursor over map";
            }
        });
    }

    /**
     * Update the coordinate display with current mouse position.
     * @param {Number} lat - Latitude
     * @param {Number} lon - Longitude
     */
    updateCoordinateDisplay(lat, lon) {
        if (!this.coordsDisplayRef.el) return;

        // 10m precision for MGRS
        let text = "";
        if (this.configStore.coordFormat === "mgrs") {
            text = toMGRS(lat, lon, 4);
        } else {
            text = toDecimal(lat, lon, 5);
        }

        this.coordsDisplayRef.el.textContent = text;
    }

    /**
     * Pre-create all base layers and add them to the map (hidden).
     * This allows for instant switching without tile loading delays.
     */
    initBaseLayers() {
        const layers = this.configStore.layers || [];

        layers.forEach((layerConfig) => {
            if (layerConfig.isBaseLayer) {
                const olLayer = this.createLayer(layerConfig);
                olLayer.setVisible(layerConfig.isVisible);
                // Base layers at bottom
                olLayer.setZIndex(0);

                this.layerCache.set(layerConfig.id, olLayer);
                this.map.addLayer(olLayer);

                if (layerConfig.isVisible) {
                    this.activeLayerId = layerConfig.id;
                }
            }
        });
    }

    /**
     * Create an OpenLayers layer from config.
     * @param {Object} layerConfig - Layer configuration
     * @returns {ol.layer.Tile}
     */
    createLayer(layerConfig) {
        if (!layerConfig) {
            // Preload tiles at all zoom levels
            return new ol.layer.Tile({
                source: new ol.source.OSM(),
                preload: Infinity,
            });
        }

        const { sourceType, url, opacity } = layerConfig;

        let source = null;
        switch (sourceType) {
            case "OSM":
                source = new ol.source.OSM();
                break;
            case "XYZ":
                source = new ol.source.XYZ({
                    url: url,
                    crossOrigin: "anonymous",
                });
                break;
            case "WMS":
                source = new ol.source.TileWMS({
                    url: url,
                    params: layerConfig.wmsParams || {},
                    crossOrigin: "anonymous",
                });
                break;
            case "WMTS":
                source = new ol.source.XYZ({
                    url: url,
                    crossOrigin: "anonymous",
                });
                break;
            default:
                source = new ol.source.OSM();
        }

        // Preload tiles for smoother switching
        return new ol.layer.Tile({
            source: source,
            opacity: opacity || 1.0,
            preload: Infinity,
        });
    }

    /**
     * Handle config store changes.
     * Toggle layer visibility instead of replacing layers.
     */
    onConfigChange() {
        if (!this.map) return;

        const layers = this.configStore.layers || [];

        layers.forEach((layerConfig) => {
            if (!layerConfig.isBaseLayer) return;

            let olLayer = this.layerCache.get(layerConfig.id);

            // If layer doesn't exist in cache, create it
            if (!olLayer) {
                olLayer = this.createLayer(layerConfig);
                olLayer.setZIndex(0);
                this.layerCache.set(layerConfig.id, olLayer);
                this.map.getLayers().insertAt(0, olLayer);
            }

            // Toggle visibility
            olLayer.setVisible(layerConfig.isVisible);

            // Update opacity
            olLayer.setOpacity(layerConfig.opacity);

            if (layerConfig.isVisible) {
                this.activeLayerId = layerConfig.id;
            }
        });
    }

    /**
     * Add sample points with military symbols based on icon mappings.
     */
    addSamplePoints() {
        const iconMappings = this.configStore.getIconMappings();

        // If no mappings, show fallback circles
        if (!iconMappings || iconMappings.length === 0) {
            this.addFallbackPoints();
            return;
        }

        // Generate sample points scattered around the map center
        // Each point gets assigned an icon mapping
        const baseCoord = this.configStore.config?.defaultCenter || [35, 49];
        const features = [];

        iconMappings.forEach((mapping, index) => {
            // Scatter points in a grid pattern around center
            const row = Math.floor(index / 4);
            const col = index % 4;
            const lon = baseCoord[0] - 1.5 + Number(col);
            const lat = baseCoord[1] + 1.0 - row * 0.8;

            const feature = new ol.Feature({
                geometry: new ol.geom.Point(ol.proj.fromLonLat([lon, lat])),
                name: mapping.name || mapping.targetTypeName || `Icon ${index + 1}`,
                sidc: mapping.sidc,
                mapping: mapping,
            });

            // Create style with Milsymbol icon
            const style = this.createMilsymbolStyle(mapping.sidc, mapping.iconSize || 35);
            if (style) {
                feature.setStyle(style);
            }

            features.push(feature);
        });

        const vectorSource = new ol.source.Vector({ features });

        this.markersLayer = new ol.layer.Vector({
            source: vectorSource,
            zIndex: 10,
        });

        this.map.addLayer(this.markersLayer);

        // Add popup interaction
        this.addPopupInteraction();
    }

    /**
     * Create OpenLayers style from SIDC using Milsymbol SVG for crisp vector rendering.
     * @param {String} sidc - Symbol identification code
     * @param {Number} size - Symbol size in pixels
     * @returns {ol.style.Style} OpenLayers style
     */
    createMilsymbolStyle(sidc, size = 35) {
        if (!MilsymbolHelper.isAvailable() || !sidc) {
            return this.createFallbackStyle();
        }

        try {
            const symbol = new ms.Symbol(sidc, { size: size });
            const svgString = symbol.asSVG();
            const anchor = symbol.getAnchor();
            const symbolSize = symbol.getSize();

            // Convert SVG to data URL for OpenLayers
            const svgDataUrl = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgString);

            return new ol.style.Style({
                image: new ol.style.Icon({
                    src: svgDataUrl,
                    anchor: [anchor.x / symbolSize.width, anchor.y / symbolSize.height],
                    scale: 1,
                }),
            });
        } catch (e) {
            console.warn("Failed to create Milsymbol style:", e);
            return this.createFallbackStyle();
        }
    }

    /**
     * Create fallback circle style.
     * @returns {ol.style.Style} OpenLayers circle style
     */
    createFallbackStyle() {
        return new ol.style.Style({
            image: new ol.style.Circle({
                radius: 8,
                fill: new ol.style.Fill({ color: "#FF680A" }),
                stroke: new ol.style.Stroke({ color: "#FFFFFF", width: 2 }),
            }),
        });
    }

    /**
     * Add fallback points when no icon mappings available.
     */
    addFallbackPoints() {
        const baseCoord = this.configStore.config?.defaultCenter || [35, 49];
        const samplePoints = [
            [baseCoord[0], baseCoord[1]],
            [baseCoord[0] - 0.5, baseCoord[1] + 0.2],
            [baseCoord[0] + 0.5, baseCoord[1] - 0.2],
        ];

        const features = samplePoints.map((coord, i) => {
            return new ol.Feature({
                geometry: new ol.geom.Point(ol.proj.fromLonLat(coord)),
                name: `Sample Point ${i + 1}`,
            });
        });

        const vectorSource = new ol.source.Vector({ features });

        this.markersLayer = new ol.layer.Vector({
            source: vectorSource,
            style: this.createFallbackStyle(),
            zIndex: 10,
        });

        this.map.addLayer(this.markersLayer);
    }

    /**
     * Add click interaction for popup on markers.
     */
    addPopupInteraction() {
        // Create popup overlay
        const popupEl = document.createElement("div");
        popupEl.className = "ol-popup";
        popupEl.innerHTML = `
            <div class="ol-popup-content p-2 bg-white rounded shadow-sm border" style="min-width: 150px;">
                <div class="popup-title fw-bold"></div>
                <div class="popup-sidc small text-muted font-monospace"></div>
            </div>
        `;

        const popup = new ol.Overlay({
            element: popupEl,
            positioning: "bottom-center",
            stopEvent: false,
            offset: [0, -10],
        });
        this.map.addOverlay(popup);

        // Click handler
        this.map.on("click", (evt) => {
            const feature = this.map.forEachFeatureAtPixel(evt.pixel, (f) => f);
            if (feature) {
                const coords = feature.getGeometry().getCoordinates();
                popupEl.querySelector(".popup-title").textContent = feature.get("name") || "Unknown";
                popupEl.querySelector(".popup-sidc").textContent = feature.get("sidc") || "";
                popup.setPosition(coords);
            } else {
                popup.setPosition(undefined);
            }
        });

        // Pointer cursor on hover
        this.map.on("pointermove", (evt) => {
            const hit = this.map.hasFeatureAtPixel(evt.pixel);
            this.map.getTargetElement().style.cursor = hit ? "pointer" : "";
        });
    }

    /**
     * Refresh markers when icon mappings change.
     */
    refreshMarkers() {
        if (!this.map) return;

        // Remove old markers layer
        if (this.markersLayer) {
            this.map.removeLayer(this.markersLayer);
            this.markersLayer = null;
        }

        // Re-add with updated mappings
        this.addSamplePoints();
    }
}
