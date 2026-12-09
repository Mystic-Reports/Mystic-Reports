from datetime import timedelta

from odoo import fields, models
from odoo.exceptions import AccessError

from ..tools.date_groups import empty_date_groups
from ..tools.listed_groups import (
    group_key,
    group_value,
    is_folded,
    is_others,
    lists_groups,
)
from ..tools.settings import ListedGroup, Slot


class MysticDashboardWidgetSlots(models.Model):
    """What the chart and the pivot table share of their slots: the model a
    grouping field refers to, a slot built from the widget's configuration,
    the dates without records, and the labels of the groups."""

    # A file per type of widget (`mystic.dashboard.widget`)
    # pylint: disable-next=consider-merging-classes-inherited
    _inherit = "mystic.dashboard.widget"

    # -------------------------------------------------------------------------
    # FIELDS
    # -------------------------------------------------------------------------

    show_empty_dates = fields.Boolean(
        default=True,
        help="Show the dates without records too, as zero: every interval of "
        "the period up to now, and, grouped by another date than the period's, "
        "up to the dates found outside it. On a chart, for a date on the "
        "axis, and for a date series of bars side by side; in a pivot table, "
        "for a date in the columns or as the only row dimension.",
    )

    # -------------------------------------------------------------------------
    # COMPUTES
    # -------------------------------------------------------------------------

    def _relation_model(self, field):
        """The model a relational field refers to, or an empty record."""
        relation = (field.relation or "").strip()
        if not relation:
            return self.env["ir.model"]
        return self.env["ir.model"].sudo().search([("model", "=", relation)], limit=1)

    # -------------------------------------------------------------------------
    # DATA
    # -------------------------------------------------------------------------

    def _read_display_values(self, slot, raws):
        """A slot's display field read at once for every record among some of
        its grouped values, as the user: ``{record id: value}``. An archived
        record is read too, since its group is shown as the others are. A
        record they cannot read is left out and keeps its name."""
        if not slot.display_field:
            return {}
        ids = {
            raw[0]
            for raw in raws
            if isinstance(raw, (list, tuple))
            and len(raw) == 2
            and isinstance(raw[0], int)
        }
        if not ids:
            return {}
        try:
            rows = (
                self.env[slot.relation]
                .with_context(active_test=False)
                .search_read([("id", "in", list(ids))], [slot.display_field])
            )
        except AccessError:
            return {}
        return {row["id"]: row[slot.display_field] for row in rows}

    @staticmethod
    def _custom_display(raw_value, display_values):
        """A grouped record's display field value, from those read for its
        slot; ``None`` when it has none."""
        if isinstance(raw_value, (list, tuple)) and len(raw_value) == 2:
            value = display_values.get(raw_value[0])
            if value:
                return str(value).strip()
        return None

    def _label_group_value(self, raw_value, label, field_type):
        """Final label for one grouped value.

        A boolean is never unset — Odoo reads NULL as False — so its False is
        "No" rather than a missing value. Emptiness elsewhere is tested by
        identity, not truthiness: a dimension grouped on a number has a
        legitimate 0, and ``0 == False`` in Python.
        """
        if field_type == "boolean":
            return self.env._("Yes") if raw_value else self.env._("No")
        if label is False or label is None or label == "":
            return self.env._("Not set")
        return label

    def _get_display_value(self, raw_value, slot, display_values):
        """The label of one grouped value of a slot.

        :param display_values: the slot's display field values, from
            ``_read_display_values``
        """
        if is_others(raw_value):
            return slot.others_label or self.env._("Others")
        if is_folded(raw_value):
            return raw_value["label"]

        # A name the group set gives the group replaces whatever the field
        # or the display field would say
        key = group_key(raw_value)
        label = slot.labels.get(key)
        if label:
            return label

        custom = self._custom_display(raw_value, display_values)
        if custom:
            result = custom
        else:
            serialized = self._serialize_value(raw_value)
            result = self._get_field_label(self.model_name, slot.field_name, serialized)

        field = self.env[self.model_name]._fields.get(slot.field_name)
        result = self._label_group_value(
            raw_value, result, field.type if field else None
        )

        return result

    def _slot(
        self,
        field,
        policy,
        group_set,
        others_label,
        granularity=None,
        title=None,
        display_field=None,
    ):
        """The slot grouping by a field, from the settings a widget has for
        it: the policy as it applies to the field, the listed groups in the
        set's order, and the names and colours the set gives them. An empty
        set lists nothing, so the groups are shown as found. A line of
        several values is one folded group.

        :param field: the ir.model.fields record grouped by, read as
            superuser
        :param group_set: the dataviz.group.set listing its groups, read as
            superuser, or an empty recordset
        :param granularity: a date's interval, or a false value
        :param title: the slot's header; without one, the field's name
        :param display_field: the ir.model.fields record of the related
            model labelling the groups. One left over from another model is
            dropped: looked up by id there, it would label wrongly.
        """
        listed, colors, labels = [], {}, {}
        if lists_groups(field, policy) and group_set:
            for line, raws, _total in group_set.sudo()._line_values():
                if not raws:
                    continue
                if line._is_folded():
                    raw = {
                        "group_of": [group_value(r) for r in raws],
                        "label": line.label or line.name,
                    }
                    entry = ListedGroup(
                        values=tuple(raw["group_of"]),
                        raw=raw,
                        key=f"__group__{line.id}",
                    )
                else:
                    entry = ListedGroup.of(raws[0])
                listed.append(entry)
                if line.color:
                    colors[entry.key] = line.color
                if line.label:
                    labels[entry.key] = line.label
        return Slot(
            field_name=field.name,
            granularity=granularity or None,
            label=title or field.field_description,
            relation=field.relation or None,
            display_field=(
                display_field.name
                if display_field and display_field.model == field.relation
                else None
            ),
            groups_policy=(
                policy if lists_groups(field, policy) and listed else "found"
            ),
            listed=tuple(listed),
            others_label=others_label or "",
            labels=labels,
            colors=colors,
        )

    def _empty_dates_period(self):
        """The period the dates without records are drawn over, when the
        widget draws them: its period filter's, or None without one."""
        # Without a date field, its period filters nothing
        if self.show_empty_dates and self.sudo().date_field_id:
            return self._period_bounds()
        return None

    def _empty_date_groups(self, model, slot, ranges, settings):
        """The groups of a date slot for the intervals no record falls in,
        when the settings show them; their intervals are added to
        ``ranges``.

        They run over the widget's period, up to now, when it filters by one,
        records or not, and from the first interval found to the last: a date
        other than the one the period filters may fall outside it, though
        most follow it (a flight's day, its moment filtered).

        :param ranges: the intervals of the slot's groups found, from
            ``Slot.date_ranges``
        :param settings: the widget's, a chart's or a pivot's
        """
        field = model._fields.get(slot.field_name)
        if not (
            settings.show_empty_dates and field and field.type in ("date", "datetime")
        ):
            return []
        groupby = slot.groupby
        is_date = field.type == "date"
        try:
            if is_date:
                moments = [fields.Date.to_date(b["from"]) for b in ranges.values()]
            else:
                moments = [
                    self._utc_to_user_datetime(fields.Datetime.to_datetime(b["from"]))
                    for b in ranges.values()
                ]
        except ValueError:
            # A year before 1000 is bounded without its leading zero
            # ("202-05-01") and does not read back: a mistyped date, stretching
            # the range past what is filled anyway
            return []
        bounds = settings.period_bounds
        if bounds:
            now = self._utc_to_user_datetime(fields.Datetime.now())
            start = bounds[0]
            end = min(bounds[1] - timedelta(microseconds=1), now)
            if is_date:
                start, end = start.date(), end.date()
            if start <= end:
                moments += [start, end]
        if not moments:
            return []
        filled = [
            group
            for group in empty_date_groups(model, groupby, min(moments), max(moments))
            if group[groupby] not in ranges
        ]
        ranges.update(slot.date_ranges(filled))
        return filled
