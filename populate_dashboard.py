#!/usr/bin/env python3
"""Populate a test dashboard with all available widget types.

This script creates a public dashboard with examples of all widget types:
- Chart widgets (bar, line, pie)
- Simple table widgets
- Pivot table widgets (with date granularity)
- Static text widgets
- Static page break widgets
- Multi-source widgets

Usage:
    python populate_dashboard.py
    python populate_dashboard.py -d my-database
    python populate_dashboard.py -d odoo18-test --drop-existing
"""

import argparse
import logging
import sys

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

_logger = logging.getLogger(__name__)


def get_connection(dbname):
    """Create database connection using Odoo config."""
    try:
        conn = psycopg2.connect(
            dbname=dbname,
            user="odoo18",
            password="odoo",
            host="localhost",
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        return conn
    except psycopg2.OperationalError as e:
        _logger.error(f"Error connecting to database '{dbname}': {e}")
        sys.exit(1)


def get_model_and_field_ids(cursor):
    """Fetch model and field IDs needed for widget configuration."""
    # Get res.partner model
    cursor.execute("SELECT id FROM ir_model WHERE model = 'res.partner' LIMIT 1")
    partner_model_id = cursor.fetchone()[0]

    # Get res.users model
    cursor.execute("SELECT id FROM ir_model WHERE model = 'res.users' LIMIT 1")
    user_model_id = cursor.fetchone()[0]

    # Get res.partner fields
    cursor.execute(
        """
        SELECT f.id, f.name
        FROM ir_model_fields f
        WHERE f.model_id = %s AND f.name IN ('name', 'email', 'country_id', 'create_date')
        """,
        (partner_model_id,),
    )
    partner_fields = {row[1]: row[0] for row in cursor.fetchall()}

    # Get res.users fields
    cursor.execute(
        """
        SELECT f.id, f.name
        FROM ir_model_fields f
        WHERE f.model_id = %s AND f.name IN ('create_date', 'login_date')
        """,
        (user_model_id,),
    )
    user_fields = {row[1]: row[0] for row in cursor.fetchall()}

    return {
        "partner_model_id": partner_model_id,
        "user_model_id": user_model_id,
        "field_name": partner_fields.get("name"),
        "field_email": partner_fields.get("email"),
        "field_country": partner_fields.get("country_id"),
        "field_create_date": partner_fields.get("create_date"),
        "user_create_date": user_fields.get("create_date"),
    }


def populate_test_partners(cursor, count=50):
    """Create test partners with realistic data distribution.

    Creates partners with:
    - Varied countries (5 different countries)
    - Varied creation dates (last 2 years)
    - Realistic names and emails
    """
    import random
    from datetime import datetime, timedelta

    # Get some country IDs
    cursor.execute("""
        SELECT id FROM res_country
        WHERE code IN ('US', 'GB', 'FR', 'DE', 'CA')
        ORDER BY code
        """)
    country_ids = [row[0] for row in cursor.fetchall()]

    if not country_ids:
        _logger.warning(
            "Warning: No countries found, partners will be created without countries"
        )
        country_ids = [None]

    # Sample names and companies
    first_names = [
        "John",
        "Jane",
        "Alice",
        "Bob",
        "Charlie",
        "Diana",
        "Edward",
        "Fiona",
        "George",
        "Hannah",
        "Ivan",
        "Julia",
        "Kevin",
        "Laura",
        "Michael",
    ]
    last_names = [
        "Smith",
        "Johnson",
        "Williams",
        "Brown",
        "Jones",
        "Garcia",
        "Miller",
        "Davis",
        "Rodriguez",
        "Martinez",
        "Wilson",
        "Anderson",
        "Taylor",
    ]
    companies = [
        "Acme Corp",
        "TechStart Inc",
        "Global Solutions",
        "Innovation Labs",
        "Digital Services",
        "Enterprise Group",
        "Smart Systems",
        "Future Tech",
    ]

    base_date = datetime.now()
    partners_created = 0

    for i in range(count):
        # Generate random data
        is_company = random.choice([True, False])

        if is_company:
            name = random.choice(companies) + f" {i}"
        else:
            first = random.choice(first_names)
            last = random.choice(last_names)
            name = f"{first} {last}"

        email = name.lower().replace(" ", ".") + "@example.com"
        country_id = random.choice(country_ids)

        # Random creation date in last 2 years
        days_ago = random.randint(0, 730)
        create_date = base_date - timedelta(days=days_ago)

        # Insert partner
        cursor.execute(
            """
            INSERT INTO res_partner (
                name, email, country_id, is_company, active,
                create_date, write_date, create_uid, write_uid
            )
            VALUES (%s, %s, %s, %s, TRUE, %s, %s, 1, 1)
            """,
            (name, email, country_id, is_company, create_date, create_date),
        )
        partners_created += 1

    return partners_created


def drop_existing_dashboard(cursor, dashboard_name):
    """Drop existing dashboard with the same name."""
    # Find dashboard (name is JSONB field, extract en_US value)
    cursor.execute(
        "SELECT id FROM mystic_dashboard WHERE name->>'en_US' = %s", (dashboard_name,)
    )
    result = cursor.fetchone()
    if result:
        dashboard_id = result[0]
        _logger.info(
            f"Dropping existing dashboard '{dashboard_name}' (ID: {dashboard_id})..."
        )

        # Get all items
        cursor.execute(
            "SELECT item_model, item_id FROM mystic_dashboard_item WHERE dashboard_id = %s",
            (dashboard_id,),
        )
        items = cursor.fetchall()

        # Delete widgets referenced by items
        for item_model, item_id in items:
            if item_model == "mystic.dashboard.widget":
                cursor.execute(
                    "DELETE FROM mystic_dashboard_widget WHERE id = %s", (item_id,)
                )
            elif item_model == "mystic.dashboard.static.widget":
                cursor.execute(
                    "DELETE FROM mystic_dashboard_static_widget WHERE id = %s",
                    (item_id,),
                )
            elif item_model == "mystic.dashboard.multi.widget":
                cursor.execute(
                    "DELETE FROM mystic_dashboard_multi_widget WHERE id = %s",
                    (item_id,),
                )

        # Delete items (should cascade from dashboard deletion, but be explicit)
        cursor.execute(
            "DELETE FROM mystic_dashboard_item WHERE dashboard_id = %s", (dashboard_id,)
        )

        # Delete dashboard
        cursor.execute("DELETE FROM mystic_dashboard WHERE id = %s", (dashboard_id,))
        _logger.info(f"Dropped dashboard and {len(items)} widgets.")


def create_dashboard(cursor, name="Demo Dashboard"):
    """Create a public dashboard."""
    import json

    # name field is translated (JSONB), so wrap in language dict
    name_json = json.dumps({"en_US": name})
    cursor.execute(
        """
        INSERT INTO mystic_dashboard (name, visibility, active, system, create_uid, write_uid, create_date, write_date)
        VALUES (%s::jsonb, 'public', TRUE, FALSE, 1, 1, NOW(), NOW())
        RETURNING id
        """,
        (name_json,),
    )
    return cursor.fetchone()[0]


# flake8: noqa: B950
def create_chart_widget(cursor, name, chart_type, model_id, field_id):
    """Create a chart widget."""
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_widget (
            name, widget_type, chart_type, model_id, model_name, x_axis_field_id,
            y_axis_aggregation, show_legend, show_grid, system,
            create_uid, write_uid, create_date, write_date
        )
        VALUES (%s, 'chart', %s, %s, 'res.partner', %s, 'count', TRUE, TRUE, FALSE, 1, 1, NOW(), NOW())
        RETURNING id
        """,
        (name, chart_type, model_id, field_id),
    )
    return cursor.fetchone()[0]


def create_simple_table_widget(cursor, name, model_id, field_ids):
    """Create a simple table widget with field configuration."""
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_widget (
            name, widget_type, table_mode, model_id, model_name, system,
            create_uid, write_uid, create_date, write_date
        )
        VALUES (%s, 'table', 'simple', %s, 'res.partner', FALSE, 1, 1, NOW(), NOW())
        RETURNING id
        """,
        (name, model_id),
    )
    widget_id = cursor.fetchone()[0]

    # Add table fields
    for seq, field_id in enumerate(field_ids, start=1):
        cursor.execute(
            """
            INSERT INTO mystic_dashboard_widget_table_field (
                widget_id, field_id, sequence, create_uid, write_uid, create_date, write_date
            )
            VALUES (%s, %s, %s, 1, 1, NOW(), NOW())
            """,
            (widget_id, field_id, seq * 10),
        )

    return widget_id


