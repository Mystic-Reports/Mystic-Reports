# mystic_reports_utils_xlsx/components/formats.py
"""Cell format definitions and conditional format helpers."""

# Sane defaults — proven in BUB reports
SUCCESS_THRESHOLDS = [(0.80, "pct_green"), (0.50, "pct_yellow"), (0, "pct_red")]
FAILURE_THRESHOLDS = [(0.10, "fail_highlight"), (0, "percentage")]


def init_formats(workbook):
    """Create and return all cell formats used by report components."""
    add = workbook.add_format
    return {
        "header": add(
            {
                "bold": True,
                "bg_color": "#4472C4",
                "font_color": "white",
                "border": 1,
                "align": "center",
                "text_wrap": True,
            }
        ),
        "section": add(
            {
                "bold": True,
                "font_size": 12,
                "bg_color": "#4472C4",
                "font_color": "white",
                "bottom": 2,
            }
        ),
        "subsection": add(
            {
                "bold": True,
                "font_size": 11,
                "bg_color": "#D6E4F0",
                "border": 1,
            }
        ),
        "cell": add({"border": 1}),
        "number": add({"border": 1, "num_format": "#,##0"}),
        "float": add({"border": 1, "num_format": "#,##0.0"}),
        "percentage": add({"border": 1, "num_format": "0%"}),
        "total_label": add(
            {
                "bold": True,
                "border": 1,
                "bg_color": "#E2EFDA",
            }
        ),
        "total_number": add(
            {
                "bold": True,
                "border": 1,
                "bg_color": "#E2EFDA",
                "num_format": "#,##0",
            }
        ),
        "placeholder": add(
            {
                "bold": True,
                "font_size": 11,
                "bg_color": "#FFF2CC",
                "font_color": "#7F6000",
                "italic": True,
            }
        ),
        "pct_green": add(
            {
                "border": 1,
                "num_format": "0%",
                "bg_color": "#C6EFCE",
                "font_color": "#006100",
            }
        ),
        "pct_yellow": add(
            {
                "border": 1,
                "num_format": "0%",
                "bg_color": "#FFEB9C",
                "font_color": "#9C5700",
            }
        ),
        "pct_red": add(
            {
                "border": 1,
                "num_format": "0%",
                "bg_color": "#FFC7CE",
                "font_color": "#9C0006",
            }
        ),
        "fail_highlight": add(
            {
                "border": 1,
                "num_format": "0.0%",
                "bg_color": "#FFC7CE",
                "font_color": "#9C0006",
            }
        ),
        "date_cell": add({"num_format": "DD.MM.YYYY"}),
    }


def threshold_format(formats, value, thresholds=None):
    """Pick conditional format based on value vs thresholds.

    thresholds: [(threshold, format_key), ...] checked high-to-low.
    Defaults to SUCCESS_THRESHOLDS (green/yellow/red).
    """
    if thresholds is None:
        thresholds = SUCCESS_THRESHOLDS
    for threshold, fmt_key in thresholds:
        if value >= threshold:
            return formats[fmt_key]
    return formats[thresholds[-1][1]]
