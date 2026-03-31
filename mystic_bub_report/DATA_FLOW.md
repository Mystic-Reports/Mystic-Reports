# mystic_bub_report — Data Flow

## Input → Dashboard → Data Sources

```
                          ┌─────────────────────────┐
                          │     BUB Report Wizard    │
                          │                         │
                          │  L2 Unit: [Метеороїд ▾] │
                          │  Date:  2026-03-01      │
                          │  To:    2026-03-17      │
                          │                         │
                          │    [ Згенерувати ]       │
                          └───────────┬─────────────┘
                                      │
                          creates/regenerates
                                      │
                          ┌───────────▼─────────────┐
                          │    mystic.dashboard      │
                          │    "БУБ: Метеороїд"     │
                          │                         │
                          │  default_config:         │
                          │    period: this_month    │
                          │    customStart/End: ...  │
                          │    filterType: date      │
                          │                         │
                          │  All widgets get domain: │
                          │  ('unit_id','child_of',6)│
                          └───────────┬─────────────┘
                                      │
              ┌───────────────────────┼───────────────────────┐
              │                       │                       │
     ─────────▼─────────   ───────────▼──────────   ─────────▼─────────
    │ Static Widgets    │ │ Chart Widgets        │ │ Pivot Widgets     │
    │                   │ │                      │ │                   │
    │ Section headers   │ │ bar / line / pie     │ │ row × col → SUM  │
    │ Page breaks       │ │ with series grouping │ │ or COUNT          │
     ───────────────────   ──────────┬───────────   ────────┬──────────
                                     │                      │
                    ┌────────────────┼──────────────────────┼─────────┐
                    │                │                      │         │
                    ▼                ▼                      ▼         ▼
```

## Data Sources Queried by Widgets

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        bbps.drone.flight                               │
│                    (core flight records)                                │
│                                                                        │
│  Fields used:                                                          │
│  ├── date, datetime, datetime_end → period filtering                   │
│  ├── unit_id → child_of L2 filtering                                   │
│  ├── drone_type_id → recon/strike/bomber segmentation                  │
│  ├── drone_model_id → heavy bomber model breakdown                     │
│  ├── mission_type_id → strike/mining/delivery/interception             │
│  ├── target_type_id → target classification                            │
│  ├── result_id → success/failure/fired_at categorization               │
│  ├── result_quantity → destroyed/damaged counts                        │
│  ├── result_200, result_300 → personnel KIA/WIA                        │
│  ├── duration → surveillance hours (computed: datetime_end - datetime)  │
│  └── drone_state_id → is_drone_lost (computed)                         │
│                                                                        │
│  Feeds widgets:                                                        │
│  #1  Surveillance hours pivot    (duration WHERE recon types)           │
│  #2  Surveillance bar chart      (duration WHERE recon types)           │
│  #3  Surveillance daily stacked  (duration WHERE recon types)           │
│  #4  Target hits pivot           (result_quantity WHERE destroyed/damaged)│
│  #5  Target distribution pie     (result_quantity WHERE destroyed/damaged)│
│  #6  Personnel hits pivot        (result_200 + result_300)              │
│  #8  FPV failure reasons         (COUNT WHERE fpv + failure)            │
│  #11 Support tasks pivot         (COUNT WHERE mining/delivery/intercept)│
│  #15 Heavy bomber losses         (COUNT WHERE lost + heavy-bomber)      │
│  #16 Copter losses               (COUNT WHERE lost + recon-copter)      │
└────────────────────────────────┬────────────────────────────────────────┘
                                 │
                                 │ SQL views (materialized aggregations)
                                 │
          ┌──────────────────────┴──────────────────────┐
          ▼                                             ▼
