/** @odoo-module **/

import {Component, onWillStart, useEffect, useRef, useState} from "@odoo/owl";
import {loadBundle} from "@web/core/assets";
import {rpc} from "@web/core/network/rpc";
import {getColor} from "@web/core/colors/colors";
import {cookie} from "@web/core/browser/cookie";
import {View} from "@web/views/view";

export class DashboardWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardWidget";
    static components = {View};
    static props = {
        widget: Object,
    };

    setup() {
        this.canvasRef = useRef("canvas");
        this.chart = null;

        this.state = useState({
            data: null,
            loading: true,
            error: null,
        });

        onWillStart(async () => {
            if (this.props.widget.widget_type === 'chart') {
                await loadBundle("web.chartjs_lib");
            }
            await this.loadData();
        });

        useEffect(() => {
            if (this.props.widget.widget_type === 'chart' && this.state.data && !this.state.error) {
                this.renderChart();
            }
            return () => {
                if (this.chart) {
                    this.chart.destroy();
                    this.chart = null;
                }
            };
        }, () => [this.state.data]);
    }

    async loadData() {
        try {
            const data = await rpc('/mystic_dashboard/widget_data', {
                widget_id: this.props.widget.id
            });

            if (data.error) {
                this.state.error = data.error;
            } else {
                this.state.data = data;
            }
        } catch (error) {
            this.state.error = `Failed to load data: ${error.message}`;
        } finally {
            this.state.loading = false;
        }
    }

    renderChart() {
        if (this.chart) {
            this.chart.destroy();
        }

        if (!this.canvasRef.el || !this.state.data) {
            return;
        }

        const config = this.getChartConfig();
        // eslint-disable-next-line no-undef
        this.chart = new Chart(this.canvasRef.el, config);
    }

    applyDatasetColors(data, chartType) {
        const colorScheme = cookie.get("color_scheme");
        const widget = this.props.widget;
        const isPieChart = chartType === 'pie';
        const isCategorical = widget.chart_mode === 'categorical';

        if (!data.datasets) return;

        if (isPieChart && isCategorical) {
            // Pie charts in categorical mode: one color per slice
            const colors = [];
            for (let i = 0; i < data.labels.length; i++) {
                colors.push(getColor(i, colorScheme, data.labels.length));
            }
            data.datasets[0].backgroundColor = colors;
            data.datasets[0].borderColor = colors;
            data.datasets[0].borderWidth = 2;
        } else {
            // Time-series or other charts: one color per dataset
            data.datasets.forEach((dataset, index) => {
                const color = getColor(index, colorScheme, data.datasets.length);
                dataset.backgroundColor = color;
                dataset.borderColor = color;
                dataset.borderWidth = 2;
            });
        }
    }

    getScaleConfig(chartType, data) {
        const widget = this.props.widget;
        const chartsWithScales = ['bar', 'line'];

        if (!chartsWithScales.includes(chartType)) {
            return {};
        }

        const scales = {};

        // X-axis configuration
        scales.x = {
            display: true,
            stacked: data.stacked || false,
            grid: {
                display: widget.show_grid !== false,
            },
            title: {
                display: Boolean(widget.x_axis_label),
                text: widget.x_axis_label || '',
            },
        };

        // Y-axis configuration
        scales.y = {
            beginAtZero: true,
            stacked: data.stacked || false,
            grid: {
                display: widget.show_grid !== false,
            },
            title: {
                display: Boolean(widget.y_axis_label),
                text: widget.y_axis_label || '',
            },
        };

        return scales;
    }

    getChartConfig() {
        const chartType = this.props.widget.chart_type || 'bar';
        const data = this.state.data;
        const widget = this.props.widget;

        this.applyDatasetColors(data, chartType);

        const config = {
            type: chartType,
            data: data,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: widget.show_legend !== false,
                        position: widget.legend_position || 'right',
                    },
                    tooltip: {
                        enabled: true,
                    }
                },
                scales: this.getScaleConfig(chartType, data),
            }
        };

        return config;
    }

    get widgetTitle() {
        return this.props.widget.name || 'Untitled Widget';
    }

    get tableViewProps() {
        if (this.props.widget.widget_type !== 'table' || !this.state.data) {
            return null;
        }

        const config = this.state.data;
        const viewType = config.table_mode === 'pivot' ? 'pivot' : 'list';

        const baseProps = {
            resModel: config.resModel,
            type: viewType,
            domain: config.domain || [],
            context: config.context || {},
            loadIrFilters: false,
            loadActionMenus: false,
            display: {searchPanel: false},
        };

        // Only provide arch if we have valid fields (Odoo View component contract)
        // Both arch and fields must be provided together, or neither
        if (config.arch && config.fields && Object.keys(config.fields).length > 0) {
            baseProps.arch = config.arch;
            baseProps.fields = config.fields;
        } else if (config.arch && !config.fields) {
            console.warn(
                `Widget ${this.props.widget.id}: arch provided without fields, ` +
                `falling back to server-loaded view`
            );
        }
        // If neither arch nor fields, View component will load from server

        return baseProps;
    }
}
