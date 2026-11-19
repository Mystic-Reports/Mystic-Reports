import {Component, useState, xml} from "@odoo/owl";
import {Deferred, animationFrame} from "@odoo/hoot-mock";
import {expect, test} from "@odoo/hoot";
import {mountWithCleanup, onRpc} from "@web/../tests/web_test_helpers";
import {defineMailModels} from "@mail/../tests/mail_test_helpers";
import {useWidgetData} from "@mystic_reports_dashboard/dashboard/hooks/use_widget_data";

defineMailModels();

class Figures extends Component {
    static template = xml`
        <span class="o_figures" t-esc="state.loading ? 'loading' : state.data.period"/>`;
    static props = ["*"];

    setup() {
        this.state = useWidgetData(7);
    }
}

/** A dashboard of one widget, whose period the test changes. */
class Board extends Component {
    static components = {Figures};
    static template = xml`<Figures widget="widget" dashboardConfig="state.config"/>`;
    static props = ["*"];

    setup() {
        this.widget = {_widget_model: "data"};
        this.state = useState({config: {period: "this_month"}});
    }
}

test("a widget shows the period last asked for when an earlier answer comes after", async () => {
    const answers = {this_month: new Deferred(), last_month: new Deferred()};
    onRpc("/mystic_dashboard/widget_data", async (request) => {
        const {params} = await request.json();
        expect.step(params.dashboard_period);
        return answers[params.dashboard_period];
    });
    const board = await mountWithCleanup(Board);

    board.state.config = {period: "last_month"};
    await animationFrame();
    answers.last_month.resolve({period: "last_month"});
    await animationFrame();
    answers.this_month.resolve({period: "this_month"});
    await animationFrame();

    expect.verifySteps(["this_month", "last_month"]);
    expect(".o_figures").toHaveText("last_month");
});

test("a widget asks for its data as the kind it is, which names its model", async () => {
    onRpc("/mystic_dashboard/widget_data", async (request) => {
        const {params} = await request.json();
        expect.step(`${params.widget_kind} ${params.widget_id}`);
        return {period: "this_month"};
    });
    await mountWithCleanup(Figures, {
        props: {widget: {_widget_model: "multi"}, dashboardConfig: {period: "this_month"}},
    });
    await animationFrame();

    expect.verifySteps(["multi 7"]);
});
