# Mystic Reports - Locale Fixes

Fixes Ukrainian grammatical case in Odoo's `read_group` month formatting.

## Problem

Odoo uses `MMMM yyyy` (genitive case) for month grouping in Ukrainian:
- **Incorrect**: "квітня 2025"
- **Correct**: "квітень 2025"

## Solution

Replaces `MMMM` → `LLLL` (nominative case) for standalone months only.

Preserves genitive when day precedes month:
- "квітень 2025" (standalone) ✓
- "15 квітня 2025" (with day) ✓

## Scope

**Affects**: `read_group()` with `date:month` granularity only.

**Does NOT affect**: Normal date fields, forms, pickers, or other formatting.

## Technical Details

Patches `READ_GROUP_DISPLAY_FORMAT["month"]` at module load time.

Odoo applies this format in `read_group()` (models.py:2627-2635):
```python
label = babel.dates.format_date(
    value, format=READ_GROUP_DISPLAY_FORMAT[granularity], locale=locale
)
```

Thread-safe: Applied once during initialization.

## References

- [Babel ICU patterns](http://babel.pocoo.org/en/latest/dates.html#date-fields)
- [Odoo READ_GROUP_DISPLAY_FORMAT](https://github.com/odoo/odoo/blob/18.0/odoo/models.py#L379-L395)
