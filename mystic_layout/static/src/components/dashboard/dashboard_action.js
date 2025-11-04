/** @odoo-module **/

import {Layout} from "@web/search/layout";
import {Component, onWillStart, useEffect, useRef, useState} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {rpc} from "@web/core/network/rpc";
import {LayoutDashboardWidget} from "../layout_widget/dashboard_widget";

export class MysticLayoutAction extends Component {
    static components = {Layout, LayoutDashboardWidget};

    setup() {
        this.actionService = useService("action");
        this.contentRef = useRef("content");

        this.state = useState({
            dashboard: null,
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
            const dashboardId = this.props.action.context.active_id || this.props.action.params?.dashboard_id;
            const resModel = this.props.action.context.active_model;

            if (!dashboardId) {
                this.state.error = "No dashboard selected";
                this.state.loading = false;
                return;
            }

            const data = await rpc('/dataviz/load', {
                dashboard_id: dashboardId,
                res_model: resModel,
            });

            if (data.error) {
                this.state.error = data.error;
            } else {
                this.state.dashboard = data.dashboard;
                this.state.widgets = data.widgets;
                this.state.widget_model = data.widget_model;
            }
        } catch (error) {
            this.state.error = `Failed to load dashboard: ${error.message}`;
        } finally {
            this.state.loading = false;
        }
    }

    getWidgetSizeClass(size) {
        const sizeClass = 'col-' + size
        return sizeClass || 'col-6';
    }
}
