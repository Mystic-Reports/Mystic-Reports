/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

/**
 * The plugins the chart on this canvas is drawn with, once it is drawn.
 *
 * @param {HTMLCanvasElement} canvas
 * @returns {Promise<String[]>} Their ids
 */
async function pluginIds(canvas) {
    for (let attempt = 0; attempt < 50 && !window.Chart.getChart(canvas); attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 100));
    }
    return (window.Chart.getChart(canvas).config.plugins || []).map((plugin) => plugin.id);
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
            const ids = await pluginIds(this.anchor);
            if (ids.join() !== expected.join()) {
                throw new Error(`${name} has the plugins ${ids}, not ${expected}`);
            }
        },
    };
}

registry.category("web_tour.tours").add("chart_labels_tour", {
    url: "/odoo",
    steps: () => [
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
            content: "Open the tour dashboard",
            trigger: '.o_list_view .o_data_row:contains("Labels Tour Dashboard") button[name="action_view_dashboard"]',
            run: "click",
        },
        checkPlugins("Labels Tour Values", ["mysticBarLabels"]),
        checkPlugins("Labels Tour Series Values", ["mysticBarLabels"]),
        checkPlugins("Labels Tour Bars", []),
        checkPlugins("Labels Tour Named Slices", ["pieOutlabels"]),
        checkPlugins("Labels Tour Legend", []),
    ],
});