# flake8: noqa: B950
def create_pivot_widget(cursor, name, model_id, fields):
    """Create a pivot table widget with dimensions and measures."""
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_widget (
            name, widget_type, table_mode, model_id, model_name,
            pivot_col_field_id, pivot_col_date_granularity,
            system, create_uid, write_uid, create_date, write_date
        )
        VALUES (%s, 'table', 'pivot', %s, 'res.partner', %s, 'month', FALSE, 1, 1, NOW(), NOW())
        RETURNING id
        """,
        (name, model_id, fields["field_create_date"]),
    )
    widget_id = cursor.fetchone()[0]

    # Add pivot dimensions (country + date with granularity)
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_widget_pivot_dimension (
            widget_id, field_id, date_granularity, sequence,
            create_uid, write_uid, create_date, write_date
        )
        VALUES
            (%s, %s, NULL, 10, 1, 1, NOW(), NOW()),
            (%s, %s, 'quarter', 20, 1, 1, NOW(), NOW())
        """,
        (widget_id, fields["field_country"], widget_id, fields["field_create_date"]),
    )

    # Add pivot measure (count)
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_widget_pivot_measure (
            widget_id, aggregation, sequence, create_uid, write_uid, create_date, write_date
        )
        VALUES (%s, 'count', 10, 1, 1, NOW(), NOW())
        """,
        (widget_id,),
    )

    return widget_id


def create_static_text_widget(cursor, name, content, text_style="heading_1"):
    """Create a static text widget."""
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_static_widget (
            name, static_type, text_content, text_style, text_align, show_background,
            system, create_uid, write_uid, create_date, write_date
        )
        VALUES (%s, 'text', %s, %s, 'left', FALSE, FALSE, 1, 1, NOW(), NOW())
        RETURNING id
        """,
        (name, content, text_style),
    )
    return cursor.fetchone()[0]


