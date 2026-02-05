/** @odoo-module **/
/* global ol ms */

import {Component, onMounted, onPatched, onWillStart, useRef, useState} from "@odoo/owl";
import {loadJS} from "@web/core/assets";
import {_t} from "@web/core/l10n/translation";
import {useService} from "@web/core/utils/hooks";

import {useMapWidgetData} from "./hooks/use_map_widget_data";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";

/**
 * Dashboard Map Widget component.
 * Renders an interactive map with markers based on widget configuration.
 * Uses OpenLayers for map rendering and Milsymbol for military symbols.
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
        this.actionService = useService("action");

        // Map state
        this.map = null;
        this.layerCache = new Map();
        this.markersLayer = null;

        // Fetch data using hook
        const {state, reload} = useMapWidgetData(this.props.widget.id);
        this.dataState = state;
        this.reloadData = reload;

        // Local UI state
        this.state = useState({
            mapReady: false,
        });

        // Load OpenLayers before component starts
        onWillStart(async () => {
            await loadJS("/base_geoengine/static/lib/ol-10.5.0/ol.js");
        });

        onMounted(() => {
            // If data is already loaded, init map
            if (this.dataState.mapConfig && !this.dataState.loading && window.ol) {
                this.initMap();
            }
        });

        onPatched(() => {
            // Initialize map if data just loaded and map not ready
            if (!this.state.mapReady && this.dataState.mapConfig && !this.dataState.loading && window.ol) {
                this.initMap();
            }
            // Update markers if map is ready and data changed
            else if (this.state.mapReady && !this.dataState.loading) {
                this.updateMarkers();
            }
            // Update map size after DOM changes
            if (this.map) {
                setTimeout(() => this.map.updateSize(), 0);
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
     * Initialize the OpenLayers map.
     */
    initMap() {
        if (!this.mapRef.el || !window.ol || this.map) {
            return;
        }

        const mapConfig = this.dataState.mapConfig;
        if (!mapConfig) return;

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

        // Initialize base layers
        this.initBaseLayers(mapConfig.layers || []);

        // Add markers
        this.addMarkers();

        this.state.mapReady = true;

        // Force size recalculation after brief delay (in case container was hidden)
        setTimeout(() => {
            if (this.map) {
                this.map.updateSize();
            }
        }, 100);
    }

    /**
     * Initialize base layers from config.
     * @param {Array} layers - Layer configuration array
     */
    initBaseLayers(layers) {
        layers.forEach((layerConfig) => {
            if (layerConfig.isBaseLayer) {
                const olLayer = this.createLayer(layerConfig);
                olLayer.setVisible(layerConfig.isVisible);
                olLayer.setZIndex(0);

                this.layerCache.set(layerConfig.id, olLayer);
                this.map.addLayer(olLayer);
            }
        });
    }

    /**
     * Create an OpenLayers layer from config.
     * @param {Object} layerConfig - Layer configuration object
     * @returns {ol.layer.Tile} OpenLayers tile layer
     */
    createLayer(layerConfig) {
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

    /**
     * Add markers layer with data from server.
     */
    addMarkers() {
        const markers = this.dataState.markers || [];
        if (markers.length === 0) return;

        const features = markers.map((marker) => this.createMarkerFeature(marker));

        const vectorSource = new ol.source.Vector({features});

        this.markersLayer = new ol.layer.Vector({
            source: vectorSource,
            zIndex: 10,
        });

        this.map.addLayer(this.markersLayer);

        // Fit view to markers if there are any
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
     * @returns {ol.Feature} OpenLayers feature
     */
    createMarkerFeature(marker) {
        const coords = marker.coordinates;
        const feature = new ol.Feature({
            geometry: new ol.geom.Point(ol.proj.fromLonLat(coords)),
            id: marker.id,
            label: marker.label,
            sidc: marker.sidc,
            targetTypeId: marker.targetTypeId,
            targetTypeName: marker.targetTypeName,
        });

        // Create style with Milsymbol if available
        const style = this.createMilsymbolStyle(marker.sidc);
        feature.setStyle(style);

        return feature;
    }

    /**
     * Create OpenLayers style from SIDC using Milsymbol.
     * @param {String} sidc - Symbol identification code
     * @param {Number} size - Symbol size in pixels
     * @returns {ol.style.Style} OpenLayers style
     */
    createMilsymbolStyle(sidc, size = 30) {
        // Check if Milsymbol is available
        if (typeof ms !== "undefined" && sidc) {
            try {
                const symbol = new ms.Symbol(sidc, {size: size});
                const svgString = symbol.asSVG();
                const anchor = symbol.getAnchor();
                const symbolSize = symbol.getSize();

                const svgDataUrl = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgString);

                return new ol.style.Style({
                    image: new ol.style.Icon({
                        src: svgDataUrl,
                        anchor: [anchor.x / symbolSize.width, anchor.y / symbolSize.height],
                        scale: 1,
                    }),
                });
            } catch (e) {
                console.warn("Milsymbol render failed:", e);
            }
        }

        // Fallback circle style
        return new ol.style.Style({
            image: new ol.style.Circle({
                radius: 8,
                fill: new ol.style.Fill({color: "rgba(255, 0, 0, 0.6)"}),
                stroke: new ol.style.Stroke({color: "#cc0000", width: 2}),
            }),
        });
    }

    /**
     * Update markers when data changes.
     */
    updateMarkers() {
        if (!this.map) return;

        // Remove old markers layer
        if (this.markersLayer) {
            this.map.removeLayer(this.markersLayer);
            this.markersLayer = null;
        }

        // Add new markers
        this.addMarkers();
    }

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
            }
        );
    }
}
