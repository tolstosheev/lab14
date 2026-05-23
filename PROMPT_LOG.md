# Prompt Log

## Задание 1: Разработка сборщика данных на Go
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Разработай Go-программу для сбора демографических данных из открытых источников (вариант 26 — Росстат API). Используй горутины для параллельного сбора данных, канал для передачи записей, пакетную запись в NDJSON. Обработай ошибки HTTP и JSON."

**Результат:** Исходный API Росстата (ЕМИСС) не имеет открытой регистрации для физических лиц, поэтому источник данных заменён на World Bank API — открытый REST API с демографическими показателями по РФ. Реализован сборщик на Go с 5 индикаторами (SP.POP.TOTL, SP.DYN.CBRT.IN, SP.DYN.CDRT.IN, SP.DYN.LE00.IN, SP.URB.TOTL). Горутины для параллельных HTTP-запросов, sync.WaitGroup, канал для результатов. Данные за 2015–2024 записываются в NDJSON. Unit-тесты с httptest и интеграционные тесты с реальным API.

### Промпт 2
**Промпт:** "Проведи code review Go-сборщика. Найди проблемы производительности, стиля, безопасности. Улучши тестовое покрытие: используй table-driven тесты, параметризацию, helper-функции для тестового сервера. Добавь тесты на граничные случаи (пустые данные, ошибки записи)."

**Результат:** Исправлены проблемы: HTTP-клиент вынесен в package-level переменную, годы сортируются для стабильного вывода, добавлена функция writeRecords с валидацией ошибок, удалён неиспользуемый указатель Indicator из WBSeries. Тесты переписаны: table-driven для fetchIndicatorFromURL (6 сценариев), table-driven для ошибок (5 сценариев), параметризованный wbURL, тесты writeRecords с TempDir, тест согласованности urban_pct, round-trip JSON сериализация. Итого 21 тест, все проходят.

### Итого
- Количество промптов: 2
- Что исправлено вручную: исправлена ошибка парсинга года — добавлена проверка ошибки fmt.Sscanf при преобразовании строки года в int
- Время: ~30 мин

## Задание 2: Буферизация и пакетная запись
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Реализуй BatchedWriter — буферизированный писатель для пакетной записи DemographicRecord в NDJSON. Пакетная запись при достижении BATCH_SIZE записей или по таймауту BATCH_TIMEOUT. Используй sync.Mutex для потокобезопасности, фоновую горутину с тикером."

**Результат:** Реализован BatchedWriter: NewBatchedWriter, Add с проверкой batchSize, flush с JSON-кодированием, Close с завершением фоновой горутины через done-канал. Фоновая горутина с time.Ticker и select на done-канал. Константы BATCH_SIZE=5, BATCH_TIMEOUT=5s. main() переписан на использование BatchedWriter. Все 21 старых теста проходят.

### Промпт 2
**Промпт:** "Проведи code review BatchedWriter. Найди проблемы производительности, корректности, безопасности. Улучши тестовое покрытие: table-driven тесты для конструктора, функциональные тесты для batch-size триггера, timeout триггера, Close, пустых записей, множественных батчей, невалидного пути."

**Результат:** Code review: добавлена валидация batchSize > 0 и batchTimeout > 0 в NewBatchedWriter (предотвращение panic в time.NewTicker при неположительном таймауте). Тесты: table-driven TestNewBatchedWriter (5 сценариев: валидные параметры, нулевой/отрицательный batchSize, нулевой/отрицательный timeout); TestBatchedWriter_InvalidPath; TestBatchedWriter_BatchSizeTriggersFlush (4 записи с batchSize=2 → 2 флаша); TestBatchedWriter_CloseFlushesRemaining; TestBatchedWriter_EmptyRecords (Close без Add → пустой файл); TestBatchedWriter_MultipleBatches (7 записей с batchSize=3); TestBatchedWriter_TimeoutTriggersFlush (1 запись, 50ms timeout → автоматический флаш). Итого 29 тестов, все проходят.

