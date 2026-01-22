/** @odoo-module **/

import {Component, useState} from "@odoo/owl";
import {DateTimeInput} from "@web/core/datetime/datetime_input";
import {Dropdown} from "@web/core/dropdown/dropdown";
import {useDropdownState} from "@web/core/dropdown/dropdown_hooks";
import {_t} from "@web/core/l10n/translation";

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

    /**
     * Check if last from current date can be saved (one of must be set).
     */
    get canSaveLastFromPeriod() {
        return !Boolean(
            this.state.custom_last_period ||
            (Number(this.state.last_from_current_days) > 0)
        );
    }

    get buttonLabel() {
        return this.state.selectedPeriod === 'last_from_period'
            ? "Apply Last From Period"
            : "Apply Last From Days"
    }

    setup() {
        this.dropdownState = useDropdownState();
        this.state = useState({
            selectedPeriod: this.props.initialConfig?.period || 'this_month',
            useCustomPeriod: this.props.initialConfig?.period === 'custom',
            customStart: this.props.initialConfig?.customStart || null,
            customEnd: this.props.initialConfig?.customEnd || null,
            filterType: this.props.initialConfig?.filterType || 'datetime',

            custom_last_period: this.props.initialConfig?.custom_last_period || null,
            last_from_current_days: this.props.initialConfig?.last_from_current_days || 0,
        });

        // Period options - common BI/analytics periods
        this.periodOptions = [
            {id: 'today', label: _t('Today')},
            {id: 'yesterday', label: _t('Yesterday')},
            {id: 'this_week', label: _t('This Week')},
            {id: 'last_week', label: _t('Last Week')},
            {id: 'last_2_weeks', label: _t('Last 2 Weeks')},
            {id: 'this_month', label: _t('This Month')},
            {id: 'last_month', label: _t('Last Month')},
            {id: 'this_quarter', label: _t('This Quarter')},
            {id: 'last_quarter', label: _t('Last Quarter')},
            {id: 'this_year', label: _t('This Year')},
            {id: 'last_from_period', label: _t('Last From Period')},
            {id: 'last_from_days', label: _t('Last From Day')},
        ];

        // last from current date
        this.lastFromPeriodOptions = [
            { id: 'rel_7_days', label: _t('Last 7 Days') },
            { id: 'rel_14_days', label: _t('Last 14 Days') },
            { id: 'rel_30_days', label: _t('Last 30 Days') },
            { id: 'rel_4_weeks', label: _t('Last 4 Weeks') },
            { id: 'rel_8_weeks', label: _t('Last 8 Weeks') },
            { id: 'rel_3_months', label: _t('Last 3 Months') },
            { id: 'rel_6_months', label: _t('Last 6 Months') },
            { id: 'rel_1_year', label: _t('Last Year') },
        ];
    }

    /**
     * Apply preset period immediately and close dropdown.
     */
    // TODO: check here
    applyPresetPeriod(period) {
        const config = {
            period: period,
            customStart: null,
            customEnd: null,
            // TODO: filter type?
            filterType: 'date', // Preset periods are always date-based
        };
        this.props.onSave(config);
        this.dropdownState.close();
    }

    /**
     * Handle last from period dropdown change.
     */
    onLastFromPeriodChange(ev) {
        this.state.custom_last_period = ev.target.value;
    }

    /**
     * Handle period dropdown change.
     */
    onPeriodChange(ev) {
        this.state.selectedPeriod = ev.target.value;
        // Immediate apply for preset periods
        const isNotApplyPresetPeriod = !this.state.useCustomPeriod
         || ev.target.value !== 'last_from_period'
         || ev.target.value !== 'last_from_days';
        if (isNotApplyPresetPeriod) {
            this.applyPresetPeriod(ev.target.value);
        }
    }

    /**
     * Handle custom period checkbox toggle.
     */
    onCustomPeriodToggle(ev) {
        this.state.useCustomPeriod = ev.target.checked;
        if (ev.target.checked) {
            this.state.selectedPeriod = 'custom';
        }
    }

    /**
     * Handle last_from_current_days change.
     */
    onLastFromCurrentDaysChange(v) {
        this.state.last_from_current_days = v.target.value; // TODO: add positive number validation
    }

    /**
     * Handle custom start date change.
     */
    onStartDateChange(dateTime) {
        console.log('customStart', dateTime)
        this.state.customStart = dateTime;
    }

    /**
     * Handle custom end date change.
     */
    onEndDateChange(dateTime) {
          console.log('customEnd', dateTime)
        this.state.customEnd = dateTime;
    }

    /**
     * Handle filter type toggle (only for custom periods).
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

    saveLastFromCurrentDate() {
        const resultInDays = this.getLastCurrentPeriodDates({
            customLastPeriod: this.state.custom_last_period,
            lastFromCurrentDays: this.state.last_from_current_days
        });

        if (!resultInDays) {
            return;
        }

        const config = {
            period: 'last_from_period',
            customStart: null,
            customEnd: null,
            lastFromCurrentDays: resultInDays,
            filterType: this.state.filterType,
        };

        this.props.onSave(config);
        this.dropdownState.close();
     }

      getLastCurrentPeriodDates({
        customLastPeriod = null,
        lastFromCurrentDays = null,
        referenceDate = null,
    }) {
        const PERIOD_DAYS_MAP = {
            // Days
            rel_7_days: 7,
            rel_14_days: 14,
            rel_30_days: 30,
            // Weeks
            rel_4_weeks: 4 * 7,   // 28
            rel_8_weeks: 8 * 7,   // 56
            // Months (approximation: 30 days per month)
            rel_3_months: 3 * 30, // 90
            rel_6_months: 6 * 30, // 180
            // Year
            rel_1_year: 365,
        };

        // Case 1: selector-based period (HIGHER PRIORITY)
        if (customLastPeriod && PERIOD_DAYS_MAP[customLastPeriod]) {
            return PERIOD_DAYS_MAP[customLastPeriod];
        }

        // Case 2: manual number of days
        if (lastFromCurrentDays && lastFromCurrentDays > 0) {
            return lastFromCurrentDays;
        }

        // Nothing provided
        console.warn(
            "No valid period provided",
            { customLastPeriod, lastFromCurrentDays }
        );
        return null;
    }
}
