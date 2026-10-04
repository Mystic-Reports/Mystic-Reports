/** @odoo-module **/

import {Component, useState} from "@odoo/owl";
import {DateTimeInput} from "@web/core/datetime/datetime_input";
import {Dropdown} from "@web/core/dropdown/dropdown";
import {PERIOD_OPTIONS} from "./periods";
import {_t} from "@web/core/l10n/translation";
import {useDropdownState} from "@web/core/dropdown/dropdown_hooks";

/**
 * Dashboard configuration panel with dropdown time period selection.
 *
 * Provides preset period options (Today, This Week, etc.) and custom date range.
 * Dropdown closes on save, config passed to parent via callback.
 */
export class DashboardConfigPanel extends Component {
    static template = "mystic_reports_dashboard.DashboardConfigPanel";
    static components = {DateTimeInput, Dropdown};
    static props = {
        onSave: Function,
        initialConfig: {type: Object, optional: true},
    };

    /**
     * Get current period label for display.
     */
    get currentPeriodLabel() {
        if (this.state.useCustomPeriod) {
            return _t('Custom Period');
        }
        const option = this.periodOptions.find(o => o.id === this.state.selectedPeriod);
        return option ? option.label : _t('Select Period');
    }

    /**
     * Check if custom period can be saved (both dates must be set).
     */
    get canSaveCustomPeriod() {
        return this.state.customStart && this.state.customEnd;
    }

    setup() {
        this.dropdownState = useDropdownState();
        this.state = useState({
            selectedPeriod: this.props.initialConfig?.period || 'this_month',
            useCustomPeriod: this.props.initialConfig?.period === 'custom',
            customStart: this.props.initialConfig?.customStart || null,
            customEnd: this.props.initialConfig?.customEnd || null,
            filterType: this.props.initialConfig?.filterType || 'datetime',
        });

        this.periodOptions = PERIOD_OPTIONS;
    }

    /**
     * Apply preset period immediately and close dropdown.
     *
     * @param {String} period Preset period id
     */
    applyPresetPeriod(period) {
        const config = {
            period: period,
            customStart: null,
            customEnd: null,
            // Preset periods are always date-based
            filterType: 'date',
        };
        this.props.onSave(config);
        this.dropdownState.close();
    }

    /**
     * Handle period dropdown change.
     *
     * @param {Event} ev
     */
    onPeriodChange(ev) {
        this.state.selectedPeriod = ev.target.value;
        // Immediate apply for preset periods
        if (!this.state.useCustomPeriod) {
            this.applyPresetPeriod(ev.target.value);
        }
    }

    /**
     * Handle custom period checkbox toggle.
     *
     * @param {Event} ev
     */
    onCustomPeriodToggle(ev) {
        this.state.useCustomPeriod = ev.target.checked;
        if (ev.target.checked) {
            this.state.selectedPeriod = 'custom';
        }
    }

    /**
     * Handle custom start date change.
     *
     * @param {luxon.DateTime} dateTime
     */
    onStartDateChange(dateTime) {
        this.state.customStart = dateTime;
    }

    /**
     * Handle custom end date change.
     *
     * @param {luxon.DateTime} dateTime
     */
    onEndDateChange(dateTime) {
        this.state.customEnd = dateTime;
    }

    /**
     * Handle filter type toggle (only for custom periods).
     *
     * @param {Event} ev
     */
    onFilterTypeChange(ev) {
        this.state.filterType = ev.target.value;
        // No need to apply here - will be applied when user clicks "Apply Custom Period"
    }

    /**
     * Save custom period configuration and close dropdown.
     */
    saveCustomPeriod() {
        const config = {
            period: 'custom',
            customStart: this.state.customStart,
            customEnd: this.state.customEnd,
            filterType: this.state.filterType,
        };
        this.props.onSave(config);
        this.dropdownState.close();
    }
}
