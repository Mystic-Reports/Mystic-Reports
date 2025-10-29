/** @odoo-module **/

import { GridstackComponent } from "../gridstack/gridstack_component"
import { registry } from "@web/core/registry"
import { useService } from "@web/core/utils/hooks";

const { Component, useSubEnv, useState, onMounted } = owl


export class ReportLayout extends Component {
    setup() {
        this.state = useState({ grid: null});
        this.orm = useService('orm')
        this.action = useService('action')
        this.params = this.props.action.params

        useSubEnv({
            params: this.props.action.params,
        });

        onMounted(async () => {
            this.GridStack = window.GridStack
            this.state.grid = this.GridStack.init();
        })
    }

    exit() {
        if (this.params.controller) {
            this.params.controller.config.historyBack()
        }
        else {
            window.history.back()
        }
    }


}

ReportLayout.template = "mystic_layout.report_layout";
ReportLayout.components = { GridstackComponent }
registry.category("actions").add("owl.report_layout_action", ReportLayout)
