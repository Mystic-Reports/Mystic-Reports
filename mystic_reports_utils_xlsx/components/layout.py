# mystic_reports_utils_xlsx/components/layout.py
"""Side-by-side layout for rendering two items on the same row."""


def render_row_pair(ctx, left_fn, right_fn, col_offset=8):
    """Render left_fn and right_fn side by side.

    left_fn(ctx): renders at current col_offset (0)
    right_fn(ctx): renders at col_offset
    Row advances to max of both.
    """
    saved_row = ctx._row
    ctx._col_offset = 0
    left_fn(ctx)
    left_end = ctx._row

    ctx._row = saved_row
    ctx._col_offset = col_offset
    right_fn(ctx)
    right_end = ctx._row

    ctx._row = max(left_end, right_end)
    ctx._col_offset = 0