def create_page_break_widget(cursor, name="Page Break"):
    """Create a page break widget."""
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_static_widget (
            name, static_type, system,
            create_uid, write_uid, create_date, write_date
        )
        VALUES (%s, 'page_break', FALSE, 1, 1, NOW(), NOW())
        RETURNING id
        """,
        (name,),
    )
    return cursor.fetchone()[0]


# flake8: noqa: B950
def create_multi_widget(cursor, name, data_sources):
    """Create a multi-source widget.

    Args:
        cursor: Database cursor
        name: Widget name
        data_sources: List of dicts with keys: label, model_id, model_name, date_field_id, aggregation, chart_type, y_axis_position, y_axis_label
    """
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_multi_widget (
            name, x_axis_interval, show_legend, show_grid,
            system, create_uid, write_uid, create_date, write_date
        )
        VALUES (%s, 'month', TRUE, TRUE, FALSE, 1, 1, NOW(), NOW())
        RETURNING id
        """,
        (name,),
    )
    widget_id = cursor.fetchone()[0]

    # Add data sources
    for seq, source in enumerate(data_sources, start=1):
        cursor.execute(
            """
            INSERT INTO mystic_dashboard_multi_widget_data_source (
                multi_widget_id, label, model_id, model_name, date_field_id,
                aggregation, chart_type, y_axis_position, y_axis_label, sequence,
                create_uid, write_uid, create_date, write_date
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, 1, NOW(), NOW())
            """,
            (
                widget_id,
                source["label"],
                source["model_id"],
                source["model_name"],
                source["date_field_id"],
                source["aggregation"],
                source["chart_type"],
                source["y_axis_position"],
                source["y_axis_label"],
                seq * 10,
            ),
        )

    return widget_id


def create_dashboard_item(
    cursor, dashboard_id, widget_model, widget_id, sequence, size="4"
):
    """Create a dashboard item linking a widget to the dashboard."""
    cursor.execute(
        """
        INSERT INTO mystic_dashboard_item (
            dashboard_id, item_model, item_id, sequence, size,
            create_uid, write_uid, create_date, write_date
        )
        VALUES (%s, %s, %s, %s, %s, 1, 1, NOW(), NOW())
        RETURNING id
        """,
        (dashboard_id, widget_model, widget_id, sequence, size),
    )
    return cursor.fetchone()[0]


