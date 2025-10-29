/** @odoo-module **/

import {registry} from "@web/core/registry";
import {Layout} from "@web/search/layout";
import {Component, onWillStart, useEffect, useRef, useState} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {rpc} from "@web/core/network/rpc";
import {DashboardWidget} from "./dashboard_widget";
import {FullscreenWrapper} from "../fullscreen_wrapper/fullscreen_wrapper";

export class MysticDashboardAction extends Component {
    static template = "mystic_reports_dashboard.DashboardAction";
    static components = {Layout, DashboardWidget, FullscreenWrapper};

    setup() {
        this.actionService = useService("action");
        this.contentRef = useRef("content");

        this.state = useState({
            dashboard: null,
            widgets: [],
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

            if (!dashboardId) {
                this.state.error = "No dashboard selected";
                this.state.loading = false;
                return;
            }

            const data = await rpc('/mystic_dashboard/load', {
                dashboard_id: dashboardId
            });

            if (data.error) {
                this.state.error = data.error;
            } else {
                this.state.dashboard = data.dashboard;
                this.state.widgets = data.widgets;
            }
        } catch (error) {
            this.state.error = `Failed to load dashboard: ${error.message}`;
        } finally {
            this.state.loading = false;
        }
    }

    getWidgetSizeClass(size) {
        const sizeMap = {
            '1': 'col-3',
            '2': 'col-6',
            '3': 'col-9',
            '4': 'col-12',
        };
        return sizeMap[size] || 'col-6';
    }

    onPreviewPDF() {
        // Navigate to preview action instead of direct export
        this.actionService.doAction({
            type: "ir.actions.client",
            tag: "mystic_dashboard.preview_action",
            name: `Preview: ${this.state.dashboard.name}`,
            context: {
                dashboard_id: this.state.dashboard.id,
            },
            target: "current",
        });
    }
}

registry.category("actions").add("mystic_dashboard.dashboard_action", MysticDashboardAction);
