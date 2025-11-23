/** @odoo-module **/

import {Layout} from "@web/search/layout";
import {Component, onWillStart, useEffect, useRef, useState} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {rpc} from "@web/core/network/rpc";
import {LayoutDashboardWidget} from "../layout_widget/layout_widget";

export class MysticLayoutComponent extends Component {
    static components = {Layout, LayoutDashboardWidget};

    setup() {
        this.actionService = useService("action");
        this.contentRef = useRef("content");

        this.state = useState({
            layout: null,
            widgets: [],
            widget_model: '',
            loading: true,
            error: null,
        });

        onWillStart(async () => {
            await this.loadDashboard();
        });

        useEffect(
            () => {
                if (!this.state.loading && this.contentRef.el) {
                    this.contentRef.el.scrollTop = 0;
                }
            },
            () => [this.state.loading]
        );
    }

    get display() {
        return {
            controlPanel: {},
        };
    }

    async loadDashboard() {
        try {
            const resId = this.props.action.context.active_id || this.props.action.params?.dashboard_id;
            const resModel = this.props.action.context.active_model;

            if (!resId) {
                this.state.error = "No dashboard selected";
                this.state.loading = false;
                return;
            }

            const data = await rpc('/dataviz/load', {
                res_id: resId,
                res_model: resModel,
            });

            if (data.error) {
                this.state.error = data.error;
            } else {
                this.state.layout = data.layout;
                this.state.widgets = data.widgets;
                this.state.widget_model = data.widget_model;
            }
        } catch (error) {
            this.state.error = `Failed to load dashboard: ${error.message}`;
        } finally {
            this.state.loading = false;
        }
    }

}
