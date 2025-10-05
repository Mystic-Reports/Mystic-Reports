/** @odoo-module **/

import { registry } from "@web/core/registry"
import {loadCSS, loadJS} from "@web/core/assets"
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { session } from "@web/session";
import { makeContext } from "@web/core/context";
import { GridstackComponent } from "../gridstack/gridstack_component"
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import {debounce} from "@web/core/utils/timing";
import { useRecordObserver } from "@web/model/relational_model/utils";
const { Component, onWillStart, useSubEnv, useState, onMounted, onWillUpdateProps, useEffect, useEnv } = owl


export class GridstackWidget extends Component {
    setup() {
        this.state = useState({ grid: null });
        this.action = useService('action')
        this.config = this.props.record._config
        this.currentActionStack = this.action.currentController.state.actionStack

        useSubEnv({
            field_name: this.props.name,
            data: this.props.record.data[this.props.name]
        });

        useEffect(
            () => {
                if (this.action.currentController.state.actionStack !== this.currentActionStack) {
                    this.action.currentController.state.actionStack = this.currentActionStack
                }
                if (this.state.grid) {
                    this.state.grid.removeAll()
                    this.state.grid.load(this.props.record.data[this.props.name]);
                    this.config = this.props.record._config
                }
            },
            () => [this.props.record]
        );

        onMounted(async () => {
            this.GridStack = window.GridStack
            this.state.grid = this.GridStack.init();
        })
    }

    async edit() {
        this.currentActionStack = this.action.currentController.state.actionStack
        this.action.doAction({
            type: "ir.actions.client",
            tag: "owl.report_layout_action",
            params: {
                active_id: this.config.resId,
                active_ids: this.config.resIds,
                active_model: this.config.resModel,
                controller: this.action.currentController,
                data: this.props.record.data[this.props.name],
                field_name: this.props.name,
            }
        })
    }

}
GridstackWidget.components = { GridstackComponent }
GridstackWidget.template = 'mystic_reports.gridstack_widget'
GridstackWidget.props = {
    ...standardFieldProps,
    options: {type: Object, optional: true}
};

export const gridstackWidget = {
    component: GridstackWidget,
    supportedTypes: ['jsonb'],
    extractProps: ({ attrs, options }) => ({
        options: options
    })
};

registry.category("fields").add("gridstack", gridstackWidget)