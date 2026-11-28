/** @odoo-module **/

import {Component} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";
import {widgetKinds} from "@mystic_reports_dashboard/dashboard/widget_kinds";

/**
 * A counter's content: its figure, opening the records it counts. The
 * dashboard reads the data and draws this in the common frame; the form's
 * preview draws it too, of a widget not saved and on no dashboard.
 */
export class CounterView extends Component {
    static template = "example_mystic_dashboard_widget.CounterView";
    static props = {
        widget: Object,
        data: Object,
        dashboardConfig: {type: Object, optional: true},
    };

    setup() {
        const {_model, id} = this.props.widget;
        this.drilldown = useDrilldown(_model, id, this.props.dashboardConfig);
    }
}

// The kind, by the model's `_dashboard_kind`: what draws it, its button in
// the layout editor, and what its form's preview needs to know
widgetKinds.add("example_counter", {
    view: CounterView,
    model: "example.counter.widget",
    preview: {
        dataType: () => "counter",
        // A model is all a counter needs to be drawn
        status: (config) => (config.model_id ? "complete" : "empty"),
    },
    add: {label: _t("Add counter"), icon: "fa-hashtag", sequence: 40},
});
