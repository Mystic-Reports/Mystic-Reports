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
        const isPieChart = ['pie', 'doughnut', 'polarArea'].includes(chartType);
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

                if (dataset.tension !== undefined) {
                    dataset.tension = dataset.tension;
                }
                if (dataset.fill !== undefined) {
                    dataset.fill = dataset.fill;
                }
            });
        }
    }

    getScaleConfig(chartType, data) {
        const widget = this.props.widget;
        const chartsWithScales = ['bar', 'line', 'area', 'scatter', 'radar'];

        if (!chartsWithScales.includes(chartType)) {
            return {};
        }

        const scales = {};

        if (chartType === 'radar') {
            scales.r = {
                beginAtZero: true,
                grid: {
                    display: widget.show_grid !== false,
                },
            };
            return scales;
        }

        // X-axis configuration
        const xAxisKey = data.horizontal ? 'y' : 'x';
        scales[xAxisKey] = {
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
        const yAxisKey = data.horizontal ? 'x' : 'y';
        scales[yAxisKey] = {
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
        let chartType = this.props.widget.chart_type || 'bar';
        const data = this.state.data;
        const widget = this.props.widget;

        if (chartType === 'bar' && data.horizontal) {
            chartType = 'bar';
        }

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
                        position: widget.legend_position || 'top',
                    },
                    tooltip: {
                        enabled: true,
                    }
                },
                scales: this.getScaleConfig(chartType, data),
            }
        };

        if (chartType === 'doughnut' && data.cutout) {
            config.options.cutout = data.cutout;
        }

        if (chartType === 'bar' && data.horizontal) {
            config.options.indexAxis = 'y';
        }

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
        const baseProps = {
            resModel: config.resModel,
            type: 'list',
            domain: config.domain || [],
            context: config.context || {},
            loadIrFilters: false,
            loadActionMenus: false,
            display: {searchPanel: false},
        };

        if (config.arch) {
            baseProps.arch = config.arch;
            baseProps.fields = config.fields || {};
        }

        return baseProps;
    }
}
