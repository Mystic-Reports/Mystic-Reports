/** @odoo-module **/
/* global ol ms */

import {Component, onWillDestroy, onWillStart, useEffect, useRef} from "@odoo/owl";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";
import {_t} from "@web/core/l10n/translation";
import {loadJS} from "@web/core/assets";
import {useMapWidgetData} from "./hooks/use_map_widget_data";
import {useService} from "@web/core/utils/hooks";

/**
 * Style caches — shared across renders, cleared on marker update.
 * @type {Map<string, ol.style.Style>}
 */
const iconStyleCache = new Map();
const hoverStyleCache = new Map();

/**
 * Default circle style for markers without SIDC.
 * @type {ol.style.Style|null}
 */
let defaultCircleStyle = null;
let defaultCircleHoverStyle = null;

/**
 * Dashboard Map Widget component.
 * Renders an interactive map with markers based on widget configuration.
 * Uses OpenLayers for map rendering and optionally Milsymbol for icons
 * when the map config provides SIDC-based icon mappings.
 */
export class DashboardMapWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardMapWidget";
    static components = {ToggleFullscreenButton};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.widgetRef = useRef("widgetRoot");
        this.mapRef = useRef("mapContainer");
        this.popupRef = useRef("popupContainer");
        this.actionService = useService("action");

        this.map = null;
        this.layerCache = new Map();
        this.markersLayer = null;
        this.popupOverlay = null;
        this.selectPointerMove = null;
        this._eventHandlers = [];

        // Measure tool state
        this._measureActive = false;
        this._radiusActive = false;

        const {state, reload} = useMapWidgetData(this.props.widget.id);
        this.dataState = state;
        this.reloadData = reload;

        // Load OpenLayers before component starts
        onWillStart(async () => {
            await loadJS("/base_geoengine/static/lib/ol-10.5.0/ol.js");
        });

        // Init map once config arrives
        useEffect(
            (mapConfig, loading) => {
                if (mapConfig && !loading && !this.map && this.mapRef.el && window.ol) {
                    this.initMap();
                }
            },
            () => [this.dataState.mapConfig, this.dataState.loading],
        );

        // Update markers when data changes (period filter, etc.)
        useEffect(
            (markers) => {
                if (this.map && markers) {
                    this.updateMarkers();
                }
            },
            () => [this.dataState.markers],
        );

        onWillDestroy(() => {
            this._cleanupMeasureTools();
            this._cleanupEventHandlers();
            if (this.selectPointerMove) {
                this.map?.removeInteraction(this.selectPointerMove);
            }
        });
    }

    get widgetTitle() {
        return this.props.widget.name || _t("Map Widget");
    }

    get markerCount() {
        return this.dataState.totalCount || 0;
    }

    /**
     * Check if the map config has icon mappings (SIDC-based icons).
     * @returns {Boolean}
     */
    get hasIconMappings() {
        const cfg = this.dataState.mapConfig;
        return cfg && cfg.iconMappings && cfg.iconMappings.length > 0;
    }

    // ─── Map initialisation ─────────────────────────────────────

    /**
     * Initialize the OpenLayers map with layers, controls, and interactions.
     */
    initMap() {
        if (!this.mapRef.el || !window.ol || this.map) {
            return;
        }

        const mapConfig = this.dataState.mapConfig;
        if (!mapConfig) {
            return;
        }

        const center = mapConfig.defaultCenter || [35, 49];
        const zoom = mapConfig.defaultZoom || 6;

        this.map = new ol.Map({
            target: this.mapRef.el,
            layers: [],
            view: new ol.View({
                center: ol.proj.fromLonLat(center),
                zoom: zoom,
            }),
            controls: ol.control.defaults.defaults().extend([
                new ol.control.ScaleLine(),
            ]),
        });

        // Initialize layers (base + overlay)
        this._initLayers(mapConfig.layers || []);

        // Add markers
        this._addMarkers();

        // No floating layer panel on dashboard — layers are configured in widget settings

        // Setup measure tools
        this._setupMeasureControl();
        this._setupRadiusControl();
        this._setupEscapeHandler();

        // Setup click popup
        this._setupPopupOverlay();

        // Setup hover interaction
        this._setupHoverInteraction();

        // Force size recalculation after brief delay (in case container was hidden)
        setTimeout(() => {
            if (this.map) {
                this.map.updateSize();
            }
        }, 100);
    }

    // ─── Layers ─────────────────────────────────────────────────

    /**
     * Initialize base and overlay tile layers from config.
     * @param {Array} layers - Layer configuration array
     */
    _initLayers(layers) {
        layers.forEach((layerConfig) => {
            const olLayer = this._createTileLayer(layerConfig);

            if (layerConfig.isBaseLayer) {
                olLayer.setVisible(layerConfig.isVisible);
                olLayer.setZIndex(0);
            } else {
                // Overlay tile layer
                olLayer.setVisible(layerConfig.isVisible !== false);
                olLayer.setZIndex(5);
            }

            olLayer.set("title", layerConfig.name);
            olLayer.set("isBaseLayer", layerConfig.isBaseLayer);
            this.layerCache.set(layerConfig.id, olLayer);
            this.map.addLayer(olLayer);
        });
    }

    /**
     * Create an OpenLayers tile layer from config.
     * @param {Object} layerConfig - Layer configuration object
     * @returns {ol.layer.Tile}
     */
    _createTileLayer(layerConfig) {
        if (!layerConfig) {
            return new ol.layer.Tile({
                source: new ol.source.OSM(),
                preload: Infinity,
            });
        }

        const {sourceType, url, opacity} = layerConfig;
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
            default:
                source = new ol.source.OSM();
        }

        return new ol.layer.Tile({
            source: source,
            opacity: opacity || 1.0,
            preload: Infinity,
        });
    }

    // ─── Markers ────────────────────────────────────────────────

    /**
     * Add markers layer with data from server.
     */
    _addMarkers() {
        const markers = this.dataState.markers || [];

        if (markers.length === 0) {
            // Empty state: center on config defaults
            const mapConfig = this.dataState.mapConfig;
            if (mapConfig) {
                const center = mapConfig.defaultCenter || [35, 49];
                const zoom = mapConfig.defaultZoom || 6;
                this.map.getView().setCenter(ol.proj.fromLonLat(center));
                this.map.getView().setZoom(zoom);
            }
            return;
        }

        const features = markers.map((marker) => this._createMarkerFeature(marker));
        const vectorSource = new ol.source.Vector({features});

        this.markersLayer = new ol.layer.Vector({
            source: vectorSource,
            zIndex: 10,
            style: (feature, resolution) => {
                return this._getIconStyle(
                    feature.get("sidc"),
                    resolution,
                    iconStyleCache,
                    1,
                );
            },
        });

        this.map.addLayer(this.markersLayer);

        // Fit view to markers
        if (features.length > 0) {
            const extent = vectorSource.getExtent();
            this.map.getView().fit(extent, {
                padding: [50, 50, 50, 50],
                maxZoom: 14,
            });
        }
    }

    /**
     * Create a marker feature from server data.
     * @param {Object} marker - Marker data with coordinates [lon, lat]
     * @returns {ol.Feature}
     */
    _createMarkerFeature(marker) {
        const coords = marker.coordinates;
        const feature = new ol.Feature({
            geometry: new ol.geom.Point(ol.proj.fromLonLat(coords)),
            markerId: marker.id,
            label: marker.label,
            sidc: marker.sidc,
            categoryId: marker.categoryId,
            categoryName: marker.categoryName,
            attributes: marker.attributes || {},
        });
        return feature;
    }

    // ─── Icon styling (resolution-scaled, cached) ───────────────

    /**
     * Get or create an OL style for a marker at a given resolution.
     *
     * When sidc is truthy and milsymbol is available, renders a
     * milsymbol icon. Otherwise returns a generic colored circle.
     *
     * @param {String|null} sidc - SIDC code or null
     * @param {Number} resolution - Map view resolution
     * @param {Map} cache - Style cache map
     * @param {Number} scaleFactor - Extra scale multiplier (1.2 for hover)
     * @returns {ol.style.Style}
     */
    _getIconStyle(sidc, resolution, cache, scaleFactor = 1) {
        // Milsymbol path
        if (sidc && typeof ms !== "undefined") {
            const scale =
                Math.max(0.5, Math.min(1, 100 / (resolution || 100))) *
                scaleFactor;
            const size = 35;
            const key = `${sidc}_${size}_${scale.toFixed(2)}`;

            if (cache.has(key)) {
                return cache.get(key);
            }
            try {
                const symbol = new ms.Symbol(sidc, {size});
                const svgDataUrl =
                    "data:image/svg+xml;charset=utf-8," +
                    encodeURIComponent(symbol.asSVG());
                const symAnchor = symbol.getAnchor();
                const symSize = symbol.getSize();
                const style = new ol.style.Style({
                    image: new ol.style.Icon({
                        src: svgDataUrl,
                        anchor: [
                            symAnchor.x / symSize.width,
                            symAnchor.y / symSize.height,
                        ],
                        scale,
                    }),
                });
                cache.set(key, style);
                return style;
            } catch {
                // Fall through to generic circle
            }
        }

        // Generic circle path
        if (scaleFactor > 1) {
            if (!defaultCircleHoverStyle) {
                defaultCircleHoverStyle = new ol.style.Style({
                    image: new ol.style.Circle({
                        radius: 10,
                        fill: new ol.style.Fill({color: "rgba(220, 53, 69, 0.7)"}),
                        stroke: new ol.style.Stroke({color: "#cc0000", width: 2.5}),
                    }),
                });
            }
            return defaultCircleHoverStyle;
        }
        if (!defaultCircleStyle) {
            defaultCircleStyle = new ol.style.Style({
                image: new ol.style.Circle({
                    radius: 8,
                    fill: new ol.style.Fill({color: "rgba(220, 53, 69, 0.6)"}),
                    stroke: new ol.style.Stroke({color: "#cc0000", width: 2}),
                }),
            });
        }
        return defaultCircleStyle;
    }

    /**
     * Update markers when data changes (e.g. dashboard period filter).
     */
    updateMarkers() {
        if (!this.map) {
            return;
        }

        // Clear caches
        iconStyleCache.clear();
        hoverStyleCache.clear();

        // Remove old markers layer
        if (this.markersLayer) {
            this.map.removeLayer(this.markersLayer);
            this.markersLayer = null;
        }

        // Clean up measure tools on data refresh
        this._cleanupMeasureTools();

        // Add new markers
        this._addMarkers();
    }

    // ─── Hover interaction ──────────────────────────────────────

    /**
     * Setup pointer-move Select interaction for hover highlight.
     */
    _setupHoverInteraction() {
        this.selectPointerMove = new ol.interaction.Select({
            condition: ol.events.condition.pointerMove,
            style: (feature, resolution) => {
                return this._getIconStyle(
                    feature.get("sidc"),
                    resolution,
                    hoverStyleCache,
                    1.2,
                );
            },
            layers: [this.markersLayer].filter(Boolean),
        });
        this.map.addInteraction(this.selectPointerMove);
    }

    // ─── Click popup ────────────────────────────────────────────

    /**
     * Setup OL Overlay for click popup, and map click handler.
     */
    _setupPopupOverlay() {
        const popupEl = this.popupRef.el;
        if (!popupEl) {
            return;
        }

        this.popupOverlay = new ol.Overlay({
            element: popupEl,
            positioning: "bottom-center",
            offset: [0, -12],
            stopEvent: true,
            autoPan: {animation: {duration: 250}},
        });
        this.map.addOverlay(this.popupOverlay);

        this.map.on("click", (evt) => {
            // Don't show popup while measuring
            if (this._measureActive || this._radiusActive) {
                return;
            }

            const feature = this.map.forEachFeatureAtPixel(
                evt.pixel,
                (f) => f,
                {layerFilter: (l) => l === this.markersLayer},
            );

            if (feature) {
                this._showPopup(feature, evt.coordinate);
            } else {
                this._hidePopup();
            }
        });
    }

    /**
     * Show popup for a clicked marker feature.
     * @param {ol.Feature} feature - Clicked feature
     * @param {Array} coordinate - Map coordinate [x, y]
     */
    _showPopup(feature, coordinate) {
        const popupEl = this.popupRef.el;
        if (!popupEl) {
            return;
        }

        const label = feature.get("label") || "";
        const categoryName = feature.get("categoryName") || "";
        const attributes = feature.get("attributes") || {};
        const fieldLabels = this.dataState.displayFieldLabels || {};

        // Build popup HTML
        let html = "";

        // Close button
        html += '<button class="mystic-map-popup-close" onclick="this.parentElement.style.display=\'none\'">&times;</button>';

        // Title
        if (label) {
            html += `<div class="mystic-map-popup-title">${this._escapeHtml(label)}</div>`;
        }

        // Category
        if (categoryName) {
            html += `<div style="color:#6c757d;margin-bottom:4px;font-size:0.75rem">${this._escapeHtml(categoryName)}</div>`;
        }

        // Attributes table
        const fieldNames = Object.keys(fieldLabels);
        if (fieldNames.length > 0) {
            html += "<table>";
            for (const fname of fieldNames) {
                const val = attributes[fname];
                if (val === null || val === undefined || val === false) {
                    continue;
                }
                const displayLabel = fieldLabels[fname] || fname;
                html += `<tr><td>${this._escapeHtml(displayLabel)}</td><td>${this._escapeHtml(String(val))}</td></tr>`;
            }
            html += "</table>";
        }

        popupEl.innerHTML = html;
        popupEl.style.display = "block";
        this.popupOverlay.setPosition(coordinate);
    }

    /**
     * Hide the click popup.
     */
    _hidePopup() {
        const popupEl = this.popupRef.el;
        if (popupEl) {
            popupEl.style.display = "none";
        }
        if (this.popupOverlay) {
            this.popupOverlay.setPosition(undefined);
        }
    }

    /**
     * Escape HTML entities.
     * @param {String} str - Input string
     * @returns {String}
     */
    _escapeHtml(str) {
        const div = document.createElement("div");
        div.textContent = str;
        return div.innerHTML;
    }

    // ─── Measure tools ──────────────────────────────────────────

    /**
     * Create a DOM-based OL control button.
     * @param {String} innerHTML - Button inner HTML (SVG or icon)
     * @param {String} className - CSS class for the control wrapper
     * @returns {Object} {element, button}
     */
    _createHtmlControl(innerHTML, className) {
        const button = document.createElement("button");
        button.innerHTML = innerHTML;
        const element = document.createElement("div");
        element.className = className;
        element.appendChild(button);
        return {element, button};
    }

    /**
     * Setup the distance measure control button.
     */
    _setupMeasureControl() {
        const rulerSvg =
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-871 1129 256 256" width="15" height="15" fill="currentColor">' +
            '<path d="M-871,1185.5l199.2,199.7l56.8-56.7l-199.2-199.7L-871,1185.5z M-627,1328.5l-36.3,36.3l-187.3-187.7l36.4-36.2l25.4,25.4' +
            "l-11.2,11.2l6,6l11.2-11.2l12,12l-17.2,17.2l6,6l17.2-17.2l12,12l-11.2,11.2l6,6l11.2-11.2l12,12l-17.2,17.2l6,6l17.2-17.2l12,12" +
            "l-11.2,11.2l6,6l11.2-11.2l12,12l-17.2,17.2l6,6l17.2-17.2l12,12l-11.2,11.2l6,6l11.2-11.2l12,12l-17.2,17.2l6,6l17.2-17.2l12,12" +
            "l-11.2,11.2l6,6l11.2-11.2L-627,1328.5z M-820.3,1165.2c3.1,3,3.2,8,0.2,11.2c-3,3.1-8,3.2-11.2,0.2c-3.1-3-3.2-8-0.2-11.2" +
            'C-828.5,1162.3-823.5,1162.2-820.3,1165.2z"/>' +
            "</svg>";

        const {element, button} = this._createHtmlControl(
            rulerSvg,
            "mystic-map-measure-control ol-unselectable ol-control",
        );
        button.title = "Measure distance";
        button.addEventListener("click", () => {
            if (this._measureActive) {
                this._removeMeasureInteraction();
                button.classList.remove("selected-control");
            } else {
                this._removeRadiusInteraction();
                this._addMeasureInteraction();
                this.mapRef.el
                    .querySelectorAll(".selected-control")
                    .forEach((el) => el.classList.remove("selected-control"));
                button.classList.add("selected-control");
            }
        });
        this._measureButton = button;
        this.map.addControl(new ol.control.Control({element}));
    }

    /**
     * Add line-measure draw interaction.
     */
    _addMeasureInteraction() {
        this._removeMeasureInteraction();
        this._hidePopup();

        const drawStyle = new ol.style.Style({
            stroke: new ol.style.Stroke({
                color: "rgba(0,0,0,0.5)",
                lineDash: [10, 10],
                width: 2,
            }),
            image: new ol.style.Circle({
                radius: 5,
                stroke: new ol.style.Stroke({color: "rgba(0,0,0,0.7)"}),
                fill: new ol.style.Fill({color: "rgba(255,255,255,0.2)"}),
            }),
        });

        this._measureSource = new ol.source.Vector();
        this._measureLayer = new ol.layer.Vector({
            source: this._measureSource,
            style: new ol.style.Style({
                fill: new ol.style.Fill({color: "rgba(255,255,255,0.2)"}),
                stroke: drawStyle.getStroke(),
                image: drawStyle.getImage(),
            }),
        });
        this.map.addLayer(this._measureLayer);

        this._measureDraw = new ol.interaction.Draw({
            source: this._measureSource,
            type: "LineString",
            style: drawStyle,
        });
        this.map.addInteraction(this._measureDraw);
        this._createMeasureTooltip();
        this._createHelpTooltip();

        // Cursor help hint
        this._onMeasurePointerMove = (evt) => {
            if (evt.dragging) {
                return;
            }
            this._helpTooltipEl.innerHTML = this._measureSketch
                ? "Click to add point, double-click to finish"
                : "Click to start measuring";
            this._helpTooltip.setPosition(evt.coordinate);
            this._helpTooltipEl.classList.remove("mystic-map-measure-help-hidden");
        };
        this.map.on("pointermove", this._onMeasurePointerMove);

        this._onMeasureMouseOut = () => {
            this._helpTooltipEl.classList.add("mystic-map-measure-help-hidden");
        };
        this.map.getViewport().addEventListener("mouseout", this._onMeasureMouseOut);

        let geomListener = null;
        this._measureDraw.on("drawstart", (evt) => {
            this._measureSketch = evt.feature;
            geomListener = this._measureSketch
                .getGeometry()
                .on("change", (e) => {
                    const geom = e.target;
                    this._measureTooltipEl.innerHTML = this._formatLength(geom);
                    this._measureTooltip.setPosition(geom.getLastCoordinate());
                });
        });

        this._measureDraw.on("drawend", (evt) => {
            const coords = evt.feature.getGeometry().getCoordinates();
            if (coords.length < 2) {
                this._measureSource.removeFeature(evt.feature);
                if (geomListener) {
                    ol.Observable.unByKey(geomListener);
                }
                return;
            }
            this._measureTooltipEl.className =
                "mystic-map-measure-tooltip mystic-map-measure-tooltip-static";
            this._measureTooltip.setOffset([0, -7]);
            this._measureSketch = null;
            this._measureTooltipEl = null;
            this._createMeasureTooltip();
            ol.Observable.unByKey(geomListener);
        });

        this._measureActive = true;
    }

    /**
     * Remove measure interaction and cleanup.
     */
    _removeMeasureInteraction() {
        if (this._measureDraw) {
            this.map.removeInteraction(this._measureDraw);
            this._measureDraw = undefined;
        }
        if (this._measureLayer) {
            this.map.removeLayer(this._measureLayer);
            this._measureLayer = undefined;
        }
        if (this._onMeasurePointerMove) {
            this.map.un("pointermove", this._onMeasurePointerMove);
            this._onMeasurePointerMove = null;
        }
        if (this._onMeasureMouseOut) {
            this.map
                .getViewport()
                .removeEventListener("mouseout", this._onMeasureMouseOut);
            this._onMeasureMouseOut = null;
        }
        this._measureSource = undefined;
        this._measureSketch = null;
        this._measureActive = false;

        this._removeTooltipOverlays();

        this._measureTooltip = undefined;
        this._measureTooltipEl = null;
        this._helpTooltip = undefined;
        this._helpTooltipEl = null;
    }

    /**
     * Create a measure distance tooltip overlay.
     */
    _createMeasureTooltip() {
        this._measureTooltipEl = document.createElement("div");
        this._measureTooltipEl.className =
            "mystic-map-measure-tooltip mystic-map-measure-tooltip-active";
        this._measureTooltip = new ol.Overlay({
            element: this._measureTooltipEl,
            offset: [0, -15],
            positioning: "bottom-center",
            stopEvent: false,
            insertFirst: false,
        });
        this.map.addOverlay(this._measureTooltip);
    }

    /**
     * Create a help tooltip overlay.
     */
    _createHelpTooltip() {
        this._helpTooltipEl = document.createElement("div");
        this._helpTooltipEl.className =
            "mystic-map-measure-help mystic-map-measure-help-hidden";
        this._helpTooltip = new ol.Overlay({
            element: this._helpTooltipEl,
            offset: [15, 0],
            positioning: "center-left",
        });
        this.map.addOverlay(this._helpTooltip);
    }

    // ─── Radius tool ────────────────────────────────────────────

    /**
     * Setup the radius measure control button.
     */
    _setupRadiusControl() {
        const radiusSvg =
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.3">' +
            '<circle cx="8" cy="8" r="6.5"/>' +
            '<line x1="8" y1="8" x2="14.5" y2="8"/>' +
            '<circle cx="8" cy="8" r="1" fill="currentColor" stroke="none"/>' +
            "</svg>";

        const {element, button} = this._createHtmlControl(
            radiusSvg,
            "mystic-map-radius-control ol-unselectable ol-control",
        );
        button.title = "Measure radius";
        button.addEventListener("click", () => {
            if (this._radiusActive) {
                this._removeRadiusInteraction();
                button.classList.remove("selected-control");
            } else {
                this._removeMeasureInteraction();
                this._addRadiusInteraction();
                this.mapRef.el
                    .querySelectorAll(".selected-control")
                    .forEach((el) => el.classList.remove("selected-control"));
                button.classList.add("selected-control");
            }
        });
        this._radiusButton = button;
        this.map.addControl(new ol.control.Control({element}));
    }

    /**
     * Add circle-draw radius interaction.
     */
    _addRadiusInteraction() {
        this._removeRadiusInteraction();
        this._hidePopup();

        const drawStyle = new ol.style.Style({
            stroke: new ol.style.Stroke({
                color: "rgba(0,0,0,0.5)",
                lineDash: [10, 10],
                width: 2,
            }),
            fill: new ol.style.Fill({color: "rgba(255,255,255,0.15)"}),
            image: new ol.style.Circle({
                radius: 5,
                stroke: new ol.style.Stroke({color: "rgba(0,0,0,0.7)"}),
                fill: new ol.style.Fill({color: "rgba(255,255,255,0.2)"}),
            }),
        });

        this._radiusSource = new ol.source.Vector();
        this._radiusLayer = new ol.layer.Vector({
            source: this._radiusSource,
            style: drawStyle,
        });
        this.map.addLayer(this._radiusLayer);

        this._radiusDraw = new ol.interaction.Draw({
            source: this._radiusSource,
            type: "Circle",
            style: drawStyle,
        });
        this.map.addInteraction(this._radiusDraw);
        this._createRadiusTooltip();
        this._createRadiusHelpTooltip();

        this._onRadiusPointerMove = (evt) => {
            if (evt.dragging) {
                return;
            }
            this._radiusHelpEl.innerHTML = this._radiusSketch
                ? "Drag to set radius, release to finish"
                : "Click to set center";
            this._radiusHelp.setPosition(evt.coordinate);
            this._radiusHelpEl.classList.remove("mystic-map-measure-help-hidden");
        };
        this.map.on("pointermove", this._onRadiusPointerMove);

        this._onRadiusMouseOut = () => {
            this._radiusHelpEl.classList.add("mystic-map-measure-help-hidden");
        };
        this.map.getViewport().addEventListener("mouseout", this._onRadiusMouseOut);

        let geomListener = null;
        this._radiusDraw.on("drawstart", (evt) => {
            this._radiusSketch = evt.feature;
            geomListener = this._radiusSketch
                .getGeometry()
                .on("change", (e) => {
                    const geom = e.target;
                    const center = geom.getCenter();
                    const edge = [center[0] + geom.getRadius(), center[1]];
                    const radiusLine = new ol.geom.LineString([center, edge]);
                    const dist = ol.sphere.getLength(radiusLine);
                    this._radiusTooltipEl.innerHTML =
                        `r = ${this._formatDistance(dist)}`;
                    this._radiusTooltip.setPosition(edge);
                });
        });

        this._radiusDraw.on("drawend", (evt) => {
            const circleGeom = evt.feature.getGeometry();
            const center = circleGeom.getCenter();
            const radius = circleGeom.getRadius();

            // Convert circle to polygon for persistent display
            const poly = ol.geom.Polygon.fromCircle(circleGeom, 64);
            evt.feature.setGeometry(poly);

            // Add radius line + center dot
            const edge = [center[0] + radius, center[1]];
            this._radiusSource.addFeature(
                new ol.Feature({
                    geometry: new ol.geom.LineString([center, edge]),
                }),
            );
            this._radiusSource.addFeature(
                new ol.Feature({
                    geometry: new ol.geom.Point(center),
                }),
            );

            this._radiusTooltipEl.className =
                "mystic-map-measure-tooltip mystic-map-measure-tooltip-static";
            this._radiusTooltip.setOffset([0, -7]);
            this._radiusSketch = null;
            this._radiusTooltipEl = null;
            this._createRadiusTooltip();
            ol.Observable.unByKey(geomListener);
        });

        this._radiusActive = true;
    }

    /**
     * Remove radius interaction and cleanup.
     */
    _removeRadiusInteraction() {
        if (this._radiusDraw) {
            this.map.removeInteraction(this._radiusDraw);
            this._radiusDraw = undefined;
        }
        if (this._radiusLayer) {
            this.map.removeLayer(this._radiusLayer);
            this._radiusLayer = undefined;
        }
        if (this._onRadiusPointerMove) {
            this.map.un("pointermove", this._onRadiusPointerMove);
            this._onRadiusPointerMove = null;
        }
        if (this._onRadiusMouseOut) {
            this.map
                .getViewport()
                .removeEventListener("mouseout", this._onRadiusMouseOut);
            this._onRadiusMouseOut = null;
        }
        this._radiusSource = undefined;
        this._radiusSketch = null;
        this._radiusActive = false;

        this._removeTooltipOverlays();

        this._radiusTooltip = undefined;
        this._radiusTooltipEl = null;
        this._radiusHelp = undefined;
        this._radiusHelpEl = null;
    }

    /**
     * Create a radius tooltip overlay.
     */
    _createRadiusTooltip() {
        this._radiusTooltipEl = document.createElement("div");
        this._radiusTooltipEl.className =
            "mystic-map-measure-tooltip mystic-map-measure-tooltip-active";
        this._radiusTooltip = new ol.Overlay({
            element: this._radiusTooltipEl,
            offset: [0, -15],
            positioning: "bottom-center",
            stopEvent: false,
            insertFirst: false,
        });
        this.map.addOverlay(this._radiusTooltip);
    }

    /**
     * Create a radius help tooltip overlay.
     */
    _createRadiusHelpTooltip() {
        this._radiusHelpEl = document.createElement("div");
        this._radiusHelpEl.className =
            "mystic-map-measure-help mystic-map-measure-help-hidden";
        this._radiusHelp = new ol.Overlay({
            element: this._radiusHelpEl,
            offset: [15, 0],
            positioning: "center-left",
        });
        this.map.addOverlay(this._radiusHelp);
    }

    // ─── Shared helpers ─────────────────────────────────────────

    /**
     * Remove all measure/help tooltip overlays from the map.
     */
    _removeTooltipOverlays() {
        if (!this.map) {
            return;
        }
        const overlays = this.map.getOverlays().getArray().slice();
        for (const ov of overlays) {
            const el = ov.getElement();
            if (
                el &&
                (el.classList.contains("mystic-map-measure-tooltip") ||
                    el.classList.contains("mystic-map-measure-help"))
            ) {
                this.map.removeOverlay(ov);
            }
        }
    }

    /**
     * Setup Escape key handler to cancel active measure tools.
     */
    _setupEscapeHandler() {
        const onEscape = (e) => {
            if (e.key === "Escape") {
                if (this._measureActive) {
                    this._removeMeasureInteraction();
                    if (this._measureButton) {
                        this._measureButton.classList.remove("selected-control");
                    }
                }
                if (this._radiusActive) {
                    this._removeRadiusInteraction();
                    if (this._radiusButton) {
                        this._radiusButton.classList.remove("selected-control");
                    }
                }
            }
        };
        document.addEventListener("keydown", onEscape);
        this._eventHandlers.push(["keydown", onEscape]);
    }

    /**
     * Format a line geometry length as human-readable string.
     * @param {ol.geom.LineString} line - Line geometry
     * @returns {String}
     */
    _formatLength(line) {
        const length = ol.sphere.getLength(line);
        return this._formatDistance(length);
    }

    /**
     * Format a distance in meters as human-readable string.
     * @param {Number} meters - Distance in meters
     * @returns {String}
     */
    _formatDistance(meters) {
        if (meters > 1000) {
            return `${(meters / 1000).toFixed(2)} km`;
        }
        return `${meters.toFixed(0)} m`;
    }

    /**
     * Cleanup all measure/radius interactions.
     */
    _cleanupMeasureTools() {
        this._removeMeasureInteraction();
        this._removeRadiusInteraction();
    }

    /**
     * Cleanup registered event handlers.
     */
    _cleanupEventHandlers() {
        for (const [evt, fn] of this._eventHandlers) {
            document.removeEventListener(evt, fn);
        }
        this._eventHandlers = [];
    }

    // ─── Actions ────────────────────────────────────────────────

    /**
     * Open widget configuration form.
     */
    async onConfigClick() {
        await this.actionService.doAction(
            {
                type: "ir.actions.act_window",
                name: this.props.widget.name || _t("Configure Map Widget"),
                res_model: "mystic.dashboard.widget.map",
                res_id: this.props.widget.id,
                views: [[false, "form"]],
                view_mode: "form",
                target: "new",
            },
            {
                onClose: () => {
                    location.reload();
                },
            },
        );
    }
}
