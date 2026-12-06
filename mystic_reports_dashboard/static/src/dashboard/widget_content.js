/** @odoo-module **/

import {Component} from "@odoo/owl";
import {DataStateWrapper} from "./components/data_state_wrapper";
import {useWidgetData} from "./hooks/use_widget_data";
import {widgetKind} from "./widget_kinds";

/**
 * A widget with data drawing itself, wherever it is shown: its data read
 * for its widget context's period, the loading and the error shown in their
 * place, and its kind's `view` once the data is in. No frame: the title, the
 * buttons and the note around it are drawn by what shows it.
 */
export class WidgetContent extends Component {
    static template = "mystic_reports_dashboard.WidgetContent";
    static components = {DataStateWrapper};
    static props = {
        widget: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };

    setup() {
        this.state = useWidgetData();
    }

    get view() {
        return widgetKind(this.props.widget).view;
    }
}
