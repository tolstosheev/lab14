# Задание 8: Анализ через DuckDB (SQL)

## Цель
Выполнить SQL-запрос к Parquet-файлу через DuckDB: фильтрация по годам, группировка по периодам, агрегатные функции. Сравнить производительность с Polars.

## SQL-запрос
```sql
SELECT
    CASE WHEN year < 2020 THEN '2015-2019' ELSE '2020-2024' END AS period,
    COUNT(*) AS count,
    AVG(population) AS population_avg,
    SUM(population) AS population_sum,
    AVG(birth_rate) AS birth_rate_avg,
    AVG(death_rate) AS death_rate_avg,
    AVG(life_expectancy) AS life_exp_avg,
    AVG(urban_population) AS urban_pop_avg,
    AVG(urban_pct) AS urban_pct_avg
FROM read_parquet(?)
WHERE year BETWEEN 2015 AND 2024
GROUP BY period
ORDER BY period
```

## Результаты

| period     | count | population_avg | population_sum | birth_rate_avg | death_rate_avg | life_exp_avg | urban_pop_avg | urban_pct_avg |
|------------|-------|---------------|----------------|----------------|----------------|--------------|---------------|---------------|
| 2015–2019  | 5     | 145.16M       | 725.80M        | 11.48          | 12.62          | 72.21        | 108.08M       | 74.45%        |
| 2020–2024  | 5     | 144.32M       | 721.59M        | 9.06           | 13.74          | 72.10        | 108.06M       | 74.88%        |

### Наблюдения
- **Население**: снижение с 145.16M до 144.32M (среднее за период)
- **Рождаемость**: падение с 11.48 до 9.06 (существенный спад)
- **Смертность**: рост с 12.62 до 13.74
- **Ожидаемая продолжительность жизни**: стабильна (~72.1–72.2)
- **Урбанизация**: доля городского населения выросла с 74.45% до 74.88%

## Сравнение производительности

| Инструмент | Время    | Относительно |
|-----------|----------|--------------|
| Polars    | 0.0016s  | 1.00x        |
| DuckDB    | 0.0052s  | 0.31x        |

DuckDB медленнее Polars на малом объёме данных (10 записей) из-за накладных расходов на запуск и парсинг SQL. На больших датасетах DuckDB обычно показывает лучшую производительность за счёт оптимизатора запросов.
