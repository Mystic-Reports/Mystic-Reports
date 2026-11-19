import {Component, xml} from "@odoo/owl";
import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, preloadBundle} from "@web/../tests/web_test_helpers";
import {ChartWidget} from "@mystic_reports_dashboard/dashboard/components/chart_widget";
import {animationFrame} from "@odoo/hoot-mock";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";
import {queryOne} from "@odoo/hoot-dom";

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
            <ChartWidget widget="props.widget" data="props.data"/>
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
