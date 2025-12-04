### Розширення dashboard_item для макетів

При додаванні підтримки GridStack або інших систем макетування, `dashboard_item` розширюється **без зміни віджетів**:

```python
class MysticDashboardItem(models.Model):
    _name = 'mystic.dashboard.item'

    # Існуючі поля...
    dashboard_id = fields.Many2one('mystic.dashboard', required=True, ondelete='cascade')
    item_model = fields.Selection([...])
    item_id = fields.Many2oneReference(model_field='item_model')

    # НОВЕ: конфігурація макету
    layout_config = fields.Json(
        string='Layout Configuration',
        help='Конфігурація позиціонування для різних типів макетів (GridStack, Flexbox, тощо)',
        default=dict,
    )
```

### Приклад структури layout_config для GridStack

```json
{
  "engine": "gridstack",
  "config": {
    "x": 0,
    "y": 0,
    "w": 6,
    "h": 4,
    "minW": 2,
    "minH": 2,
    "maxW": 12,
    "maxH": 10,
    "noResize": false,
    "noMove": false,
    "locked": false
  }
}
```

### Розширення dashboard для вибору типу макету

```python
class MysticDashboard(models.Model):
    _name = 'mystic.dashboard'

    # Існуючі поля...
    name = fields.Char(required=True, translate=True)
    item_ids = fields.One2many('mystic.dashboard.item', 'dashboard_id')

    # НОВЕ: вибір системи макетування
    layout_engine = fields.Selection(
        [
            ('list', 'List Layout (Sequential)'),
            ('grid', 'Grid Layout (GridStack)'),
            ('kanban', 'Kanban Layout (майбутнє)'),
        ],
        default='list',
        required=True,
        string='Layout Engine',
        help='Система макетування для відображення елементів дашборда',
    )

    # НОВЕ: глобальна конфігурація макету
    layout_options = fields.Json(
        string='Layout Options',
        help='Глобальні налаштування макету (кількість колонок, відступи, тощо)',
        default=dict,
    )
```

---
