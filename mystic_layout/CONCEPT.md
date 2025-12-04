# Приклад реалізації: GridStack макети

## Сценарій використання

Користувач створює дашборд з віджетами, які можуть вільно переміщуватися та змінювати розмір у 2D-сітці.

### Крок 1: Дашборд налаштовується на використання GridStack

```python
dashboard = env['mystic.dashboard'].create({
    'name': 'Аналітична панель продажів',
    'layout_engine': 'grid',
    'layout_options': {
        'columns': 12,
        'cellHeight': 80,
        'margin': 10,
        'float': True,
    },
})
```

### Крок 2: Додавання віджетів через dashboard_item

```python
# Віджет створюється незалежно
sales_chart = env['mystic.dashboard.widget'].create({
    'name': 'Продажі за місяцями',
    'widget_type': 'chart',
    'chart_type': 'line',
    # ... інші налаштування візуалізації
})

# dashboard_item зв'язує віджет з дашбордом та зберігає конфігурацію макету
dashboard_item = env['mystic.dashboard.item'].create({
    'dashboard_id': dashboard.id,
    'item_model': 'mystic.dashboard.widget',
    'item_id': sales_chart.id,
    'sequence': 10,
    'layout_config': {
        'engine': 'gridstack',
        'config': {
            'x': 0,      # стовпець
            'y': 0,      # рядок
            'w': 6,      # ширина (половина сітки)
            'h': 4,      # висота
            'minW': 3,
            'minH': 2,
        }
    },
})
```

### Крок 3: Frontend отримує дані через єдиний метод

```python
# Метод на моделі mystic.dashboard
def get_dashboard_data(self):
    """Повернути всі дані дашборда для frontend рендерингу."""
    self.ensure_one()

    items_data = []
    for item in self.item_ids:
        # Отримати дані віджета
        widget = self.env[item.item_model].browse(item.item_id)
        widget_data = widget.get_widget_data() if widget.exists() else {}

        # Додати метадані з dashboard_item
        items_data.append({
            'id': item.id,
            'sequence': item.sequence,
            'size': item.size,
            'layout_config': item.layout_config,
            'widget_data': widget_data,
        })

    return {
        'name': self.name,
        'layout_engine': self.layout_engine,
        'layout_options': self.layout_options,
        'items': items_data,
    }
```

### Крок 4: Frontend рендерить відповідно до layout_engine

```javascript
// Псевдокод OWL компонента
export class DashboardView extends Component {
    setup() {
        this.state = useState({ dashboardData: null });

        onWillStart(async () => {
            const data = await this.orm.call(
                'mystic.dashboard',
                'get_dashboard_data',
                [this.props.dashboardId]
            );
            this.state.dashboardData = data;
        });
    }

    get layoutComponent() {
        // Вибір компонента рендерингу на основі layout_engine
        switch (this.state.dashboardData.layout_engine) {
            case 'grid':
                return GridStackLayout;
            case 'list':
                return ListLayout;
            case 'kanban':
                return KanbanLayout;
            default:
                return ListLayout;
        }
    }
}
```

```xml
<!-- OWL template -->
<t t-name="DashboardView">
    <div class="dashboard-container">
        <t t-component="layoutComponent"
           t-props="{
               items: state.dashboardData.items,
               options: state.dashboardData.layout_options
           }" />
    </div>
</t>
```

### GridStack компонент (спрощений приклад)

