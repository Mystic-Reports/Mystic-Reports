import {Component, xml} from "@odoo/owl";
import {click, queryOne} from "@odoo/hoot-dom";
import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, onRpc, patchWithCleanup, preloadBundle} from "@web/../tests/web_test_helpers";
import {ChartWidget} from "@mystic_reports_dashboard/dashboard/components/chart_widget";
import {animationFrame} from "@odoo/hoot-mock";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";

defineMailModels();
preloadBundle("web.chartjs_lib");

/** A multi-source widget mixing bars and lines, as the dashboard reads it */
const MIXED_WIDGET = {
    id: 1,
    chart_type: "mixed",
    show_legend: true,
    legend_position: "top",
    show_grid: false,
    x_axis_label: "Month",
};

/**
 * Its three sources as the server sends them: lines drawn over bars.
 *
 * @returns {Object}
 */
function threeSources() {
    const source = (label, type, order, sourceId) => ({
        label,
        type,
        order,
        data: [1, 2],
        yAxisID: "y",
        source_id: sourceId,
        raw_x_values: ["2026-05-01", "2026-06-01"],
    });
    return {
        labels: ["May 2026", "June 2026"],
        datasets: [
            source("Partners", "bar", 101, 1),
            source("Rates", "line", 2, 2),
            source("Messages", "bar", 103, 3),
        ],
        axes: [{id: "y", position: "left", label: "Records"}],
        stacked: false,
    };
}

class Box extends Component {
    static components = {ChartWidget};
    static template = xml`
        <div style="width: 600px; height: 400px;">
            <ChartWidget widget="props.widget" data="props.data" widgetContext="{period: null}"/>
        </div>`;
    static props = ["*"];
}

/**
 * Draw a bar chart of one widget with horizontal bars.
 *
 * @param {Object} data what the server answers for it
 * @param {Object} [widget] its other settings
 * @returns {Promise<Object>} the Chart.js chart it drew
 */
async function drawHorizontalBars(data, widget = {}) {
    await mountWithCleanup(Box, {
        props: {
            widget: {
                id: 1,
                chart_type: "bar",
                bar_orientation: "horizontal",
                show_legend: false,
                ...widget,
            },
            data: {raw_x_values: data.labels, ...data},
        },
    });
    await animationFrame();
    // eslint-disable-next-line no-undef
    return Chart.getChart(queryOne(".o_dashboard_widget_chart canvas"));
}

/**
 * Draw the mixed widget.
 *
 * @returns {Promise<Object>} the Chart.js chart it drew
 */
async function drawMixedChart() {
    await mountWithCleanup(Box, {props: {widget: MIXED_WIDGET, data: threeSources()}});
    await animationFrame();
    // eslint-disable-next-line no-undef
    return Chart.getChart(queryOne(".o_dashboard_widget_chart canvas"));
}

test("a chart mixing bars and lines has the axes its widget sets", async () => {
    const {scales} = (await drawMixedChart()).config.options;

    expect(scales.x?.title?.text).toBe("Month");
    expect(scales.y?.title?.text).toBe("Records");
    expect(scales.y?.grid?.display).toBe(false);
});

test("a chart mixing bars and lines lists its sources in their order", async () => {
    const chart = await drawMixedChart();

    expect(chart.legend.legendItems.map((item) => item.text)).toEqual([
        "Partners",
        "Rates",
        "Messages",
    ]);
});