### Итого
- Количество промптов: 2
- Что исправлено вручную: —
- Время: ~15 мин

## Задание 3: Graceful shutdown
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Реализуй graceful shutdown. Добавь обработку SIGINT/SIGTERM через signal.Notify. Передавай context.Context в fetchIndicatorFromURL (NewRequestWithContext) и collectDemographics. При сигнале — отмена контекста, прерывание HTTP-запросов, флаш буфера, закрытие соединений."

**Результат:** В fetchIndicatorFromURL добавлен параметр ctx context.Context, httpClient.Get заменён на NewRequestWithContext. В collectDemographics добавлен ctx, пробрасывается во все горутины. В main — context.WithCancel, signal.Notify(os.Interrupt, syscall.SIGTERM), горутина отмены контекста, httpClient.CloseIdleConnections() после записи. Все 29 тестов обновлены (context.Background()), проходят.

### Промпт 2
**Промпт:** "Проведи code review graceful shutdown. Добавь тесты на отмену контекста: cancelled context в fetchIndicatorFromURL и collectDemographics."

**Результат:** Code review — замечаний нет: контекст корректно проброшен, сигналы обрабатываются, CloseIdleConnections вызывается. Добавлены тесты: TestFetchIndicatorFromURLCancelledContext (отменённый контекст → ошибка), TestCollectDemographicsCancelled (отменённый контекст → пустой слайс). Итого 31 тест, все проходят.

### Итого
- Количество промптов: 2
- Что исправлено вручную: исправлена проверка в TestCollectDemographicsCancelled — collectDemographics возвращает nil-слайс при пустом результате (корректное поведение Go), а не пустой ненулевой слайс; тест заменён с records == nil на len(records) != 0
- Время: ~15 мин

## Задание 4: Импорт данных в Polars
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Создай Python-скрипт, который загружает NDJSON демографических данных в Polars DataFrame. Выведи первые 5 строк, shape, типы колонок, количество пропусков."

**Результат:** Созданы analyzer/__init__.py, analyzer/main.py (функция load_demographic_data + main с head(5), shape, dtypes, null_count), analyzer/requirements.txt (polars, duckdb, plotly, matplotlib, pytest). Скрипт запускается, данные загружаются: 10 строк x 10 колонок, пропусков нет.

### Промпт 2
**Промпт:** "Проведи code review Python-скрипта. Добавь тесты — успешная загрузка, отсутствующий файл, соответствие колонок, типы данных."

**Результат:** Code review — удалён неиспользуемый import sys. Добавлены analyzer/tests/__init__.py и analyzer/tests/test_main.py (4 теста: test_load_data_success, test_load_data_missing_file, test_load_data_columns_match, test_load_data_types). Все проходят.

### Промпт 3
**Промпт:** "Улучши тестовое покрытие Python-скрипта. Добавь тесты на пустой NDJSON, невалидный JSON, null-значения в полях."

**Результат:** Добавлены 3 теста: test_load_data_empty (пустой файл → ошибка), test_load_data_invalid_json (битый JSON → ошибка), test_load_data_with_nulls (null-поля корректно загружаются). Итого 7 тестов, все проходят.

### Итого
- Количество промптов: 3
- Что исправлено вручную: исправлена кодировка вывода — при запуске на Windows (cp1251) `print(df.head(5))` падал с `UnicodeEncodeError` из-за кириллицы; исправлено установкой `PYTHONIOENCODING=utf-8`
- Время: ~15 мин

## Задание 5: Очистка и валидация данных
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Реализуй функцию clean_demographic_data в analyzer/main.py. Удаление дубликатов по году, заполнение null-полей (population/urban_population → 0, rates → медиана, urban_pct → пересчёт). Вывод количества изменений на каждом шаге."

**Результат:** Добавлена clean_demographic_data: unique(subset=["year"]) для дубликатов, fill_null(0) для population/urban_population, fill_null(median) для birth_rate/death_rate/life_expectancy, условный when/then для пересчёта urban_pct. main() переписан — вывод до/после очистки. Данные чистые (0 дубликатов, 0 пропусков). Все 7 тестов проходят.