```javascript
export class GridStackLayout extends Component {
    setup() {
        this.gridstackInstance = null;

        onMounted(() => {
            this.gridstackInstance = GridStack.init({
                column: this.props.options.columns || 12,
                cellHeight: this.props.options.cellHeight || 80,
                margin: this.props.options.margin || 10,
                float: this.props.options.float || true,
            });

            this.loadItems();
        });
    }

    loadItems() {
        this.props.items.forEach(item => {
            const gridConfig = item.layout_config?.config || {};

            // Додавання елемента до GridStack з конфігурацією з dashboard_item
            this.gridstackInstance.addWidget({
                x: gridConfig.x,
                y: gridConfig.y,
                w: gridConfig.w,
                h: gridConfig.h,
                minW: gridConfig.minW,
                minH: gridConfig.minH,
                content: this.renderWidget(item.widget_data),
            });
        });
    }

    renderWidget(widgetData) {
        // Рендеринг віджета відповідно до його типу
        switch (widgetData.widget_type) {
            case 'chart':
                return `<ChartWidget data="${JSON.stringify(widgetData)}" />`;
            case 'table':
                return `<TableWidget data="${JSON.stringify(widgetData)}" />`;
            case 'text_line':
                return `<TextWidget data="${JSON.stringify(widgetData)}" />`;
            default:
                return '<div>Unknown widget type</div>';
        }
    }

    async onDragStop(event, element) {
        // Зберегти нову позицію після переміщення
        const itemId = element.getAttribute('data-item-id');
        const newConfig = {
            x: element.gridstackNode.x,
            y: element.gridstackNode.y,
            w: element.gridstackNode.w,
            h: element.gridstackNode.h,
        };

        await this.orm.write('mystic.dashboard.item', [parseInt(itemId)], {
            layout_config: {
                engine: 'gridstack',
                config: newConfig,
            }
        });
    }
}
```

### Ключові моменти реалізації

1. **Дашборд не знає про GridStack** — він тільки встановлює `layout_engine = 'grid'`
2. **Віджет не знає про GridStack** — він повертає свої дані через `get_widget_data()`
3. **dashboard_item зберігає конфігурацію GridStack** — це його відповідальність як "роздільного шару"
4. **Frontend вибирає компонент рендерингу** на основі `layout_engine`

**Результат:** можна легко замінити GridStack на іншу систему макетування (Flexbox, CSS Grid, Masonry) без зміни коду віджетів чи дашборда.

---

# Шаблони макетів: повторне використання структур

## Концепція шаблонів

**Проблема:** користувач створив ідеальне розташування віджетів на одному дашборді і хоче використати ту саму структуру для інших дашбордів без ручного перетягування кожного елемента.

**Рішення:** система **шаблонів макетів** (Layout Templates) — попередньо визначені структури з "слотами" (placeholders), куди можна вставляти конкретні віджети.

## Детальна діаграма з шаблонами

```mermaid
graph TB
    subgraph "Користувач створює шаблон"
        TemplateCreator[Користувач<br/>у редакторі шаблонів]
        TemplateCreator -->|1. Малює прямокутники<br/>на canvas| Canvas[Canvas редактор<br/>GridStack]
        Canvas -->|2. Зберігає структуру| LayoutTemplate[mystic.dashboard.layout.template<br/>Шаблон: Виконавча панель]
        LayoutTemplate -->|slot_ids| Slot1[Slot 1<br/>x:0, y:0, w:12, h:3<br/>Великий графік зверху]
        LayoutTemplate -->|slot_ids| Slot2[Slot 2<br/>x:0, y:3, w:4, h:4<br/>Ліва колонка]
        LayoutTemplate -->|slot_ids| Slot3[Slot 3<br/>x:4, y:3, w:4, h:4<br/>Центральна колонка]
        LayoutTemplate -->|slot_ids| Slot4[Slot 4<br/>x:8, y:3, w:4, h:4<br/>Права колонка]
    end

    subgraph "Користувач застосовує шаблон"
        Dashboard1[Dashboard A<br/>Продажі]
        Dashboard2[Dashboard B<br/>Фінанси]

        Dashboard1 -.->|layout_template_id<br/>використовує шаблон| LayoutTemplate
        Dashboard2 -.->|layout_template_id<br/>використовує шаблон| LayoutTemplate

        Dashboard1 -->|item_ids| Item1A[Item 1A<br/>layout_slot_id: Slot1]
        Dashboard1 -->|item_ids| Item2A[Item 2A<br/>layout_slot_id: Slot2]
        Dashboard1 -->|item_ids| Item3A[Item 3A<br/>layout_slot_id: Slot3]

        Item1A -->|item_id| WidgetSales[Widget: Продажі<br/>за місяцями]
        Item2A -->|item_id| WidgetTop[Widget: Топ<br/>товарів]
        Item3A -->|item_id| WidgetRegions[Widget: По<br/>регіонах]

        Dashboard2 -->|item_ids| Item1B[Item 1B<br/>layout_slot_id: Slot1]
        Dashboard2 -->|item_ids| Item2B[Item 2B<br/>layout_slot_id: Slot2]

        Item1B -->|item_id| WidgetRevenue[Widget: Виторг]
        Item2B -->|item_id| WidgetExpenses[Widget: Витрати]
    end

    style TemplateCreator fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style Canvas fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style LayoutTemplate fill:#fff9c4,stroke:#f57f17,stroke-width:3px,stroke-dasharray: 5 5
    style Slot1 fill:#fff9c4,stroke:#f57f17,stroke-width:2px,stroke-dasharray: 5 5
    style Slot2 fill:#fff9c4,stroke:#f57f17,stroke-width:2px,stroke-dasharray: 5 5
    style Slot3 fill:#fff9c4,stroke:#f57f17,stroke-width:2px,stroke-dasharray: 5 5
    style Slot4 fill:#fff9c4,stroke:#f57f17,stroke-width:2px,stroke-dasharray: 5 5
    style Dashboard1 fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    style Dashboard2 fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    style Item1A fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style Item2A fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style Item3A fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style Item1B fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style Item2B fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style WidgetSales fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style WidgetTop fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style WidgetRegions fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style WidgetRevenue fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style WidgetExpenses fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
```