┌─────────────────────────────┐  ┌──────────────────────────────────────┐
│ fa.drone.flight.report      │  │ fa.drone.flight.report               │
│        .view.daily          │  │        .view.weekly                  │
│                             │  │                                      │
│ GROUP BY:                   │  │ GROUP BY:                            │
│   date, unit_id,            │  │   week_start, unit_id,              │
│   drone_type_id,            │  │   drone_type_id,                    │
│   target_type_id,           │  │   target_type_id,                   │
│   mission_type_id           │  │   mission_type_id                   │
│                             │  │                                      │
│ Pre-aggregated:             │  │ Pre-aggregated:                     │
│   total_flights             │  │   total_flights                     │
│   mine_layering_flights     │  │   mine_layering_flights             │
│   delivery_flights          │  │   delivery_flights                  │
│   personnel_total           │  │   personnel_total                   │
│   destroyed_count           │  │   destroyed_count                   │
│   damaged_count             │  │   damaged_count                     │
│                             │  │                                      │
│ Feeds widgets:              │  │ Feeds widgets:                      │
│  #9  Flight dynamics daily  │  │  #10 Flight dynamics weekly         │
│  #12 Heavy bomber daily     │  │  #13 Mining by unit weekly          │
│                             │  │  #14 Delivery by unit weekly        │
└─────────────────────────────┘  └──────────────────────────────────────┘

┌─────────────────────────────┐  ┌──────────────────────────────────────┐
│ mystic.bub.success.rate     │  │ tau.e.score                          │
│    (custom SQL view)        │  │    (optional, if module installed)   │
│                             │  │                                      │
│ One row per flight:         │  │ External scoring data:              │
│   total_flights = 1         │  │   unit_id, score,                   │
│   successful_flights = 0|1  │  │   score_accrual_time                │
│   fired_at_flights = 0|1    │  │                                      │
│   failed_flights = 0|1      │  │ Feeds widgets:                      │
│                             │  │  #17 E-scores by unit pivot         │
│ read_group SUMs correctly   │  │  #18 E-score distribution pie       │
│                             │  └──────────────────────────────────────┘
│ Feeds widgets:              │
│  #7 Success rates pivot     │
└─────────────────────────────┘
```

## Widget Layout (matches PDF section order)

```
┌─────────────────────────────────────────────────────────────────┐
│ H1: Ключові показники ефективності БпС {unit} за {period}      │
├─────────────────────────────────────────────────────────────────┤
│ H2: Результати роботи БПЛА типу Mavic (розвідка, спостереження)│
│                                                                 │
│ #1  [PIVOT]  Нальот розвідки (unit × drone_type → duration)     │
│ #2  [BAR]    Нальот розвідки за підрозділами                    │
│ #3  [BAR▓]   Нальот розвідки щоденно (30d, stacked by unit)    │
│═══════════════════════ PAGE BREAK ══════════════════════════════│
│ H3: Результати роботи ударних БпС за період                    │
│                                                                 │
│ #4  [PIVOT]  Ураження цілей (target × drone_type → qty)        │
│ #5  [PIE]    Розподіл уражень за типом цілі          [50% w]   │
│ #6  [PIVOT]  Ураження особового складу (result_200 + 300)       │
│═══════════════════════ PAGE BREAK ══════════════════════════════│
│ H4: Відомості по успішності використанню БпЛА                  │
│                                                                 │
│ #7  [PIVOT]  Успішність вильотів (total/success/fail by type)   │
│ #8  [PIVOT]  Причини невдач FPV (result × unit → count)         │
│═══════════════════════ PAGE BREAK ══════════════════════════════│
│ H5: Динаміка вильотів БпЛА                                     │
│                                                                 │
│ #9  [LINE]   Динаміка щоденно (30d, series=drone_type)          │
│ #10 [LINE]   Динаміка щотижнево (1yr, series=drone_type)        │
│═══════════════════════ PAGE BREAK ══════════════════════════════│
│ H6: Додаткові відомості по використанню БпЛА                   │
│                                                                 │
│ #11 [PIVOT]  Спецзавдання (unit × mission_type → count)         │
│ #12 [LINE]   Важкі бомбардувальники щоденно (30d)               │
│ #13 [BAR▓]   Мінування щотижнево (1yr, stacked by unit)        │
│ #14 [BAR▓]   Доставки щотижнево (1yr, stacked by unit)         │
│═══════════════════════ PAGE BREAK ══════════════════════════════│
│ H7: Втрати БпЛА                                                │
│                                                                 │
│ #15 [PIVOT]  Втрати важких бомберів (model × unit → count)      │
│ #16 [PIVOT]  Втрати розвідувальних коптерів (unit → count)      │
│═══════════════════════ PAGE BREAK ══════════════════════════════│
│ H8: E-бали за період  (conditional: tau_e_score installed)      │
│                                                                 │
│ #17 [PIVOT]  E-бали за підрозділами (unit → score:sum)           │
│ #18 [PIE]    Розподіл E-балів                                   │
└─────────────────────────────────────────────────────────────────┘
```

## Domain Filtering Chain

```
Wizard input                    Dashboard config              Widget domain
─────────────                   ────────────────              ─────────────