### Промпт 2
**Промпт:** "Добавь тесты на clean_demographic_data: дубликаты, null population → 0, null rate → 0, пустой DataFrame, чистые данные неизменны."

**Результат:** Добавлены 5 тестов: test_clean_removes_duplicates (2 строки с годом 2020 → 1 строка), test_clean_fills_population_null (population=None → 0), test_clean_fills_rate_null (birth_rate=None → 0.0 при медиане None), test_clean_empty_dataframe (пустой DF → пустой DF), test_clean_clean_data_unchanged (чистые данные не меняются). Все 12 тестов проходят.

### Промпт 3
**Промпт:** "Заполни task5.md документацией шагов очистки данных."

**Результат:** task5.md заполнен — описание каждого шага очистки, edge cases, результаты выполнения, список тестов, ручное исправление.

### Итого
- Количество промптов: 3
- Что исправлено вручную: (1) `fill_null(None)` при медиане None падает с `ValueError` — добавлен fallback `0.0`. (2) Относительный путь `../data/demographic_data.json` резолвится от CWD, а не от скрипта — исправлено на `Path(__file__).parent`. (3) Неиспользуемый `import os` в `analyzer/main.py` — удалён.
- Время: ~25 мин

## Задание 6: Агрегационный анализ
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Реализуй aggregate_data в analyzer/main.py: группировка по периодам 2015–2019 и 2020–2024 с COUNT, SUM, AVG, MIN, MAX для всех числовых полей."

**Результат:** Добавлена функция `aggregate_data`: создание поля `period` через `pl.when`, группировка `group_by("period").agg(...)`, вывод по периодам и тотально. Вызов в `main()` после очистки. Данные: 2 периода по 5 лет, все агрегаты корректны.

### Промпт 2
**Промпт:** "Добавь тесты на aggregate_data: два периода, один период, пустой DataFrame."

**Результат:** Добавлены 3 теста: test_aggregate_two_periods (10 лет → 2 периода по 5), test_aggregate_single_period (3 года → 1 период), test_aggregate_empty_dataframe (пустой DF → 0 строк). Все 15 тестов проходят.

### Промпт 3
**Промпт:** "Переделай тесты aggregate_data на параметризованные (pytest.mark.parametrize) и table-driven стиль везде где возможно. Добавь edge case тесты: граничные годы, не последовательные года, одна строка, null-значения."

**Результат:** 5 отдельных тестов объединены в параметризованный `test_aggregate_periods` с 7 сценариями (полная декада, половины, граница 2019/2020, пропуски, одиночные строки в каждом периоде). Оставлены отдельные тесты для пустого DF и null-значений (не вписываются в параметризацию). Итого 21 тест.

### Промпт 4
**Промпт:** "Создай task6.md с документацией агрегационного анализа и таблицами результатов."

**Результат:** task6.md заполнен — описание агрегатов, таблицы AVG/SUM/MIN/MAX по периодам, ключевые наблюдения, список тестов.

### Итого
- Количество промптов: 4
- Что исправлено вручную: исправлен тест `test_aggregate_with_nulls` — `pl.col().count()` в Polars считает только не-null значения, ожидание `[2]` заменено на `[1]`
- Время: ~20 мин

## Задание 7: Сохранение в Parquet
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Реализуй сохранение очищенного DataFrame в Parquet (один файл). Функция save_to_parquet, вызов в main() после агрегации."

**Результат:** Добавлена `save_to_parquet(df, path)` с `df.write_parquet(path)`. Вызов в `main()` после `aggregate_data()`. Файл `data/demographic_data.parquet` (4567 bytes, 10 rows × 10 columns).

### Промпт 2
**Промпт:** "Добавь тесты на save_to_parquet: успешное сохранение, невалидный путь, round-trip."

**Результат:** Добавлены 3 теста: test_save_parquet_success (файл существует, shape/columns совпадают), test_save_parquet_invalid_path (ошибка), test_save_parquet_roundtrip (значения после чтения совпадают). Все 24 теста проходят.

