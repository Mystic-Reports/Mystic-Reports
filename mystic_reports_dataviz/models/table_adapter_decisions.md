# Pivot Table Date Granularity & Sorting

## Temporal Data Handling

Odoo's `read_group` with date granularity (e.g., `date:month`, `date:quarter`) handles both sorting and display formatting. By passing `orderby` parameter to `read_group`, Odoo sorts results chronologically by the underlying date values, eliminating the need for custom sorting logic.

## Grammatical Case for Month Names

Babel provides two month name formats: `MMMM` (genitive: "жовтня") for dates within sentences, and `LLLL` (nominative: "жовтень") for standalone display. Pivot headers show months independently, requiring nominative case in inflected languages like Ukrainian.

Odoo's default `READ_GROUP_DISPLAY_FORMAT` uses `MMMM yyyy` for months, producing incorrect grammatical case. We patch this constant at module initialization to use `LLLL yyyy` instead, applying the fix globally for all pivot tables.

## Implementation

The module patches `odoo.models.READ_GROUP_DISPLAY_FORMAT['month']` from `'MMMM yyyy'` to `'LLLL yyyy'` during initialization. Sorting is handled by passing `orderby=",".join(groupby)` to `read_group`, which sorts by underlying date values regardless of display format.
