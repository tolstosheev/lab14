# Лабораторная работа №14 — Конвейеры обработки данных

**Студент:** Толстошеев Даниил Олегович  
**Группа:** 220032-11  
**Вариант:** 26 — Анализ демографических данных  
**Сложность:** средняя

## Архитектура конвейера

```
┌─────────────┐     NDJSON      ┌──────────────┐    Parquet    ┌─────────────┐
│  Go-сборщик  │ ──────────────→│  Polars      │ ────────────→│   DuckDB    │
│  (goroutines │                │  (очистка,   │              │   (SQL      │
│   + каналы)  │                │   агрегация) │              │    анализ)  │
└─────────────┘                └──────────────┘              └──────┬──────┘
       │                                                            │
       │ JSON (NDJSON)                                              │
       ▼                                                            ▼
┌─────────────┐                                          ┌──────────────────┐
│  World Bank  │                                          │  Визуализация    │
│  API         │                                          │  Matplotlib      │
│  5 запросов  │                                          │  + Plotly        │
└─────────────┘                                          └──────────────────┘
```

### Этапы обработки

1. **Сбор данных** (Go) — 5 горутин запрашивают World Bank API, пакетная запись в NDJSON, graceful shutdown
2. **Импорт** (Polars) — `pl.read_ndjson()`, проверка схемы и типов
3. **Очистка** (Polars) — удаление дубликатов, заполнение пропусков, пересчёт urban_pct
4. **Агрегация** (Polars) — группировка по периодам 2015–2019 / 2020–2024, статистики COUNT/SUM/AVG/MIN/MAX
5. **Экспорт** (Polars) — сохранение в Parquet (`write_parquet`)
6. **SQL-анализ** (DuckDB) — запросы через `read_parquet()`, сравнение производительности с Polars
7. **Визуализация** (Matplotlib + Plotly) — временной ряд и сравнение периодов

## Технологии

| Компонент | Технология | Назначение |
|-----------|-----------|-----------|
| Сборщик | Go 1.26 | HTTP-запросы, горутины, каналы, пакетная запись |
| Обработка | Python 3.13 + Polars | Импорт, очистка, агрегация, Parquet |
| Анализ | DuckDB | SQL-запросы к Parquet |
| Визуализация | Matplotlib + Plotly | Графики (PNG + интерактивный HTML) |
| Тесты | pytest (Python) + testing (Go) | Модульное тестирование |

## Установка и запуск

### Требования

- Go 1.26+
- Python 3.13+
- pip

### 1. Python-окружение

```bash
pip install -r analyzer/requirements.txt
```

Зависимости: `polars`, `pyarrow`, `duckdb`, `plotly`, `matplotlib`, `pytest`

### 2. Go-сборщик

```bash
cd collector
go build -o ../collector.exe .   # Windows
go build -o ../collector .       # Linux/macOS
cd ..
```

### 3. Запуск конвейера

**Windows (PowerShell):**
```powershell
$env:PYTHONIOENCODING='utf-8'
.\collector.exe
python analyzer\main.py
```

**Linux/macOS:**
```bash
./collector
python analyzer/main.py
```

Сборщик сохраняет данные в `data/demographic_data.json`, анализатор читает их и создаёт `data/demographic_data.parquet` + графики в `data/charts/`.

## Тестирование

### Go-тесты (31 тест)

```bash
cd collector
go test -v ./...
go vet ./...
```

### Python-тесты (34 теста)

```bash
python -m pytest analyzer/tests/ -v
```

## Данные

### Источник
World Bank API — 5 демографических индикаторов для России (2015–2024):

> **Примечание:** Исходный источник по варианту — Росстат API (ЕМИСС) — не предоставляет открытую регистрацию для физических лиц, поэтому данные собираются из World Bank API (открытый REST API). Замена согласована, все показатели соответствуют варианту 26.

| Индикатор | Код | Описание |
|-----------|-----|----------|
| SP.POP.TOTL | Население | Общая численность |
| SP.DYN.CBRT.IN | Рождаемость | Рождений на 1000 чел. |
| SP.DYN.CDRT.IN | Смертность | Смертей на 1000 чел. |
| SP.DYN.LE00.IN | Продолжительность жизни | Ожидаемая при рождении |
| SP.URB.TOTL | Городское население | Численность |

### Форматы

- **NDJSON** (`data/demographic_data.json`) — сырые данные от сборщика
- **Parquet** (`data/demographic_data.parquet`) — очищенные данные для анализа

## Примеры SQL-запросов (DuckDB)

```sql
-- Средние показатели по периодам
SELECT
    CASE WHEN year < 2020 THEN '2015-2019' ELSE '2020-2024' END AS period,
    COUNT(*) AS count,
    AVG(population) AS population_avg,
    AVG(birth_rate) AS birth_rate_avg,
    AVG(death_rate) AS death_rate_avg,
    AVG(life_expectancy) AS life_exp_avg,
    AVG(urban_pct) AS urban_pct_avg
FROM read_parquet('data/demographic_data.parquet')
WHERE year BETWEEN 2015 AND 2024
GROUP BY period
ORDER BY period;
```

## Результаты анализа

### Агрегация по периодам

| Период | Население (среднее) | Рождаемость | Смертность | Продолж. жизни | Городское население |
|--------|-------------------|------------|------------|---------------|-------------------|
| 2015–2019 | 145.16M | 11.48 | 12.62 | 72.21 | 74.45% |
| 2020–2024 | 144.32M | 9.06 | 13.74 | 72.10 | 74.88% |

### Производительность

| Инструмент | Время (10 строк) |
|-----------|-----------------|
| Polars | 0.0016s |
| DuckDB | 0.0052s |

На малом объёме DuckDB уступает Polars из-за накладных расходов SQL-движка.

## Визуализация

### Временной ряд

![Demographic Trends](data/charts/demographic_trends.png)

### Сравнение периодов

Интерактивный HTML-график: `data/charts/period_comparison.html`

> **Примечание:** HTML-график использует Plotly CDN для загрузки JavaScript. Для полной интерактивности требуется подключение к интернету. При локальном открытии графика без интернета отображается статическая версия.