## Структура моделей для шаблонів

#### 1. mystic.dashboard.layout.template — Шаблон макету

```python
class DashboardLayoutTemplate(models.Model):
    """Шаблон макету для повторного використання структур дашбордів.

    Користувачі створюють шаблони в окремому редакторі, визначаючи
    розташування "слотів" (placeholders) для майбутніх віджетів.
    """
    _name = 'mystic.dashboard.layout.template'
    _description = 'Dashboard Layout Template'
    _order = 'name'

    name = fields.Char(
        required=True,
        translate=True,
        string='Назва шаблону',
        help='Наприклад: "Виконавча панель", "3 колонки", "KPI дашборд"',
    )

    description = fields.Text(
        translate=True,
        string='Опис',
        help='Опис призначення та структури шаблону',
    )

    preview_image = fields.Binary(
        string='Зображення-превью',
        help='Скріншот структури шаблону для швидкого вибору',
    )

    slot_ids = fields.One2many(
        'mystic.dashboard.layout.slot',
        'template_id',
        string='Слоти',
        help='Визначені позиції для розміщення віджетів',
    )

    # Технічні параметри GridStack
    grid_columns = fields.Integer(
        default=12,
        string='Кількість колонок',
        help='Кількість колонок у сітці GridStack',
    )

    grid_cell_height = fields.Integer(
        default=80,
        string='Висота комірки',
        help='Висота однієї комірки у пікселях',
    )

    grid_margin = fields.Integer(
        default=10,
        string='Відступи',
        help='Відступи між елементами у пікселях',
    )

    active = fields.Boolean(default=True, index=True)
    is_system = fields.Boolean(
        default=False,
        string='Системний',
        help='Системні шаблони не можна редагувати/видаляти',
    )


class DashboardLayoutSlot(models.Model):
    """Слот (placeholder) у шаблоні макету.

    Визначає позицію та розмір прямокутника, куди буде вставлено віджет
    при застосуванні шаблону до дашборда.
    """
    _name = 'mystic.dashboard.layout.slot'
    _description = 'Layout Template Slot'
    _order = 'template_id, sequence, id'

    template_id = fields.Many2one(
        'mystic.dashboard.layout.template',
        required=True,
        ondelete='cascade',
        string='Шаблон',
    )

    name = fields.Char(
        required=True,
        translate=True,
        string='Назва слоту',
        help='Наприклад: "Великий графік зверху", "Ліва колонка KPI"',
    )

    sequence = fields.Integer(
        default=10,
        index=True,
        string='Порядок',
        help='Порядок заповнення слотів при застосуванні шаблону',
    )

    # GridStack координати
    grid_x = fields.Integer(
        required=True,
        default=0,
        string='Позиція X',
        help='Горизонтальна позиція (0-based column)',
    )

    grid_y = fields.Integer(
        required=True,
        default=0,
        string='Позиція Y',
        help='Вертикальна позиція (0-based row)',
    )

    grid_w = fields.Integer(
        required=True,
        default=4,
        string='Ширина',
        help='Ширина у колонках',
    )

    grid_h = fields.Integer(
        required=True,
        default=4,
        string='Висота',
        help='Висота у рядках',
    )

    # Обмеження розміру
    min_w = fields.Integer(
        default=2,
        string='Мінімальна ширина',
    )

    min_h = fields.Integer(
        default=2,
        string='Мінімальна висота',
    )

    max_w = fields.Integer(
        string='Максимальна ширина',
        help='Залиште пустим для необмеженої ширини',
    )

    max_h = fields.Integer(
        string='Максимальна висота',
        help='Залиште пустим для необмеженої висоти',
    )

    locked = fields.Boolean(
        default=False,
        string='Заблоковано',
        help='Заборонити зміну розміру та переміщення',
    )

    suggested_widget_types = fields.Selection(
        [
            ('any', 'Будь-який'),
            ('chart', 'Тільки графіки'),
            ('table', 'Тільки таблиці'),
            ('kpi', 'KPI віджети'),
            ('text', 'Текстові блоки'),
        ],
        default='any',
        string='Рекомендований тип',
        help='Підказка користувачу, який тип віджета краще підходить',
    )
```