test("a chart of several value axes draws each on its side, in the colour of its one source", async () => {
    const source = (label, type, data, yAxisID, sourceId) => ({
        label,
        type,
        order: sourceId,
        data,
        yAxisID,
        source_id: sourceId,
        raw_x_values: ["2026-05-01", "2026-06-01"],
    });
    await mountWithCleanup(Box, {
        props: {
            widget: {...MIXED_WIDGET, show_grid: true},
            data: {
                labels: ["May 2026", "June 2026"],
                datasets: [
                    source("Sales", "bar", [400000, 1200000], "y", 1),
                    source("Sales last year", "bar", [300000, 900000], "y", 2),
                    source("Orders", "line", [12, 30], "y1", 3),
                ],
                axes: [
                    {id: "y", position: "left", label: "UAH"},
                    {id: "y1", position: "right", label: "Orders"},
                ],
                stacked: false,
            },
        },
    });
    await animationFrame();
    // eslint-disable-next-line no-undef
    const chart = Chart.getChart(queryOne(".o_dashboard_widget_chart canvas"));
    const {x, y, y1} = chart.scales;
    const orders = chart.data.datasets[2].borderColor;

    expect([y.position, y.options.title.text]).toEqual(["left", "UAH"]);
    expect([y1.position, y1.options.title.text]).toEqual(["right", "Orders"]);
    // The grid lines of one axis only
    expect(y.options.grid.drawOnChartArea).toBe(true);
    expect(y1.options.grid.drawOnChartArea).toBe(false);
    // An axis of one source is in its colour; one of two, in the chart's
    expect([y1.options.ticks.color, y1.options.title.color]).toEqual([orders, orders]);
    expect(y.options.ticks.color).toBe(x.options.ticks.color);
    // Short, the axes sharing the width, and each its own. In the browser's
    // locale, as Chart.js formats them: 1.2M, or 1,2 млн
    const labels = y.ticks.map((tick) => tick.label);
    expect(labels).toInclude(new Intl.NumberFormat(undefined, {notation: "compact"}).format(1200000));
    expect(new Set(labels).size).toBe(labels.length);
});

test("a click on a point of a multi-source chart drills into its source's records", async () => {
    const raw = ["2026-08-01", "2026-09-01", "2026-10-01"];
    // The second source has no figure for September, and the first none to
    // click in October; no line point lies on the middle of a bar, where
    // the bar is clicked
    const data = {
        labels: ["August 2026", "September 2026", "October 2026"],
        datasets: [
            {label: "Flights", type: "bar", order: 110, data: [8, 16, 0], source_id: 1, raw_x_values: raw},
            {label: "Losses", type: "line", order: 20, spanGaps: true, data: [7, null, 9], source_id: 2, raw_x_values: raw},
        ],
        stacked: false,
    };
    onRpc("dashboard_drilldown", ({model, args}) => {
        expect.step(`${model} ${args[0]}: source ${args[1].source_id}, ${args[1].x_value}`);
        return {error: "Nothing opened in a test"};
    });
    await mountWithCleanup(Box, {
        props: {
            widget: {
                ...MIXED_WIDGET,
                _kind: "multi",
                _model: "mystic.dashboard.multi.widget",
            },
            data,
        },
    });
    await animationFrame();
    const canvas = queryOne(".o_dashboard_widget_chart canvas");
    // eslint-disable-next-line no-undef
    const chart = Chart.getChart(canvas);

    for (const [datasetIndex, dataset] of data.datasets.entries()) {
        for (const [index, value] of dataset.data.entries()) {
            if (value) {
                const {x, y} = chart.getDatasetMeta(datasetIndex).data[index].getCenterPoint();
                await click(canvas, {position: {x, y}, relative: true});
                await animationFrame();
            }
        }
    }

    const asked = (source, month) =>
        `mystic.dashboard.multi.widget 1: source ${source}, ${month}`;
    expect.verifySteps([
        asked(1, "2026-08-01"),
        asked(1, "2026-09-01"),
        asked(2, "2026-08-01"),
        asked(2, "2026-10-01"),
    ]);
});

test("horizontal bars have their categories down the side and their values along the bottom", async () => {
    const chart = await drawHorizontalBars(
        {labels: ["Kyiv", "Lviv"], datasets: [{data: [1000, 2000]}]},
        {x_axis_label: "City", y_axis_label: "Flights", y_axis_decimals: 2}
    );
    const {x, y} = chart.scales;

    expect([y.type, y.options.title.text]).toEqual(["category", "City"]);
    expect([x.type, x.options.title.text]).toEqual(["linear", "Flights"]);
    expect(y.ticks.map((tick) => tick.label)).toEqual(["Kyiv", "Lviv"]);
    // The widget's decimals are the values'
    expect(x.ticks.at(-1).label).toMatch(/00$/);
    const [kyiv, lviv] = chart.getDatasetMeta(0).data;
    expect(kyiv.y).toBeLessThan(lviv.y);
    expect(lviv.width).toBeGreaterThan(kyiv.width);
});

