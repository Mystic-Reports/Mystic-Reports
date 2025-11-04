/** @odoo-module **/

import {Component, onWillStart, useEffect, useRef, useState} from "@odoo/owl";
import {loadBundle} from "@web/core/assets";
import {rpc} from "@web/core/network/rpc";
import {getColor} from "@web/core/colors/colors";
import {cookie} from "@web/core/browser/cookie";

export class LayoutDashboardWidget extends Component {
    static template = "mystic_layout.LayoutDashboardWidget";
    static props = {
        widget: Object,
        widget_model: String,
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
            console.log(this)
            const data = await rpc('/dataviz/widget_data', {
                widget_id: this.props.widget.id,
                widget_model: this.props.widget_model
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

    applyDatasetColorsAndLabel(data, chartType) {
        const colorScheme = cookie.get("color_scheme");
        const isPieChart = chartType === 'pie';

        if (!data.datasets) return;

        if (isPieChart) {
            // Pie charts: one color per slice
            const colors = [];
            for (let i = 0; i < data.labels.length; i++) {
                colors.push(getColor(i, colorScheme, data.labels.length));
            }
            data.datasets[0].backgroundColor = colors;
            data.datasets[0].borderColor = colors;
            data.datasets[0].borderWidth = 2;
        } else {
            // Bar/line charts: one color per dataset (series)
            data.datasets.forEach((dataset, index) => {
                const color = getColor(index, colorScheme, data.datasets.length);
                dataset.backgroundColor = color;
                dataset.borderColor = color;
                dataset.borderWidth = 2;
                if (!dataset.label) {
                    dataset.label = 'Data';
                }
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

        this.applyDatasetColorsAndLabel(data, chartType);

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

    get tableData() {
        if (this.props.widget.widget_type !== 'table' || !this.state.data) {
            return null;
        }

        const config = this.state.data;
        if (config.error || (!config.type || !['pivot_table', 'simple_table'].includes(config.type))) {
            return null;
        }

        return config;
    }
}
