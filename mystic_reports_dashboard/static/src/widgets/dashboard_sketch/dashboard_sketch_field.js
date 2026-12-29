/** @odoo-module **/

import {Component} from "@odoo/owl";
import {DASHBOARD_PLACEHOLDER} from "./dashboard_image_field";
import {registry} from "@web/core/registry";
import {standardFieldProps} from "@web/views/fields/standard_field_props";

// Rows drawn: a long dashboard's outline is its top, not a sliver, and a
// short one is not stretched into a few tall bands
const MAX_ROWS = 18;
const MIN_ROWS = 8;
// Room between a box's edge and what is drawn in it, in columns and rows
const PAD_X = 0.3;
const PAD_Y = 0.5;

/**
 * A small deterministic random sequence, so a widget is drawn the same way
 * on every load.
 *
 * @param {Number} seed
 * @returns {Function} () => number in [0, 1)
 */
function random(seed) {
    let t = seed >>> 0;
    return () => {
        t += 0x6d2b79f5;
        let r = Math.imul(t ^ (t >>> 15), 1 | t);
        r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
        return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
    };
}

/**
 * What to draw inside a box, as a sketch of the widget's kind.
 *
 * @param {Object} p placement with its kind
 * @returns {Object} the shapes, in grid units
 */
function decorate(p) {
    const rand = random(p.item_id);
    const left = p.x + PAD_X;
    const top = p.y + PAD_Y;
    const width = p.w - 2 * PAD_X;
    const height = p.h - 2 * PAD_Y;
    const bottom = top + height;

    if (p.kind === "bar") {
        const count = 4 + Math.floor(rand() * 4);
        const pitch = width / count;
        const bars = [];
        for (let i = 0; i < count; i++) {
            const h = height * (0.3 + 0.7 * rand());
            bars.push({x: left + i * pitch + pitch * 0.15, y: bottom - h, w: pitch * 0.7, h});
        }
        return {bars};
    }
    if (p.kind === "line") {
        const count = 5 + Math.floor(rand() * 4);
        const points = [];
        for (let i = 0; i < count; i++) {
            const x = left + (width * i) / (count - 1);
            const y = bottom - height * (0.15 + 0.7 * rand());
            points.push(`${x.toFixed(2)},${y.toFixed(2)}`);
        }
        return {points: points.join(" ")};
    }
    if (p.kind === "table") {
        const rows = [];
        for (let y = top + 1.1; y < bottom - 0.2; y += 0.9) {
            rows.push(y);
        }
        return {header: {x: left, y: top, w: width, h: 0.6}, rows, left, width};
    }
    if (p.kind === "number") {
        // The figure, and the line under it
        return {
            figure: {x: left, y: top + height * 0.2, w: width * 0.6, h: height * 0.4},
            lines: [{x: left, y: top + height * 0.75, w: width * 0.8}],
        };
    }
    // Text: a line or two
    const lines = [{x: left, y: top + height * 0.3, w: width * 0.7}];
    if (height > 1.5) {
        lines.push({x: left, y: top + height * 0.65, w: width * 0.45});
    }
    return {lines};
}

/**
 * A dashboard's layout as an outline: one box per widget, with a sketch of
 * its kind inside. Drawn from the layout alone, so it costs no data and
 * shows the same to everyone. Not to scale: the rows drawn are stretched to
 * the box, so the arrangement is what shows, not the proportions.
 */
export class DashboardSketchField extends Component {
    static template = "mystic_reports_dashboard.DashboardSketchField";
    static props = {...standardFieldProps};

    setup() {
        this.placeholder = DASHBOARD_PLACEHOLDER;
    }

    get sketch() {
        const value = this.props.record.data[this.props.name] || {};
        const placements = value.placements || [];
        const rows = Math.min(
            MAX_ROWS,
            Math.max(MIN_ROWS, ...placements.map((p) => p.y + p.h))
        );
        return {
            columns: value.columns || 12,
            rows,
            placements: placements
                .filter((p) => p.y < rows)
                .map((p) => {
                    const box = {...p, h: Math.min(p.h, rows - p.y)};
                    return {...box, ...decorate(box)};
                }),
        };
    }
}

registry.category("fields").add("dashboard_sketch", {
    component: DashboardSketchField,
    supportedTypes: ["json"],
});
