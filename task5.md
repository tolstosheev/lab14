# Задание 5: Очистка и валидация данных

## Описание
Очистка демографических данных, загруженных из World Bank API, с использованием Polars.
Функция `clean_demographic_data` в `analyzer/main.py` выполняет 3 этапа очистки.

## Шаги очистки

### 1. Удаление дубликатов по году
```python
df = df.unique(subset=["year"], keep="first")
```
- Удаляются строки с повторяющимся годом, остаётся первое вхождение
- Логируется количество удалённых дубликатов

### 2. Обработка пропусков

**2a. Population / Urban Population — заполнение нулями:**
```python
df = df.with_columns(df[col].fill_null(0).alias(col))
```
- `population` (int64) — общая численность населения
- `urban_population` (int64) — городское население
- Пропуски заполняются `0`, так как эти поля — счётчики, отсутствие данных приравнивается к нулю

**2b. Birth Rate / Death Rate / Life Expectancy — заполнение медианой:**
```python
median = df[col].median()
fill = 0.0 if median is None else median
df = df.with_columns(df[col].fill_null(fill).alias(col))
```
- `birth_rate` (float64) — рождаемость на 1000 человек
- `death_rate` (float64) — смертность на 1000 человек
- `life_expectancy` (float64) — ожидаемая продолжительность жизни
- Пропуски заполняются медианным значением столбца
- **Edge case:** если все значения в столбце `None`, медиана равна `None`, тогда используется `0.0`

**2c. Urban PCT — пересчёт из population / urban_population:**
```python
df = df.with_columns(
    pl.when((pl.col("population") > 0) & (pl.col("urban_population") > 0))
    .then(pl.col("urban_population") / pl.col("population") * 100)
    .otherwise(pl.col("urban_pct"))
    .alias("urban_pct")
)
```
- Если `population > 0` и `urban_population > 0`, процент пересчитывается
- Иначе исходное значение (или `null`) сохраняется

### 3. Приведение типов данных
Типы не меняются — Polars автоматически выводит их при загрузке NDJSON:
- `country`: String
- `year`: Int64
- `population`: Int64
- `birth_rate`: Float64
- `death_rate`: Float64
- `life_expectancy`: Float64
- `urban_population`: Int64
- `urban_pct`: Float64
- `source`: String
- `timestamp`: String

## Результаты
```
Before cleaning:
Shape: 10 rows x 10 columns
Total missing values: 0

Removed 0 duplicate rows
Shape after cleaning: 10 rows x 10 columns

Total missing values after cleaning: 0
```
- Данные из World Bank API не содержат пропусков и дубликатов
- Очистка не изменила данные (10 записей, 0 пропусков)
- Функция корректно обрабатывает граничные случаи: пустой DataFrame, все null в колонке, дубликаты по году

## Тесты
- `test_clean_removes_duplicates` — 2 строки с одинаковым годом → 1 строка
- `test_clean_fills_population_null` — population=None → 0
- `test_clean_fills_rate_null` — birth_rate=None → 0.0 (медиана None → fallback 0.0)
- `test_clean_empty_dataframe` — пустой DF → пустой DF
- `test_clean_clean_data_unchanged` — чистые данные не изменяются

Ручное исправление: `fill_null(None)` при медиане None падает с `ValueError`; добавлен fallback `0.0`.
