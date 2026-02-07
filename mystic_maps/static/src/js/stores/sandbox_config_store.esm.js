/** @odoo-module */

import { reactive } from "@odoo/owl";

/**
 * Reactive store for sandbox configuration state.
 * Changes trigger automatic UI updates in subscribed components.
 */
class SandboxConfigStore {
    constructor() {
        this.config = null;
        this.layers = [];
        this.activeLayerIndex = 0;
        // "latlon" or "mgrs"
        this.coordFormat = "latlon";
    }

    /**
     * Initialize store with configuration from server.
     * @param {Object} config - Configuration data
     */
    setConfig(config) {
        this.config = config;
        this.layers = config.layers || [];
        // Find first visible layer
        const visibleIdx = this.layers.findIndex(l => l.isVisible);
        this.activeLayerIndex = visibleIdx >= 0 ? visibleIdx : 0;
    }

    /**
     * Set the active (visible) base layer by index.
     * Only one base layer can be visible at a time.
     * @param {Number} index - Layer index
     */
    setActiveLayer(index) {
        this.layers = this.layers.map((layer, i) => ({
            ...layer,
            isVisible: layer.isBaseLayer ? i === index : layer.isVisible,
        }));
        this.activeLayerIndex = index;
    }

    /**
     * Update a layer's opacity.
     * @param {Number} index - Layer index
     * @param {Number} opacity - New opacity (0-1)
     */
    setLayerOpacity(index, opacity) {
        if (this.layers[index]) {
            this.layers[index] = {
                ...this.layers[index],
                opacity: opacity,
            };
        }
    }

    /**
     * Get the currently active (visible) base layer.
     * @returns {Object|null}
     */
    getActiveLayer() {
        return this.layers[this.activeLayerIndex] || null;
    }

    /**
     * Get all base layers.
     * @returns {Array}
     */
    getBaseLayers() {
        return this.layers.filter(l => l.isBaseLayer);
    }

    /**
     * Get configuration for map initialization.
     * @returns {Object}
     */
    getMapConfig() {
        return {
            center: this.config?.defaultCenter || [35, 49],
            zoom: this.config?.defaultZoom || 6,
            activeLayer: this.getActiveLayer(),
        };
    }

    /**
     * Get all icon mappings.
     * @returns {Array}
     */
    getIconMappings() {
        return this.config?.iconMappings || [];
    }

    /**
     * Update or add an icon mapping.
     * @param {Object} mapping - Mapping data
     */
    updateIconMapping(mapping) {
        if (!this.config) return;

        if (!this.config.iconMappings) {
            this.config.iconMappings = [];
        }

        const idx = this.config.iconMappings.findIndex(m => m.id === mapping.id);
        if (idx >= 0) {
            this.config.iconMappings[idx] = mapping;
        } else {
            // New mapping - assign temp ID
            mapping.id = mapping.id || `temp_${Date.now()}`;
            this.config.iconMappings.push(mapping);
        }

        // Trigger reactive update
        this.config = { ...this.config };
    }

    /**
     * Remove an icon mapping.
     * @param {String|Number} mappingId - Mapping ID to remove
     */
    removeIconMapping(mappingId) {
        if (!this.config?.iconMappings) return;

        this.config.iconMappings = this.config.iconMappings.filter(m => m.id !== mappingId);
        this.config = { ...this.config };
    }

    /**
     * Get all polygon styles.
     * @returns {Array}
     */
    getPolygonStyles() {
        return this.config?.polygonStyles || [];
    }

    /**
     * Update or add a polygon style.
     * @param {Object} style - Style data
     */
    updatePolygonStyle(style) {
        if (!this.config) {
            return;
        }

        if (!this.config.polygonStyles) {
            this.config.polygonStyles = [];
        }

        const idx = this.config.polygonStyles.findIndex((s) => s.id === style.id);
        if (idx >= 0) {
            this.config.polygonStyles[idx] = style;
        } else {
            style.id = style.id || `temp_${Date.now()}`;
            this.config.polygonStyles.push(style);
        }

        this.config = { ...this.config };
    }

    /**
     * Remove a polygon style.
     * @param {String|Number} styleId - Style ID to remove
     */
    removePolygonStyle(styleId) {
        if (!this.config?.polygonStyles) {
            return;
        }

        this.config.polygonStyles = this.config.polygonStyles.filter(
            (s) => s.id !== styleId
        );
        this.config = { ...this.config };
    }

    /**
     * Set coordinate display format.
     * @param {String} format - "latlon" or "mgrs"
     */
    setCoordFormat(format) {
        this.coordFormat = format;
    }
}

export const sandboxConfigStore = reactive(new SandboxConfigStore());