### Итого
- Количество промптов: 2
- Что исправлено вручную: —
- Время: ~10 мин

## Задание 8: Анализ через DuckDB (SQL)
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Создай duckdb_analysis.py с SQL-запросом к Parquet: фильтрация WHERE year BETWEEN, группировка по периодам, сортировка. Замер времени выполнения, сравнение с Polars."

**Результат:** Создан `analyzer/duckdb_analysis.py` — функции `analyze_with_duckdb` (SQL к Parquet) и `compare_performance` (Polars vs DuckDB). SQL: `CASE WHEN year < 2020 THEN '2015-2019' ELSE '2020-2024' END`, `GROUP BY`, `ORDER BY`. Производительность на 10 rows: Polars 0.0013s vs DuckDB 0.0051s (DuckDB медленнее в 0.26x из-за накладных расходов на малом объёме).

### Промпт 2
**Промпт:** "Добавь тесты для DuckDB анализа: периоды, агрегаты, пустые данные, невалидный путь, smoke-тест compare_performance."

**Результат:** Добавлены 6 тестов: test_duckdb_returns_correct_periods, test_duckdb_all_years, test_duckdb_aggregate_values, test_duckdb_invalid_path, test_duckdb_empty_data, test_compare_performance_runs. Исправлен импорт в `main.py` (try/except для запуска и как модуля), установлен pyarrow. Все 30 тестов проходят.

### Промпт 3
**Промпт:** "Создай task8.md с результатами DuckDB запроса и сравнением производительности."

**Результат:** Создан `task8.md` с таблицей агрегатов по периодам (население -2.8M, рождаемость -2.42, смертность +1.12), графиком изменений и сравнением Polars (0.0016s) vs DuckDB (0.0052s, в 0.31x медленнее на 10 rows).

- Время: ~15 мин

## Задание 9: Визуализация результатов
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Реализуй 2 визуализации: временной ряд (Matplotlib) и сравнение периодов (Plotly). Сохранить в файлы."

**Результат:** Создан `analyzer/visualize.py` с двумя функциями: `plot_trends` (Matplotlib, двойная ось Y — рождаемость/смертность слева и продолжительность жизни справа по годам, сохранён в `data/charts/demographic_trends.png`, 121KB) и `plot_period_comparison` (Plotly, группированные столбцы по 4 метрикам для периодов 2015–2019 и 2020–2024, сохранён в `data/charts/period_comparison.html`, 4.8MB, интерактивный). Обновлён `main.py` — вызов визуализации после DuckDB анализа. Установлен plotly (не было в окружении).

### Промпт 2
**Промпт:** "Добавь тесты для визуализации: создание файлов, обработка ошибок."

**Результат:** Добавлены 4 теста: test_plot_trends_creates_png, test_plot_trends_invalid_dir, test_plot_period_comparison_creates_html, test_plot_period_comparison_invalid_path. Все 34 теста проходят.

### Промпт 3
**Промпт:** "Создай task9.md с описанием графиков, скриншотом и таблицей сравнения периодов."

**Результат:** Создан `task9.md` — описание двух графиков, встроенный скриншот PNG, таблица сравнения периодов с изменением метрик, технические детали.

### Итого
- Количество промптов: 3
- Что исправлено вручную: установлен plotly (не было в окружении)
- Время: ~10 мин

## Задание 10: README документация
**Инструмент:** opencode (big-pickle)

### Промпт 1
**Промпт:** "Подготовить README с архитектурой конвейера, инструкцией по запуску, примерами запросов и графиков."

**Результат:** Полностью переписан `README.md` — добавлена схема конвейера (Go → NDJSON → Polars → Parquet → DuckDB → визуализация), таблица индикаторов World Bank, инструкция для Windows/Linux/macOS, пример SQL-запроса, таблица агрегации по периодам, сравнение производительности, скриншот графика.

### Итого
- Количество промптов: 1
- Что исправлено вручную: —
- Время: ~5 мин
