import {Component, xml} from "@odoo/owl";
import {click, queryOne} from "@odoo/hoot-dom";
import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, onRpc, preloadBundle} from "@web/../tests/web_test_helpers";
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
    y_axis_label: "Records",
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
