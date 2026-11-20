import {PREDEFINED_PERIOD, periodParams} from "@mystic_reports_dashboard/dashboard/periods";
import {expect, test} from "@odoo/hoot";
import {mockTimeZone} from "@odoo/hoot-mock";

const {DateTime} = luxon;

test("a custom period travels as its bounds in UTC", () => {
    // Kyiv, three hours ahead of UTC in October
    mockTimeZone(+3);
    const config = {
        period: "custom",
        customStart: DateTime.local(2026, 10, 13, 6, 0),
        customEnd: DateTime.local(2026, 10, 14, 6, 0),
        filterType: "date",
    };

    expect(periodParams(config)).toEqual({
        period: "custom",
        filter_type: "date",
        custom_start: "2026-10-13 03:00:00",
        custom_end: "2026-10-14 03:00:00",
    });
});

test("a predefined period travels with its id, any other period by its name alone", () => {
    const stale = {customStart: DateTime.local(2026, 10, 13), periodId: 5};

    expect(periodParams({period: PREDEFINED_PERIOD, periodId: 5})).toEqual({
        period: PREDEFINED_PERIOD,
        filter_type: "datetime",
        period_id: 5,
    });
    expect(periodParams({period: "last_week", ...stale})).toEqual({
        period: "last_week",
        filter_type: "datetime",
    });
});
