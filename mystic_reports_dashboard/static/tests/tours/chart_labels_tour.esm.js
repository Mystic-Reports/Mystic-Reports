/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

/**
 * The chart drawn on this canvas, once it is drawn.
 *
 * @param {HTMLCanvasElement} canvas
 * @returns {Promise<Chart>}
 */
async function drawnChart(canvas) {
    for (let attempt = 0; attempt < 50 && !window.Chart.getChart(canvas); attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 100));
    }
    return window.Chart.getChart(canvas);
}

/**
 * A step failing unless the named widget's chart has exactly these plugins.
 *
 * @param {String} name
 * @param {String[]} expected
 * @returns {Object}
 */
function checkPlugins(name, expected) {
    return {
        content: `${name} is drawn with ${expected.join(", ") || "no label plugin"}`,
        trigger: `.o_dashboard_widget:contains("${name}") canvas`,
        async run() {
            const chart = await drawnChart(this.anchor);
            const ids = (chart.config.plugins || []).map((plugin) => plugin.id);
            if (ids.join() !== expected.join()) {
                throw new Error(`${name} has the plugins ${ids}, not ${expected}`);
            }
        },
    };
}

/**
 * A step failing unless the named widget's pie names slices beside it and
 * none of its labels is cut by the edge of the canvas: nothing else is drawn
 * that far out.
 *
 * @param {String} name
 * @returns {Object}
 */
function checkSliceLabelsFit(name) {
    return {
        content: `${name} names its slices within its chart`,
        trigger: `.o_dashboard_widget:contains("${name}") canvas`,
        async run() {
            const chart = await drawnChart(this.anchor);
            const {width, height} = this.anchor;
            const alpha = this.anchor.getContext("2d").getImageData(0, 0, width, height).data;
            const ratio = chart.currentDevicePixelRatio;
            const pie = chart.getDatasetMeta(0).data[0];
            let beside = 0;
            let cut = 0;
            for (let y = 0; y < height; y++) {
                for (let x = 0; x < width; x++) {
                    if (!alpha[(y * width + x) * 4 + 3]) {
                        continue;
                    }
                    // Clear of the slices' border, smoothed over a pixel or two
                    if (Math.hypot(x / ratio - pie.x, y / ratio - pie.y) > pie.outerRadius + 5) {
                        beside++;
                    }
                    if (x === 0 || y === 0 || x === width - 1 || y === height - 1) {
                        cut++;
                    }
                }
            }
            if (!beside) {
                throw new Error(`${name} names none of its slices`);
            }
            if (cut) {
                throw new Error(`${name} has labels cut by the edge of its chart`);
            }
        },
    };
}

/**
 * The steps opening the named dashboard from the home menu.
 *
 * @param {String} name
 * @returns {Object[]}
 */
function openDashboard(name) {
    return [
        {
            content: "Open the apps menu",
            trigger: ".o_navbar_apps_menu button",
            run: "click",
        },
        {
            content: "Mystic Dashboards",
            trigger: '.o_app[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_root"]',
            run: "click",
        },
        {
            content: "Dashboards",
            trigger: '[data-menu-xmlid="mystic_reports_dashboard.mystic_dashboard_menu_dashboards"]',
            run: "click",
        },
        {
            content: `Open ${name}`,
            trigger: `.o_list_view .o_data_row:contains("${name}") button[name="action_view_dashboard"]`,
            run: "click",
        },
    ];
}

registry.category("web_tour.tours").add("chart_labels_tour", {
    url: "/odoo",
    steps: () => [
        ...openDashboard("Labels Tour Dashboard"),
        checkPlugins("Labels Tour Values", ["mysticBarLabels"]),
        checkPlugins("Labels Tour Series Values", ["mysticBarLabels"]),
        checkPlugins("Labels Tour Bars", []),
        checkPlugins("Labels Tour Named Slices", ["pieOutlabels"]),
        checkPlugins("Labels Tour Legend", []),
    ],
});

registry.category("web_tour.tours").add("slice_labels_fit_tour", {
    url: "/odoo",
    steps: () => [
        ...openDashboard("Narrow Pie Tour Dashboard"),
        checkSliceLabelsFit("Narrow Pie Tour Slices"),
    ],
});
