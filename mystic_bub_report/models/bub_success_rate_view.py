from odoo import fields, models, tools


class MysticBubSuccessRate(models.Model):
    _name = "mystic.bub.success.rate"
    _description = "BUB Success Rate View"
    _auto = False
    _order = "date DESC"

    date = fields.Date(readonly=True)
    unit_id = fields.Many2one("tau.unit", readonly=True)
    drone_type_id = fields.Many2one("bbps.drone.type", readonly=True)
    total_flights = fields.Integer(readonly=True)
    successful_flights = fields.Integer(readonly=True)
    fired_at_flights = fields.Integer(readonly=True)
    failed_flights = fields.Integer(readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(
            """
            CREATE OR REPLACE VIEW %s AS (
                SELECT
                    ROW_NUMBER() OVER () AS id,
                    df.date AS date,
                    df.unit_id AS unit_id,
                    df.drone_type_id AS drone_type_id,
                    1 AS total_flights,
                    CASE WHEN dfr.category = 'success'
                         THEN 1 ELSE 0 END AS successful_flights,
                    CASE WHEN dfr.category = 'fired_at'
                         THEN 1 ELSE 0 END AS fired_at_flights,
                    CASE WHEN dfr.category = 'failure'
                         THEN 1 ELSE 0 END AS failed_flights
                FROM bbps_drone_flight df
                LEFT JOIN bbps_drone_flight_result dfr
                    ON dfr.id = df.result_id
                WHERE df.active = True
            )
        """
            % self._table
        )
