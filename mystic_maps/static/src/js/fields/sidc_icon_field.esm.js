/** @odoo-module */

import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

import { MilsymbolHelper } from "../utils/milsymbol_helper.esm";

/**
 * MIL-STD-2525D affiliation colors by standard identity digits (pos 3-4).
 *
 * Pending/Unknown = yellow, Friend = blue, Neutral = green, Hostile = red.
 */
const AFFILIATION_COLORS = {
    // Pending
    "01": "#E5C000",
    // Unknown
    "02": "#E5C000",
    // Friend
    "03": "#006B8D",
    // Assumed Friend
    "04": "#006B8D",
    // Neutral
    "05": "#00A000",
    // Hostile
    "06": "#C80000",
};

/**
 * Build a tiny SVG data-URI showing a line or polygon glyph
 * coloured by SIDC affiliation. Used when milsymbol cannot render
 * non-point geometry types.
 *
 * @param {String} geometryType "line" | "polygon"
 * @param {String} color hex colour
 * @returns {String} data URI
 */
function geometryBadgeSvg(geometryType, color) {
    let shape = null;
    if (geometryType === "line") {
        shape =
            `<polyline points="4,22 12,8 20,20 28,6" ` +
            `fill="none" stroke="${color}" stroke-width="2.5" ` +
            `stroke-linecap="round" stroke-linejoin="round"/>`;
    } else {
        shape =
            `<polygon points="6,22 10,6 22,4 28,16 20,26" ` +
            `fill="${color}" fill-opacity="0.25" ` +
            `stroke="${color}" stroke-width="2"/>`;
    }
    const svg =
        `<svg xmlns="http://www.w3.org/2000/svg" ` +
        `width="32" height="28" viewBox="0 0 32 28">${shape}</svg>`;
    return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
}

export class SidcIconField extends Component {
    static template = "mystic_maps.SidcIconField";
    static props = {
        ...standardFieldProps,
    };

    setup() {
        this.helper = new MilsymbolHelper();
    }

    /**
     * @returns {String|null} SVG data URI for the SIDC icon
     */
    get iconSrc() {
        const sidc = this.props.record.data[this.props.name];
        if (!sidc || sidc.length !== 20) {
            return null;
        }

        const geomType = this.props.record.data.geometry_type;
        if (geomType && geomType !== "point") {
            const color =
                AFFILIATION_COLORS[sidc.substring(2, 4)] || "#808080";
            return geometryBadgeSvg(geomType, color);
        }

        if (!MilsymbolHelper.isAvailable()) {
            return null;
        }
        return this.helper.getDataUri(sidc, { size: 30 });
    }
}

export const sidcIconField = {
    component: SidcIconField,
    supportedTypes: ["char"],
    fieldDependencies: [{ name: "geometry_type", type: "selection" }],
};

registry.category("fields").add("sidc_icon", sidcIconField);
