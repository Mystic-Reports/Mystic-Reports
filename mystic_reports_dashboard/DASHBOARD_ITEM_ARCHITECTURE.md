# Архітектура dashboard_item: роздільний шар для масштабованості дашбордів

## Передмова

Цей документ описує концепцію **`dashboard_item`** як проміжного шару між дашбордом та його вмістом (віджети, майбутні лейаути (далі макети)). Концепція реалізована в модулі `mystic_reports_dashboard` і є ключовим архітектурним рішенням для забезпечення гнучкості, масштабованості та підтримуваності системи.

## Зміст

1. [Проблематика: чому потрібен роздільний шар](#проблематика-чому-потрібен-роздільний-шар)
2. [Поточна архітектура](#поточна-архітектура)
3. [Роль dashboard_item у поточній архітектурі](#роль-dashboard_item-у-поточній-архітектурі)
4. [Майбутня архітектура: інтеграція макетів](#майбутня-архітектура-інтеграція-макетів)
5. [Приклад реалізації: GridStack макети](#приклад-реалізації-gridstack-макети)
6. [Переваги та компроміси](#переваги-та-компроміси)
7. [Що станеться без dashboard_item](#що-станеться-без-dashboard_item)

---

## Проблематика: чому потрібен роздільний шар

### Проблема прямого зв'язування

У типовій архітектурі без проміжного шару дашборд напряму пов'язується з віджетами:

```
mystic.dashboard → mystic.dashboard.widget
```

**Наслідки такого підходу:**

1. **Неможливість додати інші типи вмісту** — дашборд жорстко прив'язаний до конкретної моделі віджетів
2. **Відсутність уніфікованого управління позиціонуванням** — кожен тип вмісту змушений самостійно керувати своєю позицією
3. **Проблеми з масштабуванням** — додавання нових типів вмісту (статичні віджети, макети, фільтри) вимагає переписування моделі дашборда
4. **Тісне зв'язування бізнес-логіки** — логіка позиціонування змішується з логікою візуалізації даних

### Реальний сценарій: заміна віджетів на макети

Уявімо, що користувач хоче:
- Замінити простий список віджетів на GridStack-макет з вільним позиціонуванням
- Повернутися до списку, зберігши налаштування
- Комбінувати обидва підходи на різних дашбордах

**Без роздільного шару** це призведе до:
- Дублювання коду керування віджетами в кожному типі макету
- Неможливості повторно використовувати той самий віджет у різних дашбордах
- Необхідності зберігати інформацію про макет безпосередньо у віджеті (порушення Single Responsibility)

---

## Поточна архітектура

### Діаграма відносин (поточний стан)

```mermaid
graph TB
    Dashboard[mystic.dashboard<br/>Дашборд]
    DashboardItem[mystic.dashboard.item<br/>Елемент дашборда]
    DataWidget[mystic.dashboard.widget<br/>Динамічний віджет<br/>графіки, таблиці]
    StaticWidget[mystic.dashboard.static.widget<br/>Статичний віджет<br/>заголовки, розривники]

    Dashboard -->|item_ids<br/>One2many| DashboardItem
    DashboardItem -->|item_model<br/>item_id<br/>поліморфне посилання| DataWidget
    DashboardItem -->|item_model<br/>item_id<br/>поліморфне посилання| StaticWidget

    style Dashboard fill:#e3f2fd,stroke:#1976d2,stroke-width:3px
    style DashboardItem fill:#fff3e0,stroke:#f57c00,stroke-width:3px
    style DataWidget fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style StaticWidget fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
```

### Ключові компоненти

#### 1. mystic.dashboard — Дашборд

**Відповідальність:** керування колекцією елементів, права доступу, видимість

**Ключові поля:**
```python
name = fields.Char(required=True, translate=True)
visibility = fields.Selection([('private', 'Private'), ('shared', 'Shared'), ('public', 'Public')])
item_ids = fields.One2many('mystic.dashboard.item', 'dashboard_id')
```

**Важливо:** дашборд **не знає** про типи віджетів. Він оперує тільки абстрактними `item_ids`.

#### 2. mystic.dashboard.item — Елемент дашборда (роздільний шар)

**Відповідальність:** зв'язок між дашбордом та конкретним вмістом, зберігання метаданих позиціонування

**Ключові поля:**
```python
dashboard_id = fields.Many2one('mystic.dashboard', required=True, ondelete='cascade')
sequence = fields.Integer(default=10, index=True)
size = fields.Selection([('1', '25%'), ('2', '50%'), ('3', '75%'), ('4', '100%')])

# Поліморфне посилання
item_model = fields.Selection([
    ('mystic.dashboard.widget', 'Data Widget (Chart/Table)'),
    ('mystic.dashboard.static.widget', 'Static Widget (Text/Page Break)'),
])
item_id = fields.Many2oneReference(string='Widget', model_field='item_model')
```

**Ключова особливість:** використання поліморфного посилання (Many2oneReference) дозволяє посилатися на будь-яку модель.

#### 3. mystic.dashboard.widget та mystic.dashboard.static.widget — Віджети

**Відповідальність:** виключно бізнес-логіка відображення даних/контенту

**Важливо:** віджети **не знають** про дашборди. Вони не мають поля `dashboard_id`.

---

## Роль dashboard_item у поточній архітектурі

### 1. Абстракція поліморфізму

`dashboard_item` реалізує патерн **Adapter/Wrapper**, дозволяючи дашборду працювати з гетерогенною колекцією об'єктів через єдиний інтерфейс.

#### Приклад коду: створення елемента з віджетом

**Файл:** `mystic_reports_dashboard/models/mystic_dashboard_widget.py:58-98`

```python
@api.model_create_multi
def create(self, vals_list):
    # Контекст містить dashboard_id при створенні через UI
    ctx_dashboard_id = self.env.context.get("default_dashboard_id")
    ctx_sequence = self.env.context.get("default_sequence", 10)

    records = super().create(vals_list)
    for record in records:
        record._validate_chart_config()
        record._validate_table_config()

    # Автоматичне створення dashboard_item при створенні віджета
    if FEATURE_FLAGS.get("direct_widget_configuration") and ctx_dashboard_id:
        for record in records:
            existing_item = self.env["mystic.dashboard.item"].search(
                [
                    ("item_model", "=", self._name),
                    ("item_id", "=", record.id),
                ],
                limit=1,
            )
            if not existing_item:
                self.env["mystic.dashboard.item"].create(
                    {
                        "dashboard_id": ctx_dashboard_id,
                        "item_model": self._name,  # 'mystic.dashboard.widget'
                        "item_id": record.id,
                        "sequence": ctx_sequence,
                        "size": "2",  # 50% ширини за замовчуванням
                    }
                )

    return records
```

**Що тут відбувається:**
1. Віджет створюється **незалежно** від дашборда
2. `dashboard_item` автоматично створюється як "обгортка"
3. Зв'язок встановлюється через поліморфне посилання `item_model` + `item_id`

### 2. Керування позиціонуванням

`dashboard_item` зберігає метадані розташування, які не стосуються віджета як такого.

#### Приклад коду: обчислення деталей елемента

**Файл:** `mystic_reports_dashboard/models/mystic_dashboard_item.py:158-187`

```python
@api.depends("item_model", "item_id")
def _compute_item_details(self):
    """Отримати назву та тип відображення з віджета.

    Обробляє відсутні/видалені віджети з fallback значеннями.
    """
    for item in self:
        if not item.item_model or not item.item_id:
            item.item_name = False
            item.item_type_display = False
            continue

        try:
            widget = self.env[item.item_model].browse(item.item_id)
            if not widget.exists():
                item.item_name = _("Deleted Widget")
                item.item_type_display = "N/A"
                continue

            item.item_name = widget.name
            # Делегування логіки визначення типу
            item.item_type_display = item._get_widget_type_display(widget)

        except Exception as e:
            _logger.warning(
                "Failed to load widget details for item %s: %s", item.id, e
            )
            item.item_name = _("Error Loading Widget")
            item.item_type_display = "Error"
```

**Переваги:**
- Дашборд отримує уніфікований інтерфейс (`item_name`, `item_type_display`)
- Віджет не перевантажений логікою відображення в списках
- Обробка помилок централізована в одному місці

### 3. Поліморфні дії

Дії на елементах (відкрити, клонувати, видалити) працюють однаково для всіх типів вмісту.

#### Приклад коду: клонування віджета

**Файл:** `mystic_reports_dashboard/models/mystic_dashboard_item.py:296-351`

```python
def action_clone_widget(self):
    """Клонувати віджет та створити новий елемент на тому ж дашборді.

    :return: Notification action з повідомленням про успіх/помилку
    :rtype: dict
    """
    self.ensure_one()
    if not self.item_model or not self.item_id:
        return self._notification_action(
            _("Error"),
            _("Cannot clone widget: widget reference is missing"),
            "warning",
        )

    try:
        widget = self.env[self.item_model].browse(self.item_id)
        if not widget.exists():
            return self._notification_action(
                _("Error"),
                _("Cannot clone widget: widget no longer exists"),
                "warning",
            )

        # Клонування віджета (метод copy() визначений у віджеті)
        new_widget = widget.copy()

        # Створення нового dashboard_item для клонованого віджета
        self.create(
            {
                "dashboard_id": self.dashboard_id.id,
                "sequence": self.sequence + 1,
                "item_model": self.item_model,
                "item_id": new_widget.id,
                "size": self.size,  # Зберігаємо розмір оригіналу
            }
        )

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Widget Cloned"),
                "message": _("Widget '%s' has been created") % new_widget.name,
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.client", "tag": "reload"},
            },
        }

    except Exception as e:
        _logger.error("Error cloning widget: %s", e)
        return self._notification_action(
            _("Error"),
            _("Failed to clone widget: %s") % str(e),
            "danger",
        )
```

**Ключовий момент:** логіка клонування не залежить від типу віджета. Вона працює з абстрактним `item_model` та делегує деталі віджету через його `copy()`.

---

## Майбутня архітектура: інтеграція макетів

### Діаграма відносин (майбутній стан)

```mermaid
graph TB
    subgraph "Основна структура дашборда"
        Dashboard[mystic.dashboard<br/>Дашборд]
        DashboardItem[mystic.dashboard.item<br/>Елемент дашборда]
        DataWidget[mystic.dashboard.widget<br/>Динамічний віджет]
        StaticWidget[mystic.dashboard.static.widget<br/>Статичний віджет]
    end

    subgraph "Система макетування майбутнє"
        LayoutTemplate[mystic.dashboard.layout.template<br/>Шаблон макету<br/>попередньо визначені структури]
        LayoutSlot[mystic.dashboard.layout.slot<br/>Слот шаблону<br/>placeholder для віджета]
    end

    Dashboard -->|item_ids<br/>One2many| DashboardItem
    DashboardItem -->|item_model<br/>item_id<br/>поліморфне посилання| DataWidget
    DashboardItem -->|item_model<br/>item_id<br/>поліморфне посилання| StaticWidget

    Dashboard -.->|layout_template_id<br/>Many2one<br/>майбутнє поле| LayoutTemplate
    DashboardItem -.->|layout_slot_id<br/>Many2one<br/>майбутнє поле| LayoutSlot
    LayoutTemplate -.->|slot_ids<br/>One2many| LayoutSlot

    style Dashboard fill:#e3f2fd,stroke:#1976d2,stroke-width:3px
    style DashboardItem fill:#fff3e0,stroke:#f57c00,stroke-width:3px
    style DataWidget fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style StaticWidget fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style LayoutTemplate fill:#fff9c4,stroke:#f57f17,stroke-width:2px,stroke-dasharray: 5 5
    style LayoutSlot fill:#fff9c4,stroke:#f57f17,stroke-width:2px,stroke-dasharray: 5 5
```

**Легенда:**
- **Суцільні лінії** — реалізовано зараз (dashboard → dashboard_item → віджети)
- **Пунктирні лінії** — майбутня функціональність (шаблони макетів, слоти)
- **Пунктирні блоки** — компоненти, що будуть додані в майбутньому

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

## Приклад реалізації: GridStack макети

### Сценарій використання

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

## Шаблони макетів: повторне використання структур

### Концепція шаблонів

**Проблема:** користувач створив ідеальне розташування віджетів на одному дашборді і хоче використати ту саму структуру для інших дашбордів без ручного перетягування кожного елемента.

**Рішення:** система **шаблонів макетів** (Layout Templates) — попередньо визначені структури з "слотами" (placeholders), куди можна вставляти конкретні віджети.

### Детальна діаграма з шаблонами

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

### Структура моделей для шаблонів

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

### Сценарій використання: крок за кроком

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

## Переваги та компроміси

### Переваги використання dashboard_item

#### 1. Роздільність відповідальностей (Separation of Concerns)

**Переваги:**
- Дашборд відповідає за **колекцію та права доступу**
- dashboard_item відповідає за **позиціонування та зв'язок**
- Віджет відповідає за **візуалізацію даних**

**Приклад:** зміна системи макетування з списку на GridStack вимагає змін тільки в `dashboard_item` та frontend, віджети залишаються недоторканими.

#### 2. Повторне використання віджетів

**Переваги:**
- Один віджет може використовуватися в декількох дашбордах
- Кожен екземпляр має власні налаштування позиціонування
- Зміна віджета відображається на всіх дашбордах одразу

**Приклад:**
```python
# Один віджет
sales_widget = env['mystic.dashboard.widget'].create({
    'name': 'Продажі за регіонами',
    'widget_type': 'chart',
    'chart_type': 'bar',
})

# Використовується на двох дашбордах
env['mystic.dashboard.item'].create({
    'dashboard_id': executive_dashboard.id,
    'item_model': 'mystic.dashboard.widget',
    'item_id': sales_widget.id,
    'sequence': 10,
    'size': '4',  # 100% ширини
})

env['mystic.dashboard.item'].create({
    'dashboard_id': regional_dashboard.id,
    'item_model': 'mystic.dashboard.widget',
    'item_id': sales_widget.id,
    'sequence': 20,
    'size': '2',  # 50% ширини
})
```

#### 3. Гнучкість розширення

**Переваги:**
- Додавання нових типів вмісту не вимагає зміни дашборда
- Нові поля в `dashboard_item` не впливають на віджети
- Підтримка декількох систем макетування одночасно

**Приклад:** додавання фільтрів як окремого типу вмісту:
```python
# Просто додати до Selection
item_model = fields.Selection([
    ('mystic.dashboard.widget', 'Data Widget'),
    ('mystic.dashboard.static.widget', 'Static Widget'),
    ('mystic.dashboard.filter', 'Filter Widget'),  # НОВИЙ ТИП
])
```

#### 4. Централізована логіка керування

**Переваги:**
- Операції на елементах (клонування, видалення, переміщення) централізовані
- Обробка помилок (віджет видалений, недоступний) в одному місці
- Уніфікований інтерфейс для frontend

#### 5. Незалежність від типу макету

**Переваги:**
- Можна експериментувати з різними системами макетування
- A/B тестування різних підходів до розташування
- Міграція між системами макетування без втрати даних

### Компроміси та недоліки

#### 1. Додаткова складність моделі даних

**Недолік:**
- Замість прямого зв'язку `dashboard → widget` є проміжний шар
- Більше записів у базі даних (кожен віджет = 2 записи: widget + dashboard_item)
- Складніші JOIN запити при отриманні даних

**Мітигація:**
- Використання `prefetch` та `read_group` для оптимізації запитів
- Кешування computed полів (`item_name`, `item_type_display`)

**Приклад проблеми:**
```python
# Без dashboard_item (прямий зв'язок)
widgets = dashboard.widget_ids  # 1 запит

# З dashboard_item
items = dashboard.item_ids  # 1 запит
widgets = [env[item.item_model].browse(item.item_id) for item in items]  # N+1 проблема!
```

**Рішення:**
```python
# Ефективне завантаження через batch
def get_dashboard_widgets(self):
    self.ensure_one()

    # Групування за типом моделі
    items_by_model = {}
    for item in self.item_ids:
        items_by_model.setdefault(item.item_model, []).append(item.item_id)

    # Batch завантаження кожного типу
    widgets = {}
    for model, ids in items_by_model.items():
        widgets[model] = self.env[model].browse(ids)

    return widgets
```

#### 2. Когнітивне навантаження для розробників

**Недолік:**
- Розробники повинні розуміти концепцію роздільного шару
- Більше моделей для підтримки
- Не інтуїтивно для простих випадків

**Мітигація:**
- Документація (цей документ!)
- Helper методи для спрощення типових операцій
- Feature flags для поступового переходу

#### 3. Потенційна неконсистентність даних

**Недолік:**
- dashboard_item може посилатися на видалений віджет
- Віджет може існувати без dashboard_item (якщо створений вручну)
- Складніша логіка каскадного видалення

**Мітигація:**
- Constraint на перевірку існування віджета (`_check_widget_exists`)
- `ondelete='cascade'` на `dashboard_id`
- Feature flag для автоматичного видалення віджета з item (`delete_widget_with_item`)

**Приклад constraint:**
```python
@api.constrains("item_model", "item_id")
def _check_widget_exists(self):
    """Переконатися, що віджет існує в базі даних."""
    for item in self:
        if item.item_model and item.item_id:
            widget = self.env[item.item_model].browse(item.item_id)
            if not widget.exists():
                raise ValidationError(
                    _("Referenced widget (ID: %s) does not exist in model %s")
                    % (item.item_id, item.item_model)
                )
```

#### 4. Overhead при простих сценаріях

**Недолік:**
- Для простого випадку "один дашборд, список віджетів" роздільний шар надмірний
- Більше коду для базових операцій

**Мітигація:**
- Feature flags для спрощення UX у перехідний період
- Helper методи та автоматизація (автоматичне створення dashboard_item при створенні віджета)

**Поточний компроміс (feature flags):**
```python
# mystic_reports_dashboard/models/mystic_dashboard.py:6-13
FEATURE_FLAGS = {
    # Коли True, видалення dashboard_item також видаляє віджет
    "delete_widget_with_item": True,
    # Коли True, кнопки додавання віджетів відкривають віджет безпосередньо (legacy UX)
    "direct_widget_configuration": True,
}
```

### Коли dashboard_item виправдовує себе

**Виправданий:**
- ✅ Декілька типів вмісту (віджети, текст, фільтри)
- ✅ Потреба в різних системах макетування
- ✅ Повторне використання віджетів
- ✅ Складні сценарії позиціонування (GridStack, Flexbox)

**Надмірний:**
- ❌ Один тип вмісту, що не змінюється
- ❌ Простий список без переупорядкування
- ❌ Дашборди, що не потребують кастомізації

---

## Що станеться без dashboard_item

### Сценарій: пряме зв'язування dashboard → widget

```python
# Альтернативна архітектура без dashboard_item
class MysticDashboard(models.Model):
    _name = 'mystic.dashboard'

    widget_ids = fields.One2many('mystic.dashboard.widget', 'dashboard_id')
    static_widget_ids = fields.One2many('mystic.dashboard.static.widget', 'dashboard_id')
```

### Проблема 1: Додавання нового типу вмісту

**Завдання:** додати підтримку фільтрів як окремих елементів дашборда.

**З dashboard_item:**
```python
# Просто додати до Selection
item_model = fields.Selection([
    ('mystic.dashboard.widget', 'Data Widget'),
    ('mystic.dashboard.static.widget', 'Static Widget'),
    ('mystic.dashboard.filter', 'Filter Widget'),  # 1 рядок
])
```

**Без dashboard_item:**
```python
# Додати нове поле до dashboard
class MysticDashboard(models.Model):
    _name = 'mystic.dashboard'

    widget_ids = fields.One2many('mystic.dashboard.widget', 'dashboard_id')
    static_widget_ids = fields.One2many('mystic.dashboard.static.widget', 'dashboard_id')
    filter_ids = fields.One2many('mystic.dashboard.filter', 'dashboard_id')  # Нове поле

    # Перерахунок кількості елементів
    @api.depends('widget_ids', 'static_widget_ids', 'filter_ids')  # Додати залежність
    def _compute_widget_count(self):
        for dashboard in self:
            dashboard.widget_count = len(dashboard.widget_ids) + \
                                      len(dashboard.static_widget_ids) + \
                                      len(dashboard.filter_ids)  # Додати підрахунок

# Оновити всі методи, що працюють зі списком елементів
def get_all_items(self):
    # Тепер потрібно об'єднувати три списки
    return list(self.widget_ids) + list(self.static_widget_ids) + list(self.filter_ids)

# Оновити XML view
<field name="widget_ids" />
<field name="static_widget_ids" />
<field name="filter_ids" />  <!-- Додати новий віджет -->
```

**Висновок:** кожен новий тип вимагає змін у багатьох місцях (модель, методи, views).

### Проблема 2: Впровадження GridStack макету

**Завдання:** дозволити користувачам вільно розміщувати віджети в 2D-сітці.

**З dashboard_item:**
```python
# Додати поле layout_config до dashboard_item
layout_config = fields.Json()  # 1 поле

# dashboard та widget залишаються без змін
```

**Без dashboard_item:**
```python
# Варіант 1: Додати поля позиціонування до кожного типу віджета
class MysticDashboardWidget(models.Model):
    _name = 'mystic.dashboard.widget'

    dashboard_id = fields.Many2one('mystic.dashboard')
    # Нові поля для GridStack
    gridstack_x = fields.Integer()
    gridstack_y = fields.Integer()
    gridstack_w = fields.Integer()
    gridstack_h = fields.Integer()

class MysticDashboardStaticWidget(models.Model):
    _name = 'mystic.dashboard.static.widget'

    dashboard_id = fields.Many2one('mystic.dashboard')
    # Дублювання полів!
    gridstack_x = fields.Integer()
    gridstack_y = fields.Integer()
    gridstack_w = fields.Integer()
    gridstack_h = fields.Integer()

# Варіант 2: Створити окрему модель layout
class MysticDashboardLayout(models.Model):
    _name = 'mystic.dashboard.layout'

    dashboard_id = fields.Many2one('mystic.dashboard')
    widget_id = fields.Many2one('mystic.dashboard.widget')
    static_widget_id = fields.Many2one('mystic.dashboard.static.widget')
    # Тепер два посилання замість одного поліморфного!
    x = fields.Integer()
    y = fields.Integer()
    w = fields.Integer()
    h = fields.Integer()
```

**Проблеми:**
- Варіант 1: Дублювання коду, віджет змішує логіку візуалізації та позиціонування
- Варіант 2: Фактично створення dashboard_item з гіршою реалізацією

### Проблема 3: Повторне використання віджетів

**Завдання:** використати один віджет на декількох дашбордах з різними налаштуваннями позиції.

**З dashboard_item:**
```python
# Віджет має тільки Many2one через dashboard_item
widget = env['mystic.dashboard.widget'].browse(123)

# Легко додати до іншого дашборда
env['mystic.dashboard.item'].create({
    'dashboard_id': another_dashboard.id,
    'item_model': 'mystic.dashboard.widget',
    'item_id': widget.id,
    'size': '2',
})
```

**Без dashboard_item:**
```python
# Віджет має прямий Many2one до dashboard
class MysticDashboardWidget(models.Model):
    _name = 'mystic.dashboard.widget'

    dashboard_id = fields.Many2one('mystic.dashboard', required=True)
    # Неможливо прив'язати до декількох дашбордів!

# Варіант 1: Зробити Many2many
class MysticDashboard(models.Model):
    widget_ids = fields.Many2many('mystic.dashboard.widget', ...)
# Проблема: де зберігати індивідуальні налаштування розміру/позиції?

# Варіант 2: Клонувати віджет
original_widget = env['mystic.dashboard.widget'].browse(123)
cloned_widget = original_widget.copy({'dashboard_id': another_dashboard.id})
# Проблема: зміна оригінального віджета не відображається на клонах
```

### Проблема 4: Заміна системи макетування

**Завдання:** мігрувати з простого списку на GridStack, потім спробувати Kanban.

**З dashboard_item:**
```python
# Крок 1: Додати підтримку GridStack
dashboard.layout_engine = 'grid'
# dashboard_item зберігає конфігурацію в layout_config

# Крок 2: Повернутися до списку
dashboard.layout_engine = 'list'
# layout_config ігнорується, дані зберігаються

# Крок 3: Спробувати Kanban
dashboard.layout_engine = 'kanban'
# Нова конфігурація додається до layout_config
```

**Без dashboard_item:**
```python
# Поля GridStack додані до віджета
class MysticDashboardWidget(models.Model):
    gridstack_x = fields.Integer()
    gridstack_y = fields.Integer()
    # ...

# Додавання Kanban
class MysticDashboardWidget(models.Model):
    gridstack_x = fields.Integer()
    gridstack_y = fields.Integer()
    kanban_column = fields.Char()  # Нове поле
    kanban_order = fields.Integer()  # Ще одне поле
    # Віджет забруднюється полями різних систем макетування!

# Міграція даних при зміні системи
def migrate_to_kanban(self):
    # Потрібно конвертувати gridstack_x/y у kanban_column/order
    # Складна логіка, яка не стосується віджета
```

**Висновок:** віджет стає "сміттєвим баком" для полів різних систем макетування.

### Проблема 5: Уніфіковане керування порядком

**Завдання:** дозволити перетягування для зміни порядку елементів дашборда.

**З dashboard_item:**
```python
# Уніфікований sequence для всіх типів
items = dashboard.item_ids.sorted('sequence')
# Просто перенумерувати
for index, item in enumerate(items):
    item.sequence = index * 10
```

**Без dashboard_item:**
```python
# Потрібно керувати порядком кожного типу окремо
widgets = dashboard.widget_ids.sorted('sequence')
static_widgets = dashboard.static_widget_ids.sorted('sequence')

# Як об'єднати два списки зі збереженням порядку?
# Варіант 1: Додати поле global_sequence до кожного типу
# Варіант 2: Створити окрему модель для зберігання порядку (фактично dashboard_item!)
```

### Висновок: вартість відсутності роздільного шару

**Технічний борг накопичується:**
1. Дублювання коду між типами вмісту
2. Змішування відповідальностей (віджет знає про layout)
3. Складність додавання нових можливостей
4. Неможливість повторного використання
5. Проблеми з міграцією між системами макетування

**Рефакторинг стає неминучим** при зростанні функціональності, і його вартість зростає експоненціально з кожною новою можливістю.

---

## Висновок

### Роль dashboard_item як інвестиції в майбутнє

Концепція `dashboard_item` є прикладом **проактивної архітектури**, яка:
- Вирішує поточні задачі (уніфікація віджетів)
- Закладає фундамент для майбутніх можливостей (макети, фільтри)
- Мінімізує технічний борг у довгостроковій перспективі

### Ключові принципи

1. **Separation of Concerns** — кожна модель має чітку відповідальність
2. **Open/Closed Principle** — відкрито для розширення (нові типи вмісту), закрито для модифікації (існуючі моделі)
3. **Don't Repeat Yourself** — логіка керування елементами централізована
4. **Composition over Inheritance** — поліморфізм через посилання, а не успадкування

### Прагматичний підхід

`dashboard_item` — це **компроміс**:
- ✅ Додає складність зараз
- ✅ Зменшує складність у майбутньому
- ✅ Вимагає навчання розробників
- ✅ Забезпечує гнучкість та масштабованість

**Рішення виправдане**, коли система розвивається та розширюється. Для статичних, простих дашбордів це може бути надмірним, але для динамічної системи з планами розвитку — це необхідна інвестиція.

### Майбутні можливості, які стають доступними

З `dashboard_item` як роздільним шаром стають тривіальними:
- ✅ Інтеграція різних систем макетування (GridStack, Masonry, Flexbox)
- ✅ Додавання інтерактивних фільтрів як окремих елементів
- ✅ Реалізація drag-and-drop з бібліотеки віджетів
- ✅ Шаблони дашбордів з попередньо налаштованими елементами
- ✅ Версіонування та відкат змін макету
- ✅ A/B тестування різних розташувань
- ✅ Експорт/імпорт конфігурацій дашбордів

**Без `dashboard_item`** кожна з цих можливостей потребувала б масштабного рефакторингу.

---

**Документ створено:** 2025-12-04
**Версія модуля:** mystic_reports_dashboard 18.0
**Статус:** Поточна архітектура реалізована, інтеграція макетів в очікуванні PR #38