#### 2. Розширення dashboard та dashboard_item

```python
class MysticDashboard(models.Model):
    _inherit = 'mystic.dashboard'

    layout_template_id = fields.Many2one(
        'mystic.dashboard.layout.template',
        string='Шаблон макету',
        ondelete='restrict',
        help='Шаблон структури, застосований до цього дашборда',
    )

    def action_apply_template(self):
        """Відкрити wizard для вибору та застосування шаблону."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Застосувати шаблон макету',
            'res_model': 'mystic.dashboard.template.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_dashboard_id': self.id,
            },
        }

    def apply_template(self, template_id):
        """Застосувати шаблон до дашборда.

        Створює dashboard_item для кожного слоту шаблону,
        користувач потім призначає конкретні віджети.
        """
        self.ensure_one()
        template = self.env['mystic.dashboard.layout.template'].browse(template_id)

        if not template.exists():
            raise ValidationError(_("Template not found"))

        # Очистити попередні items (опціонально, з підтвердженням)
        # self.item_ids.unlink()

        # Створити dashboard_item для кожного слоту
        for slot in template.slot_ids.sorted('sequence'):
            self.env['mystic.dashboard.item'].create({
                'dashboard_id': self.id,
                'layout_slot_id': slot.id,
                'sequence': slot.sequence,
                # item_model та item_id залишаються пустими
                # користувач заповнить їх пізніше
                'layout_config': {
                    'engine': 'gridstack',
                    'config': {
                        'x': slot.grid_x,
                        'y': slot.grid_y,
                        'w': slot.grid_w,
                        'h': slot.grid_h,
                        'minW': slot.min_w,
                        'minH': slot.min_h,
                        'maxW': slot.max_w or None,
                        'maxH': slot.max_h or None,
                        'locked': slot.locked,
                    }
                }
            })

        self.layout_template_id = template.id


class MysticDashboardItem(models.Model):
    _inherit = 'mystic.dashboard.item'

    layout_slot_id = fields.Many2one(
        'mystic.dashboard.layout.slot',
        string='Слот шаблону',
        ondelete='set null',
        help='Посилання на слот з шаблону, якщо елемент створено з шаблону',
    )

    layout_config = fields.Json(
        string='Конфігурація макету',
        default=dict,
        help='GridStack координати та налаштування позиціонування',
    )

    @api.constrains('layout_slot_id', 'dashboard_id')
    def _check_slot_dashboard_consistency(self):
        """Перевірити, що слот належить до шаблону дашборда."""
        for item in self:
            if item.layout_slot_id and item.dashboard_id.layout_template_id:
                if item.layout_slot_id.template_id != item.dashboard_id.layout_template_id:
                    raise ValidationError(
                        _("Slot %s does not belong to dashboard template %s")
                        % (item.layout_slot_id.name, item.dashboard_id.layout_template_id.name)
                    )
```

## Сценарій використання: крок за кроком

#### Етап 1: Створення шаблону (одноразово)