L2 unit (id=6)  ──────────────► baked into every   ────────► [('unit_id','child_of',6),
                                widget domain                  ...extra filters...]

date_start ─────► default_config.customStart ──────► period mechanism
date_end   ─────► default_config.customEnd          applies date_field_id
                  filterType: "date"                filter automatically

                                                  Widgets with override_period
                                                  ignore dashboard dates and
                                                  use their own window:
                                                    last_month  = 30 days back
                                                    this_year   = 1 year back
```

## What's NOT included (external data)

```
PDF Section                          Why excluded
───────────────────────────────────  ─────────────────────────────────
Combat formation positions           tau.combat.formation (manual/GS)
Copter issuance (видача)             No source in core flights data
NRK logistics                        fa3a.nrk.missions (GS import)
LBZ line density                     Manual measurements
Repair intake table                  No model exists
DSZI/NRK rating screenshots          3rd party system captures
Sections 6-7 (narrative)             Commander-written text
Vitality coefficient                 Cross-period ratio, not supported
```

## PDF Section → Implementation Map

Every section from "Тиждень БУБ 63" PDF mapped to its dashboard implementation or marked `-` if excluded.

| PDF Section Title (UA) | Implementation |
|---|---|
| **Щільність екіпажів на лінії ЛБЗ** (line measurements header) | `-` |
| **Кількість позицій, задіяних в бойовому порядку в розрізі підрозділів** (combat formation positions) | `-` |
| **Забезпечення спостереження розрахунками БпЛА за період** (surveillance provision table) | Pivot #1 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('drone_type_id.code','in',['reconnaissance-copter','reconnaissance-wing'])], ['duration:sum'], ['unit_id','drone_type_id'])` |
| **Забезпечення спостереження підрозділами за тиждень** (surveillance bar chart by unit) | Bar #2 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('drone_type_id.code','in',['reconnaissance-copter','reconnaissance-wing'])], ['duration:sum'], ['unit_id'])`, series=`drone_type_id` |
| **Кількість годин спостереження по підрозділах (по днях)** (surveillance daily stacked) | Stacked bar #3 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('drone_type_id.code','in',['reconnaissance-copter','reconnaissance-wing'])], ['duration:sum'], ['date:day','unit_id'])`, override_period=last_month |
| **Кількість годин спостереження по підрозділах (по тижнях)** (surveillance weekly stacked — 1yr historical) | `-` (`fa.drone.flight.report.view.weekly` does not carry `duration` field — only flight counts are pre-aggregated in the SQL view) |
| **Видача та витрата Mavic та Autel** (copter consumption: issuance + losses + lifetime%) | `-` (issuance data lives in `fa3a.dron.consumption` which is synced from Google Sheets; no issuance/handover tracking in core `bbps.drone.flight`) |
| **Втрати Mavic та Autel, за період (по днях)** (copter loss daily bar+line chart) | `-` (source is `fa3a.dron.consumption` — GS-synced model outside core flight data) |
| **Втрати Mavic та Autel (по тижнях)** (copter loss weekly chart) | `-` (source is `fa3a.dron.consumption` — GS-synced model outside core flight data) |
| **Час життя Mavic/Autel (годин)** (copter lifetime hours %) | `-` (cross-period ratio computed from `fa3a.dron.consumption` across consecutive weekly BUB reports) |
| **Mavic та Autel прийняті на ремонт від підрозділів** (copters accepted for repair) | `-` (no repair-tracking model exists anywhere in the codebase — manually entered in PDF) |
| **Втрати важких бомберів** (heavy bomber losses by model, current vs previous week) | Pivot #15 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('drone_state_id.code','in',['destroyed','lost']), ('drone_type_id.code','=','heavy-bomber')], ['__count'], ['drone_model_id','unit_id'])`. Previous-week comparison column: `-` (single-period dashboard cannot show cross-period delta) |
| **Втрати важких бомберів по підрозділах** (heavy bomber losses by unit × model) | Pivot #15 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('drone_state_id.code','in',['destroyed','lost']), ('drone_type_id.code','=','heavy-bomber')], ['__count'], ['drone_model_id','unit_id'])`, row=`drone_model_id`, col=`unit_id` |
| **Розрахункові показники втрати важких бомберів** (vitality coefficient: flights/losses ratio, current vs previous) | `-` (requires dividing total flights by losses AND comparing two periods — neither ratio computation nor cross-period comparison is expressible via single `read_group`) |
| **Результати роботи ударних БпС за період** (target hits by drone type) | Pivot #4 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('result_id.code','in',['destroyed','damaged']), ('target_type_id.code','not in',['personnel','mine-layering','delivery'])], ['result_quantity:sum'], ['target_type_id','drone_type_id'])` |
| **Розподіл уражень (pie chart)** (target distribution) | Pie #5 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('result_id.code','in',['destroyed','damaged']), ('target_type_id.code','not in',['personnel','mine-layering','delivery'])], ['result_quantity:sum'], ['target_type_id'])` |
| **Ураження особового складу** (personnel 200/300) | Pivot #6 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2)], ['result_200:sum','result_300:sum'], ['unit_id'])` |
| **Відомості по успішності використанню БпЛА за період** (success rates by drone type × unit) | Pivot #7 on `mystic.bub.success.rate` (custom SQL view: 1 row per flight with binary category flags) — `read_group([('unit_id','child_of',L2)], ['total_flights:sum','successful_flights:sum','fired_at_flights:sum','failed_flights:sum'], ['drone_type_id','unit_id'])`. Percentages not shown — raw counts only because `read_group` cannot compute ratios |
| **Кількість вильотів БпЛА у динаміці (по днях)** (flight dynamics daily line) | Line #9 on `fa.drone.flight.report.view.daily` — `read_group([('unit_id','child_of',L2)], ['total_flights:sum'], ['date:day','drone_type_id'])`, override_period=last_month |
| **Кількість вильотів БпЛА у динаміці (по тижнях)** (flight dynamics weekly line — 1yr) | Line #10 on `fa.drone.flight.report.view.weekly` — `read_group([('unit_id','child_of',L2)], ['total_flights:sum'], ['week_start:week','drone_type_id'])`, date_field=`week_start`, override_period=this_year |
| **Частка та співвідношення кількості неуспішних вильотів FPV** (FPV failure reasons with % by unit) | Pivot #8 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('drone_type_id.code','=','fpv-kamikaze'), ('result_id.category','=','failure')], ['__count'], ['result_id','unit_id'])`. Percentages not shown — `read_group` returns counts, not ratios |
| **Задачі підтримки та показники за період** (support tasks: mining/delivery/interception) | Pivot #11 on `bbps.drone.flight` — `read_group([('unit_id','child_of',L2), ('mission_type_id.code','in',['mine-layering','delivery','interception'])], ['__count'], ['unit_id','mission_type_id'])`. Mine ammo counts (встановлено перешкод): `-` (stored in `bbps.drone.flight.ammo` O2M, not aggregatable via single widget) |
| **Динаміка вильотів по типам місій для важких бомберів (по днях)** (heavy bomber missions daily) | Line #12 on `fa.drone.flight.report.view.daily` — `read_group([('unit_id','child_of',L2), ('drone_type_id.code','=','heavy-bomber')], ['total_flights:sum'], ['date:day','mission_type_id'])`, override_period=last_month |
| **Динаміка вильотів по типам місій для важких бомберів (по тижнях)** (heavy bomber missions weekly — 1yr) | `-` (not in current widget set — trivially addable: Line on `fa.drone.flight.report.view.weekly` with `('drone_type_id.code','=','heavy-bomber')`, x=`week_start`, series=`mission_type_id`) |
| **Кількість успішних вильотів по задачам мінування (по днях)** (mine layering daily stacked by unit) | `-` (not in current widget set — addable: Stacked bar on `fa.drone.flight.report.view.daily`, y=`mine_layering_flights:sum`, series=`unit_id`) |
| **Кількість успішних вильотів по задачам мінування (по тижнях)** (mine layering weekly stacked by unit) | Stacked bar #13 on `fa.drone.flight.report.view.weekly` — `read_group([('unit_id','child_of',L2)], ['mine_layering_flights:sum'], ['week_start:week','unit_id'])`, date_field=`week_start`, override_period=this_year |
| **Кількість успішних вильотів по задачам доставки (по днях)** (delivery daily stacked by unit) | `-` (not in current widget set — addable: Stacked bar on `fa.drone.flight.report.view.daily`, y=`delivery_flights:sum`, series=`unit_id`) |
| **Кількість успішних вильотів по задачам доставки (по тижнях)** (delivery weekly stacked by unit) | Stacked bar #14 on `fa.drone.flight.report.view.weekly` — `read_group([('unit_id','child_of',L2)], ['delivery_flights:sum'], ['week_start:week','unit_id'])`, date_field=`week_start`, override_period=this_year |
| **Участь у програмі ДСЗІ за березень** (E-score table + pie) | Pivot #17 on `tau.e.score` — `read_group([('unit_id','child_of',L2)], ['score:sum'], ['unit_id'])`, date_field=`score_accrual_time`. Pie #18 on `tau.e.score` — x=`unit_id`, y=`score:sum`. Both conditional on `tau_e_score` module being installed |
| **Рейтинг у програмі по підтвердженню ураження (ТОП 50)** (DSZI rating screenshot) | `-` (screenshot pasted from external DSZI web platform — dark-themed UI, not generated by any Odoo module) |
| **Рейтинг у програмі по логістиці НРК** (NRK logistics rating bar chart) | `-` (screenshot pasted from external NRK logistics rating system) |
| **Відомості по використанню НРК за період** (NRK tasks table: logistics, evac 200/300, evac equipment, mining, fire watch) | `-` (source is `fa3a.nrk.missions` — imported from Google Sheets via `flights_analysis_3a_nrk`; no NRK mission type or cargo/weight/distance fields exist in core `bbps.drone.flight`) |
| **Перевезена вага (кг) (по тижнях)** (transported weight weekly chart) | `-` (source is `fa3a.nrk.missions.result_weight` — no weight field exists in core flight data) |
| **Поточні та планові проекти та операції** (Section 6 — operations narrative: special ops, surveillance, FPV, bombers, wings, NRK, misc) | `-` (free-text written by commander — not data-driven) |
| **Проблемні питання** (Section 7 — supply issues: FPV shortages, NRK nomenclature gaps, ОЗМ-72 mining shortages) | `-` (free-text written by commander — not data-driven) |
