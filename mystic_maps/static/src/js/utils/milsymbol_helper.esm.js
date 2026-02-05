/** @odoo-module */

/**
 * Helper class for generating military symbols using Milsymbol library.
 * Converts SIDC codes to images and OpenLayers styles.
 */
export class MilsymbolHelper {
    constructor() {
        this.styleCache = new Map();
    }

    /**
     * Check if Milsymbol library is available.
     * @returns {Boolean} True if Milsymbol is available
     */
    static isAvailable() {
        return typeof window.ms !== "undefined";
    }

    /**
     * Generate a data URI from SIDC code (SVG for crisp vector rendering).
     * @param {String} sidc - 20-character SIDC code
     * @param {Object} options - Rendering options
     * @returns {String} Data URI
     */
    getDataUri(sidc, options = {}) {
        if (!MilsymbolHelper.isAvailable()) {
            console.warn("Milsymbol library not loaded");
            return null;
        }

        try {
            const symbol = new window.ms.Symbol(sidc, {
                size: options.size || 35,
                ...options,
            });
            // Use SVG for crisp vector rendering
            const svgString = symbol.asSVG();
            return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgString);
        } catch (e) {
            console.error("Failed to generate symbol:", e);
            return null;
        }
    }

    /**
     * Generate an OpenLayers style from SIDC code (SVG for crisp vector rendering).
     * @param {String} sidc - 20-character SIDC code
     * @param {Object} options - Rendering options
     * @returns {ol.style.Style|null}
     */
    getOlStyle(sidc, options = {}) {
        if (!MilsymbolHelper.isAvailable() || !window.ol) {
            return null;
        }

        const cacheKey = `${sidc}_${JSON.stringify(options)}`;

        if (this.styleCache.has(cacheKey)) {
            return this.styleCache.get(cacheKey);
        }

        try {
            const symbol = new window.ms.Symbol(sidc, {
                size: options.size || 35,
                ...options,
            });

            const svgString = symbol.asSVG();
            const svgDataUrl = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgString);
            const anchor = symbol.getAnchor();
            const symbolSize = symbol.getSize();

            const style = new window.ol.style.Style({
                image: new window.ol.style.Icon({
                    src: svgDataUrl,
                    anchor: [anchor.x / symbolSize.width, anchor.y / symbolSize.height],
                    scale: 1,
                }),
            });

            this.styleCache.set(cacheKey, style);
            return style;
        } catch (e) {
            console.error("Failed to create OL style:", e);
            return null;
        }
    }

    /**
     * Get symbol info (dimensions, anchor point).
     * @param {String} sidc - 20-character SIDC code
     * @param {Object} options - Rendering options
     * @returns {Object|null}
     */
    getSymbolInfo(sidc, options = {}) {
        if (!MilsymbolHelper.isAvailable()) {
            return null;
        }

        try {
            const symbol = new window.ms.Symbol(sidc, {
                size: options.size || 35,
                ...options,
            });

            return {
                width: symbol.getSize().width,
                height: symbol.getSize().height,
                anchor: symbol.getAnchor(),
                octagonAnchor: symbol.getOctagonAnchor(),
            };
        } catch (e) {
            console.error("Failed to get symbol info:", e);
            return null;
        }
    }

    /**
     * Clear the style cache.
     */
    clearCache() {
        this.styleCache.clear();
    }
}

// Singleton instance
export const milsymbolHelper = new MilsymbolHelper();