test("a long category name is shortened beside horizontal bars, and whole in their tooltip", async () => {
    const name = "International Airport of a Very Long Name ".repeat(5).trim();
    const chart = await drawHorizontalBars({labels: [name, "Lviv"], datasets: [{data: [1, 2]}]});

    const [long, short] = chart.scales.y.ticks.map((tick) => tick.label);
    expect(long).toMatch(/^International.*…$/);
    expect(short).toBe("Lviv");
    // The bars keep most of the chart
    expect(chart.chartArea.width).toBeGreaterThan(chart.width / 2);
    chart.tooltip.setActiveElements([{datasetIndex: 0, index: 0}], {x: 0, y: 0});
    chart.update();
    expect(chart.tooltip.title).toEqual([name]);
});

test("horizontal 100% stacked bars give each block's own share in its tooltip", async () => {
    const chart = await drawHorizontalBars({
        labels: ["Kyiv", "Lviv"],
        datasets: [
            {label: "Paid", data: [25, 50], data_absolute: [1, 2]},
            {label: "Due", data: [75, 50], data_absolute: [3, 2]},
        ],
        stacked: true,
        value_format: "percent",
    });

    expect(chart.scales.x.max).toBe(100);
    chart.tooltip.setActiveElements([{datasetIndex: 1, index: 0}], {x: 0, y: 0});
    chart.update();
    expect(chart.tooltip.body[0].lines[0]).toMatch(/^Due: 3 \(75/);
});

test("horizontal bars print their values in their middle", async () => {
    const drawn = [];
    patchWithCleanup(CanvasRenderingContext2D.prototype, {
        fillText(text, x, y) {
            // Axis texts are drawn moved to their place, at 0
            drawn.push({text, x, y});
            return super.fillText(...arguments);
        },
    });
    const chart = await drawHorizontalBars({
        labels: ["Kyiv", "Lviv"],
        datasets: [{data: [111, 222]}],
        show_value_labels: true,
    });

    for (const [index, text] of ["111", "222"].entries()) {
        const bar = chart.getDatasetMeta(0).data[index];
        expect(drawn.filter((label) => label.text === text).at(-1)).toEqual({
            text,
            ...bar.getCenterPoint(),
        });
    }
});

/**
 * Draw horizontal bars of the value 1234, their labels asked for.
 *
 * @param {Number} count how many bars share the chart's height
 * @returns {Promise<Object>} a bar's thickness, and the font size of each label
 */
async function drawLabelledRows(count) {
    const sizes = [];
    patchWithCleanup(CanvasRenderingContext2D.prototype, {
        fillText(text) {
            // The axis ticks are round figures
            if (String(text).replace(/\D/g, "") === "1234") {
                sizes.push(Number(/([\d.]+)px/.exec(this.font)[1]));
            }
            return super.fillText(...arguments);
        },
    });
    const labels = [...Array(count).keys()].map((index) => `Row ${index}`);
    const chart = await drawHorizontalBars({
        labels,
        datasets: [{data: labels.map(() => 1234)}],
        show_value_labels: true,
    });
    return {thickness: chart.getDatasetMeta(0).data[0].height, sizes};
}

test("thin horizontal bars print their values, in a size that fits them", async () => {
    const {thickness, sizes} = await drawLabelledRows(22);

    expect(thickness).toBeWithin(11, 14);
    expect(sizes.length).toBeGreaterThan(21);
    expect(Math.max(...sizes)).toBeLessThan(thickness);
});

test("horizontal bars too thin for a readable value print none", async () => {
    const {thickness, sizes} = await drawLabelledRows(45);

    expect(thickness).toBeLessThan(9);
    expect(sizes).toEqual([]);
});
