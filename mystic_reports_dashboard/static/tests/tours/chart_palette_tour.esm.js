import {registry} from "@web/core/registry";

const PIE = '.o_dashboard_widget:contains("Palette Tour Pie")';
const SOURCES = '.o_dashboard_widget:contains("Palette Tour Sources")';
const MONTHS = '.o_dashboard_widget:contains("Palette Tour Months")';
const PINNED = '.o_dashboard_widget:contains("Palette Tour Pinned")';
const SLICES = '.o_dashboard_widget:contains("Colour Tour Slices")';
const SERIES = '.o_dashboard_widget:contains("Colour Tour Series")';
const PALETTE = ["#aa0000", "#00aa00", "#0000aa"];

/**
 * The colours the chart on this canvas is drawn with, once it is drawn.
 *
 * @param {HTMLCanvasElement} canvas
 * @returns {Promise<Array>} The background of each dataset
 */
async function drawnColors(canvas) {
    for (let attempt = 0; attempt < 50 && !window.Chart.getChart(canvas); attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 100));
    }
    return window.Chart.getChart(canvas).data.datasets.map((dataset) => dataset.backgroundColor);
}

/**
 * Fail unless the pie's slices take every colour of the palette, one each.
 *
 * @param {HTMLCanvasElement} canvas
 */
async function checkSlices(canvas) {
    const [slices] = await drawnColors(canvas);
    if ([...slices].sort().join() !== [...PALETTE].sort().join()) {
        throw new Error(`The slices are ${slices}, not the palette's ${PALETTE}`);
    }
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

registry.category("web_tour.tours").add("chart_palette_tour", {
    url: "/odoo",
    steps: () => [
        ...openDashboard("Palette Tour Dashboard"),
        {
            content: "The pie's slices take the dashboard's palette",
            trigger: `${PIE} canvas`,
            async run() {
                await checkSlices(this.anchor);
            },
        },
        {
            content: "The sources take the palette's colours in order",
            trigger: `${SOURCES} canvas`,
            async run() {
                const colors = await drawnColors(this.anchor);
                if (colors.join() !== PALETTE.slice(0, 2).join()) {
                    throw new Error(`The sources are ${colors}, not ${PALETTE.slice(0, 2)}`);
                }
            },
        },
        {
            content: "A sequential palette keeps the months in order, lightest first",
            trigger: `${MONTHS} canvas`,
            async run() {
                await drawnColors(this.anchor);
                const [dataset] = window.Chart.getChart(this.anchor).data.datasets;
                const [first, , last] = dataset.backgroundColor;
                if (dataset.data.join() !== "1,3,2" || first !== "#c9daf8" || last !== "#1c4587") {
                    throw new Error(`The months are ${dataset.data} in ${dataset.backgroundColor}`);
                }
            },
        },
        {
            content: "A pinned colour stays on its slice when the slices are reordered",
            trigger: `${PINNED} canvas`,
            async run() {
                const [colors] = await drawnColors(this.anchor);
                const {raw_x_values: raws} = window.Chart.getChart(this.anchor).data;
                if (colors[raws.indexOf("invoice")] !== "#123456") {
                    throw new Error(`The slices ${raws} are ${colors}`);
                }
            },
        },
        {
            // The widget's buttons are shown on hover, which the tour cannot do
            content: "Edit the pie",
            trigger: `${PIE} .o_widget_edit_btn:not(:visible)`,
            run: "click",
        },
        {
            content: "Its preview takes the palette of the dashboard it is on",
            trigger: ".modal .o_widget_preview canvas",
            async run() {
                await checkSlices(this.anchor);
            },
        },
    ],
});

registry.category("web_tour.tours").add("chart_colour_order_tour", {
    url: "/odoo",
    steps: () => {
        const sliceColors = {};
        return [
            ...openDashboard("Colour Tour Dashboard"),
            {
                content: "The colour of each slice of the pie, sorted by size",
                trigger: `${SLICES} canvas`,
                async run() {
                    const [colors] = await drawnColors(this.anchor);
                    const {raw_x_values: raws} = window.Chart.getChart(this.anchor).data;
                    raws.forEach((raw, index) => (sliceColors[raw] = colors[index]));
                },
            },
            {
                content: "Each value is the same colour as a series, sorted by name",
                trigger: `${SERIES} canvas`,
                async run() {
                    const colors = await drawnColors(this.anchor);
                    const {datasets} = window.Chart.getChart(this.anchor).data;
                    datasets.forEach((dataset, index) => {
                        if (colors[index] !== sliceColors[dataset.raw_series_value]) {
                            throw new Error(
                                `${dataset.raw_series_value} is ${colors[index]}, ` +
                                    `${sliceColors[dataset.raw_series_value]} on the pie`
                            );
                        }
                    });
                },
            },
        ];
    },
});

registry.category("web_tour.tours").add("multi_source_preview_tour", {
    url: "/odoo",
    steps: () => [
        ...openDashboard("Preview Tour Dashboard"),
        {
            // The widget's buttons are shown on hover, which the tour cannot do
            content: "Edit the multi-source widget",
            trigger: '.o_dashboard_widget:contains("Preview Tour Sources") .o_widget_edit_btn:not(:visible)',
            run: "click",
        },
        {
            content: "Its preview draws its sources in order, in its dashboard's palette",
            trigger: ".modal .o_widget_preview canvas",
            async run() {
                const colors = await drawnColors(this.anchor);
                const labels = window.Chart.getChart(this.anchor).data.datasets.map(
                    (dataset) => dataset.label
                );
                if (labels.join() !== "First,Second" || colors.join() !== PALETTE.slice(0, 2).join()) {
                    throw new Error(`The preview draws ${labels} in ${colors}`);
                }
            },
        },
        {
            content: "Open the second source, in a form of its own",
            trigger: '.modal .o_field_x2many_list .o_data_row:contains("Second") td[name="label"]',
            run: "click",
        },
        {
            content: "Rename it",
            trigger: '.modal .o_field_widget[name="label"] input',
            run: "edit Renamed",
        },
        {
            content: "Save the source",
            trigger: '.modal:has(.o_field_widget[name="label"]) .o_form_button_save',
            run: "click",
        },
        {
            content: "The preview draws the source under its new name",
            trigger: ".modal .o_widget_preview canvas",
            async run() {
                // Drawn again once the server answers: a new canvas
                let labels = [];
                for (let attempt = 0; attempt < 50; attempt++) {
                    const canvas = document.querySelector(".modal .o_widget_preview canvas");
                    const chart = canvas && window.Chart.getChart(canvas);
                    labels = chart ? chart.data.datasets.map((dataset) => dataset.label) : [];
                    if (labels.join() === "First,Renamed") {
                        return;
                    }
                    await new Promise((resolve) => setTimeout(resolve, 100));
                }
                throw new Error(`The preview draws ${labels}`);
            },
        },
        {
            content: "Leave the widget unchanged",
            trigger: ".modal .o_form_button_cancel",
            run: "click",
        },
        {
            content: "The dashboard is shown again",
            trigger: '.o_dashboard_widget:contains("Preview Tour Sources") canvas',
        },
    ],
});