```python
# Користувач створює шаблон через UI редактор
template = env['mystic.dashboard.layout.template'].create({
    'name': 'Виконавча панель',
    'description': 'Великий графік зверху, три колонки KPI знизу',
    'grid_columns': 12,
    'grid_cell_height': 80,
    'grid_margin': 10,
})

# Система зберігає слоти, намальовані користувачем
slots_data = [
    {
        'name': 'Головний графік',
        'sequence': 10,
        'grid_x': 0, 'grid_y': 0, 'grid_w': 12, 'grid_h': 3,
        'suggested_widget_types': 'chart',
    },
    {
        'name': 'Ліва колонка',
        'sequence': 20,
        'grid_x': 0, 'grid_y': 3, 'grid_w': 4, 'grid_h': 4,
        'suggested_widget_types': 'kpi',
    },
    {
        'name': 'Центральна колонка',
        'sequence': 30,
        'grid_x': 4, 'grid_y': 3, 'grid_w': 4, 'grid_h': 4,
        'suggested_widget_types': 'table',
    },
    {
        'name': 'Права колонка',
        'sequence': 40,
        'grid_x': 8, 'grid_y': 3, 'grid_w': 4, 'grid_h': 4,
        'suggested_widget_types': 'chart',
    },
]

for slot_data in slots_data:
    slot_data['template_id'] = template.id
    env['mystic.dashboard.layout.slot'].create(slot_data)
```

#### Етап 2: Застосування шаблону до дашборда

```python
# Користувач створює новий дашборд
dashboard_sales = env['mystic.dashboard'].create({
    'name': 'Аналітика продажів',
})

# Застосовує шаблон
dashboard_sales.apply_template(template.id)

# Результат: створено 4 dashboard_item з попередньо заповненою layout_config,
# але без прив'язаних віджетів (item_model та item_id пусті)
```

#### Етап 3: Заповнення слотів віджетами

```python
# Отримати items, створені з шаблону
items = dashboard_sales.item_ids.sorted('sequence')

# Заповнити перший слот (головний графік)
items[0].write({
    'item_model': 'mystic.dashboard.widget',
    'item_id': sales_chart.id,  # існуючий віджет
})

# Заповнити другий слот (ліва колонка KPI)
items[1].write({
    'item_model': 'mystic.dashboard.widget',
    'item_id': kpi_revenue.id,
})

# Третій слот (центральна колонка - таблиця)
items[2].write({
    'item_model': 'mystic.dashboard.widget',
    'item_id': top_products_table.id,
})

# Четвертий слот (права колонка - графік регіонів)
items[3].write({
    'item_model': 'mystic.dashboard.widget',
    'item_id': regions_chart.id,
})
```

#### Етап 4: Повторне використання того ж шаблону

```python
# Інший користувач створює фінансовий дашборд
dashboard_finance = env['mystic.dashboard'].create({
    'name': 'Фінансова панель',
})

# Застосовує ТОЙ САМИЙ шаблон
dashboard_finance.apply_template(template.id)

# Заповнює слоти ІНШИМИ віджетами
finance_items = dashboard_finance.item_ids.sorted('sequence')

finance_items[0].write({
    'item_model': 'mystic.dashboard.widget',
    'item_id': revenue_chart.id,  # інший віджет, та сама позиція
})

finance_items[1].write({
    'item_model': 'mystic.dashboard.widget',
    'item_id': expenses_kpi.id,
})

# Третій слот залишити пустим (опціонально)
# Четвертий слот заповнити
finance_items[3].write({
    'item_model': 'mystic.dashboard.widget',
    'item_id': profit_margin_chart.id,
})
```

### Переваги шаблонів через dashboard_item

1. **Повторне використання структур** — створіть один раз, застосовуйте до десятків дашбордів
2. **Швидке створення дашбордів** — не потрібно вручну позиціонувати кожен віджет
3. **Консистентність** — всі дашборди з однаковим шаблоном мають однакову структуру
4. **Гнучкість** — той самий шаблон з різними віджетами = різні дашборди
5. **Незалежність віджетів** — віджети не знають про шаблони, їх можна вільно переміщувати між слотами

### Що дає dashboard_item у цьому сценарії

- **dashboard_item** зберігає зв'язок з `layout_slot_id` → знає, який слот шаблону він заповнює
- **dashboard_item** зберігає `layout_config` → координати GridStack копіюються зі слоту
- **dashboard_item** зберігає `item_model` + `item_id` → конкретний віджет у цьому слоті
- **Дашборд** посилається на `layout_template_id` → знає, який шаблон використовується
- **Віджет** не знає нічого про шаблони → чиста роздільність

**Без dashboard_item** довелося б зберігати всі ці дані або у віджеті (погано), або у дашборді (погано для масштабування).

---
