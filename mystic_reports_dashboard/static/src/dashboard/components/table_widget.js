/** @odoo-module **/

import {Component, onMounted, useRef, useState} from "@odoo/owl";
import {PivotTable} from "@mystic_reports_dashboard/components/tables/pivot_table";
import {SimpleTable} from "@mystic_reports_dashboard/components/tables/simple_table";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";
import {pivotCellStyles} from "@mystic_reports_dashboard/utils/pivot_color_scale";

export class TableWidget extends Component {
    static template = "mystic_reports_dashboard.TableWidget";
    static components = {PivotTable, SimpleTable};
    static props = {
        widget: Object,
        data: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };

    setup() {
        // A pivot's figure opens its records; a preview's widget, not saved
        // yet, is told so instead
        this.drilldownService = useDrilldown();
        this.root = useRef("root");
        // Dark mode is a variable on the page, so the scale is read again
        // once the table is in it
        this.theme = useState({ready: false});
        onMounted(() => {
            this.theme.ready = true;
        });
    }

    onCellClick(target) {
        return this.drilldownService.drilldown(target);
    }

    // Shade of each figure of a pivot; null when no measure asks for one
    get cellStyles() {
        return pivotCellStyles(this.props.data, this.theme.ready ? this.root.el : null);
    }
}
