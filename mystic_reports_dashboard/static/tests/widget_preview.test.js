import {Component, useState, xml} from "@odoo/owl";
import {advanceTime, animationFrame} from "@odoo/hoot-mock";
import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, onRpc, preloadBundle} from "@web/../tests/web_test_helpers";
import {WidgetPreview} from "@mystic_reports_dashboard/dashboard/preview/widget_preview";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";

defineMailModels();
preloadBundle("web.chartjs_lib");

/** A widget form holding a bar chart of partners that names no axis yet. */
class ChartForm extends Component {
    static components = {WidgetPreview};
    static template = xml`<WidgetPreview kind="'data'" widgetConfig="state.config"/>`;
    static props = ["*"];

    setup() {
        this.state = useState({
            config: {
                name: "Partners",
                widget_type: "chart",
                chart_type: "bar",
                y_axis_aggregation: "count",
            },
        });
    }
}

test("a widget is previewed as its kind, once its form says enough", async () => {
    onRpc("/mystic_dashboard/widget_preview", async (request) => {
        const {params} = await request.json();
        expect.step(`${params.widget_kind} on ${params.widget_config.x_axis_field_id}`);
        return {
            labels: ["Ann"],
            datasets: [{label: "Count", data: [1]}],
            palette: null,
            placeholders: {},
        };
    });
    const form = await mountWithCleanup(ChartForm);
    await advanceTime(500);
    await animationFrame();

    expect(".o_widget_preview .o_preview_placeholder").toHaveCount(1);
    expect.verifySteps([]);

    form.state.config = {...form.state.config, x_axis_field_id: 12};
    await animationFrame();
    await advanceTime(500);
    await animationFrame();

    expect.verifySteps(["data on 12"]);
    expect(".o_widget_preview .o_dashboard_widget_chart canvas").toHaveCount(1);
});
