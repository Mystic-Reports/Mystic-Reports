# License OPL-1

from odoo.tools.safe_eval import safe_eval

from .listed_groups import excluding, is_folded, is_others

# Always offered: Odoo draws a sensible default for each of them. Any other
# type is offered when the model defines a view of it (a kanban, a map, ...):
# its default would not be worth showing
BASE_VIEWS = ("list", "form", "pivot", "graph")
# Not views to switch to
NOT_SWITCHABLE = ("search", "qweb")
# Odoo's own view types in their usual order; a model's other types follow,
# alphabetically
STANDARD_ORDER = ("list", "kanban", "form", "calendar", "pivot", "graph", "activity")
# Records are shown as the widget counted them, so nothing may narrow them
READ_ONLY = {"create": False, "edit": False, "delete": False}


def drill_value(raw_value, ranges):
    """A grouped value as a widget's data carry it for a drill-down, read
    back by `group_domain`: a date's group as its interval, since its label
    cannot be searched, and a record as ``[id, name]``, JSON having no
    tuples.

    :param ranges: the intervals of the slot's date groups
        (`Slot.date_ranges`)
    """
    bounds = ranges.get(raw_value) if isinstance(raw_value, str) else None
    if bounds:
        return bounds
    return list(raw_value) if isinstance(raw_value, tuple) else raw_value


def group_domain(field_name, value):
    """Domain of the records in one group of ``field_name``, the group given
    as a widget's data carry it for a drill-down: the Others group, a group
    a set line folds values into, a date's interval (its label cannot be
    searched), a record as ``[id, name]``, or the value itself, ``False``
    for the records without one."""
    if is_others(value):
        return excluding(field_name, value["others_of"])
    if is_folded(value):
        return [(field_name, "in", value["group_of"])]
    if isinstance(value, dict):
        return [(field_name, ">=", value["from"]), (field_name, "<", value["to"])]
    if isinstance(value, list | tuple):
        return [(field_name, "=", value[0])]
    return [(field_name, "=", value)]


def drilldown_action(env, model, domain, name, view_type=None, view_context=None):
    """A window action on the records behind a widget's figure.

    The model's own window action when it has exactly one — its views in
    their order, its search view with its filters — made read-only and
    pointed at the records; otherwise a plain action with every view the
    model is worth looking at in. Refused to a user who may not read the
    model: every drill-down and dataset action is built here.

    :param env: environment of the user drilling down
    :param str model: the records' model
    :param list domain: the records
    :param str name: the action's title
    :param str view_type: the view to open first, added when the action
        has none of that type
    :param dict view_context: context keys the opened view reads, such as
        a pivot's ``pivot_row_groupby`` or a graph's ``graph_mode``
    :raise AccessError: when the user may not read the model
    """
    env[model].check_access("read")
    actions = (
        env["ir.actions.act_window"]
        .sudo()
        .search([("res_model", "=", model), ("binding_model_id", "=", False)])
    )
    if len(actions) == 1:
        action = actions._get_action_dict()
        try:
            context = safe_eval(
                action["context"] or "{}", actions._get_eval_context(actions)
            )
        except Exception:
            # A context naming what only a record's button provides, such as
            # active_id: the records are shown without it
            context = {}
        # A default filter would hide some of the records counted
        context = {
            k: v for k, v in context.items() if not k.startswith("search_default_")
        }
        # Without an id or a path the client keeps this domain on reload and
        # on coming back to the page, instead of loading the model's action
        # afresh: it puts either in the page's address, and reads it back
        action.pop("id", None)
        action.pop("xml_id", None)
        action.pop("path", None)
    else:
        defined = set(
            env["ir.ui.view"]
            .sudo()
            .search([("model", "=", model), ("type", "not in", NOT_SWITCHABLE)])
            .mapped("type")
        )
        offered = defined | set(BASE_VIEWS)
        types = [v for v in STANDARD_ORDER if v in offered]
        types += sorted(offered - set(STANDARD_ORDER))
        action = {
            "type": "ir.actions.act_window",
            "res_model": model,
            "view_mode": ",".join(types),
            "views": [(False, view_type) for view_type in types],
            "limit": 80,
        }
        context = {}
    if view_type:
        views = [view for view in action["views"] if view[1] != view_type]
        first = next(
            (view for view in action["views"] if view[1] == view_type),
            (False, view_type),
        )
        action["views"] = [first, *views]
        action["view_mode"] = ",".join(view[1] for view in action["views"])
    action.update(
        name=name,
        domain=domain,
        target="current",
        context={**context, **(view_context or {}), **READ_ONLY},
    )
    return action
