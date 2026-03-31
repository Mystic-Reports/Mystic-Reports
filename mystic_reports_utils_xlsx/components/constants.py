# mystic_reports_utils_xlsx/components/constants.py
"""Chart and layout constants for XLSX report components."""

CHART_COLORS = [
    "#4472C4",
    "#ED7D31",
    "#A5A5A5",
    "#FFC000",
    "#5B9BD5",
    "#70AD47",
    "#264478",
    "#9B57A0",
    "#43682B",
    "#BF8F00",
    "#E74C3C",
    "#3498DB",
    "#2ECC71",
    "#F39C12",
    "#8E44AD",
    "#1ABC9C",
]

CHART_WIDTH = 960
CHART_HEIGHT = 500
CHART_ROWS = (CHART_HEIGHT // 15) + 2

MONTHS_UA = {
    "January": "Січень",
    "February": "Лютий",
    "March": "Березень",
    "April": "Квітень",
    "May": "Травень",
    "June": "Червень",
    "July": "Липень",
    "August": "Серпень",
    "September": "Вересень",
    "October": "Жовтень",
    "November": "Листопад",
    "December": "Грудень",
}

# Maps dashboard period presets to computation modes.
PERIOD_MAP = {
    "last_month": "daily",
    "this_year": "weekly",
}