def populate_dashboard(
    dbname,
    dashboard_name="All Widgets Demo",
    drop_existing=False,
    populate_partners=True,
    partner_count=50,
):
    """Main function to populate the dashboard."""
    _logger.info(f"Connecting to database: {dbname}")
    conn = get_connection(dbname)
    cursor = conn.cursor()

    try:
        # Drop existing if requested
        if drop_existing:
            drop_existing_dashboard(cursor, dashboard_name)

        # Populate test partners if requested
        if populate_partners:
            _logger.info(f"Creating {partner_count} test partners...")
            created = populate_test_partners(cursor, partner_count)
            _logger.info(f"✓ Created {created} test partners")

        # Get model and field IDs
        _logger.info("Fetching model and field references...")
        fields = get_model_and_field_ids(cursor)

        # Create dashboard
        _logger.info(f"Creating dashboard: {dashboard_name}")
        dashboard_id = create_dashboard(cursor, dashboard_name)

        sequence = 10
        widgets_created = []

        # 1. Chart widgets
        _logger.info("Creating chart widgets...")
        for chart_type in ["bar", "line", "pie"]:
            widget_id = create_chart_widget(
                cursor,
                f"Partners by Country ({chart_type.title()})",
                chart_type,
                fields["partner_model_id"],
                fields["field_country"],
            )
            create_dashboard_item(
                cursor, dashboard_id, "mystic.dashboard.widget", widget_id, sequence
            )
            widgets_created.append(f"{chart_type} chart")
            sequence += 10

        # 2. Simple table widget
        _logger.info("Creating simple table widget...")
        widget_id = create_simple_table_widget(
            cursor,
            "Partner Contact List",
            fields["partner_model_id"],
            [fields["field_name"], fields["field_email"], fields["field_country"]],
        )
        create_dashboard_item(
            cursor, dashboard_id, "mystic.dashboard.widget", widget_id, sequence
        )
        widgets_created.append("simple table")
        sequence += 10

        # 3. Pivot table widget
        _logger.info("Creating pivot table widget...")
        widget_id = create_pivot_widget(
            cursor, "Partners by Country × Quarter", fields["partner_model_id"], fields
        )
        create_dashboard_item(
            cursor, dashboard_id, "mystic.dashboard.widget", widget_id, sequence
        )
        widgets_created.append("pivot table")
        sequence += 10

        # 4. Static text widget
        _logger.info("Creating static text widget...")
        widget_id = create_static_text_widget(
            cursor, "Section Header", "<h1>Dashboard Analytics</h1>", "heading_1"
        )
        create_dashboard_item(
            cursor, dashboard_id, "mystic.dashboard.static.widget", widget_id, sequence
        )
        widgets_created.append("text widget")
        sequence += 10

        # 5. Page break widget
        _logger.info("Creating page break widget...")
        widget_id = create_page_break_widget(cursor)
        create_dashboard_item(
            cursor, dashboard_id, "mystic.dashboard.static.widget", widget_id, sequence
        )
        widgets_created.append("page break")
        sequence += 10

        # 6. Multi-source widget
        _logger.info("Creating multi-source widget...")
        multi_data_sources = [
            {
                "label": "Partner Growth",
                "model_id": fields["partner_model_id"],
                "model_name": "res.partner",
                "date_field_id": fields["field_create_date"],
                "aggregation": "count",
                "chart_type": "bar",
                "y_axis_position": "left",
                "y_axis_label": "Partners",
            },
            {
                "label": "User Registrations",
                "model_id": fields["user_model_id"],
                "model_name": "res.users",
                "date_field_id": fields["user_create_date"],
                "aggregation": "count",
                "chart_type": "line",
                # Fewer than partners: on a scale of their own
                "y_axis_position": "right",
                "y_axis_label": "Users",
            },
        ]
        widget_id = create_multi_widget(
            cursor,
            "Growth Metrics Over Time",
            multi_data_sources,
        )
        create_dashboard_item(
            cursor, dashboard_id, "mystic.dashboard.multi.widget", widget_id, sequence
        )
        widgets_created.append("multi-widget")

        _logger.info(
            f"\n✓ Successfully created dashboard '{dashboard_name}' (ID: {dashboard_id})"
        )
        _logger.info(f"✓ Added {len(widgets_created)} widgets:")
        for widget in widgets_created:
            _logger.info(f"  - {widget}")

        cursor.close()
        conn.close()

    except Exception as e:
        _logger.error(f"\n✗ Error creating dashboard: {e}")
        cursor.close()
        conn.close()
        sys.exit(1)


def main():
    """Parse arguments and run population script."""
    parser = argparse.ArgumentParser(
        description="Populate a test dashboard with all widget types"
    )
    parser.add_argument(
        "-d",
        "--database",
        default="odoo18-odood-test",
        help="Database name (default: odoo18-odood-test)",
    )
    parser.add_argument(
        "--drop-existing",
        action="store_true",
        help="Drop existing dashboard with the same name before creating",
    )
    parser.add_argument(
        "--name",
        default="All Widgets Demo",
        help="Dashboard name (default: All Widgets Demo)",
    )
    parser.add_argument(
        "--no-partners",
        action="store_true",
        help="Skip creating test partners (use existing data)",
    )
    parser.add_argument(
        "--partner-count",
        type=int,
        default=50,
        help="Number of test partners to create (default: 50)",
    )

    args = parser.parse_args()

    populate_dashboard(
        args.database,
        args.name,
        args.drop_existing,
        populate_partners=not args.no_partners,
        partner_count=args.partner_count,
    )


if __name__ == "__main__":
    main()
