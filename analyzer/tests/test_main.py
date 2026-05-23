import polars as pl
import pytest
from pathlib import Path

from analyzer.duckdb_analysis import analyze_with_duckdb, compare_performance
from analyzer.main import load_demographic_data, clean_demographic_data, aggregate_data, save_to_parquet
from analyzer.visualize import plot_trends, plot_period_comparison


SAMPLE_NDJSON = (
    '{"country":"Российская Федерация","year":2020,"population":145245148,'
    '"birth_rate":9.8,"death_rate":14.6,"life_expectancy":71.34,'
    '"urban_population":108483739,"urban_pct":74.7,"source":"world_bank",'
    '"timestamp":"2026-05-23T16:17:16+03:00"}\n'
    '{"country":"Российская Федерация","year":2021,"population":144746762,'
    '"birth_rate":9.6,"death_rate":15.2,"life_expectancy":70.21,'
    '"urban_population":108551483,"urban_pct":75.0,"source":"world_bank",'
    '"timestamp":"2026-05-23T16:17:16+03:00"}'
)

EXPECTED_COLUMNS = [
    "country", "year", "population", "birth_rate", "death_rate",
    "life_expectancy", "urban_population", "urban_pct", "source", "timestamp",
]


def test_load_data_success(tmp_path: Path) -> None:
    file_path = tmp_path / "data.json"
    file_path.write_text(SAMPLE_NDJSON, encoding="utf-8")

    df = load_demographic_data(str(file_path))

    assert df.shape == (2, 10)
    assert df.columns == EXPECTED_COLUMNS
    assert df["year"].to_list() == [2020, 2021]
    assert df["birth_rate"].to_list() == [9.8, 9.6]


def test_load_data_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        load_demographic_data("/nonexistent/path/data.json")


def test_load_data_columns_match(tmp_path: Path) -> None:
    file_path = tmp_path / "data.json"
    file_path.write_text(SAMPLE_NDJSON, encoding="utf-8")

    df = load_demographic_data(str(file_path))

    assert set(df.columns) == set(EXPECTED_COLUMNS)


def test_load_data_types(tmp_path: Path) -> None:
    file_path = tmp_path / "data.json"
    file_path.write_text(SAMPLE_NDJSON, encoding="utf-8")

    df = load_demographic_data(str(file_path))

    assert df.schema["country"] == pl.String
    assert df.schema["year"] == pl.Int64
    assert df.schema["population"] == pl.Int64
    assert df.schema["birth_rate"] == pl.Float64


def test_load_data_empty(tmp_path: Path) -> None:
    file_path = tmp_path / "empty.json"
    file_path.write_text("", encoding="utf-8")

    with pytest.raises(Exception):
        load_demographic_data(str(file_path))


def test_load_data_invalid_json(tmp_path: Path) -> None:
    file_path = tmp_path / "bad.json"
    file_path.write_text("{broken json", encoding="utf-8")

    with pytest.raises(Exception):
        load_demographic_data(str(file_path))


def test_load_data_with_nulls(tmp_path: Path) -> None:
    file_path = tmp_path / "nulls.json"
    file_path.write_text(
        '{"country":"Test","year":2020,"population":null,'
        '"birth_rate":10.0,"death_rate":5.0,"life_expectancy":null,'
        '"urban_population":800,"urban_pct":80.0,"source":"test",'
        '"timestamp":"2020-01-01T00:00:00Z"}',
        encoding="utf-8",
    )

    df = load_demographic_data(str(file_path))

    assert df.shape == (1, 10)
    assert df["population"].to_list() == [None]
    assert df["life_expectancy"].to_list() == [None]
    assert df["birth_rate"].to_list() == [10.0]


def build_clean_df(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows)


def test_clean_removes_duplicates() -> None:
    df = build_clean_df([
        {"country": "Test", "year": 2020, "population": 1000, "birth_rate": 10.0,
         "death_rate": 5.0, "life_expectancy": 70.0, "urban_population": 800,
         "urban_pct": 80.0, "source": "test", "timestamp": "2020-01-01"},
        {"country": "Test", "year": 2020, "population": 999, "birth_rate": 9.0,
         "death_rate": 6.0, "life_expectancy": 71.0, "urban_population": 700,
         "urban_pct": 70.0, "source": "test", "timestamp": "2020-01-01"},
    ])

    result = clean_demographic_data(df)

    assert result.shape[0] == 1
    assert result["year"].to_list() == [2020]


def test_clean_fills_population_null() -> None:
    df = build_clean_df([
        {"country": "Test", "year": 2020, "population": None, "birth_rate": 10.0,
         "death_rate": 5.0, "life_expectancy": 70.0, "urban_population": 800,
         "urban_pct": 80.0, "source": "test", "timestamp": "2020-01-01"},
    ])

    result = clean_demographic_data(df)

    assert result["population"].to_list() == [0]


def test_clean_fills_rate_null() -> None:
    df = build_clean_df([
        {"country": "Test", "year": 2020, "population": 1000, "birth_rate": None,
         "death_rate": 5.0, "life_expectancy": 70.0, "urban_population": 800,
         "urban_pct": 80.0, "source": "test", "timestamp": "2020-01-01"},
    ])

    result = clean_demographic_data(df)

    assert result["birth_rate"].to_list() == [0.0]


def test_clean_empty_dataframe() -> None:
    df = pl.DataFrame({
        "country": pl.Series([], dtype=pl.String),
        "year": pl.Series([], dtype=pl.Int64),
        "population": pl.Series([], dtype=pl.Int64),
        "birth_rate": pl.Series([], dtype=pl.Float64),
        "death_rate": pl.Series([], dtype=pl.Float64),
        "life_expectancy": pl.Series([], dtype=pl.Float64),
        "urban_population": pl.Series([], dtype=pl.Int64),
        "urban_pct": pl.Series([], dtype=pl.Float64),
        "source": pl.Series([], dtype=pl.String),
        "timestamp": pl.Series([], dtype=pl.String),
    })

    result = clean_demographic_data(df)

    assert result.shape == (0, 10)


def test_clean_clean_data_unchanged() -> None:
    df = build_clean_df([
        {"country": "Test", "year": 2020, "population": 1000, "birth_rate": 10.0,
         "death_rate": 5.0, "life_expectancy": 70.0, "urban_population": 800,
         "urban_pct": 80.0, "source": "test", "timestamp": "2020-01-01"},
    ])

    result = clean_demographic_data(df)

    assert result["year"].to_list() == [2020]
    assert result["population"].to_list() == [1000]
    assert result["birth_rate"].to_list() == [10.0]


def build_agg_df(years: list[int]) -> pl.DataFrame:
    rows: list[dict] = []
    for y in years:
        rows.append({
            "country": "Test", "year": y, "population": 1000, "birth_rate": 10.0,
            "death_rate": 5.0, "life_expectancy": 70.0, "urban_population": 800,
            "urban_pct": 80.0, "source": "test", "timestamp": "2020-01-01",
        })
    return pl.DataFrame(rows)


@pytest.mark.parametrize(
    "years, exp_periods, exp_counts",
    [
        ([2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024],
         ["2015-2019", "2020-2024"], [5, 5]),
        ([2015, 2016, 2017], ["2015-2019"], [3]),
        ([2020, 2021, 2022, 2023, 2024], ["2020-2024"], [5]),
        ([2019, 2020], ["2015-2019", "2020-2024"], [1, 1]),
        ([2015, 2018, 2022], ["2015-2019", "2020-2024"], [2, 1]),
        ([2021], ["2020-2024"], [1]),
        ([2015], ["2015-2019"], [1]),
    ],
)
def test_aggregate_periods(
    years: list[int], exp_periods: list[str], exp_counts: list[int]
) -> None:
    df = build_agg_df(years)

    result = aggregate_data(df)

    assert result["period"].to_list() == exp_periods
    for col in result.columns:
        if col.endswith("_count"):
            assert result[col].to_list() == exp_counts, f"{col} expected {exp_counts}"


def test_aggregate_empty_dataframe() -> None:
    df = pl.DataFrame({
        "country": pl.Series([], dtype=pl.String),
        "year": pl.Series([], dtype=pl.Int64),
        "population": pl.Series([], dtype=pl.Int64),
        "birth_rate": pl.Series([], dtype=pl.Float64),
        "death_rate": pl.Series([], dtype=pl.Float64),
        "life_expectancy": pl.Series([], dtype=pl.Float64),
        "urban_population": pl.Series([], dtype=pl.Int64),
        "urban_pct": pl.Series([], dtype=pl.Float64),
        "source": pl.Series([], dtype=pl.String),
        "timestamp": pl.Series([], dtype=pl.String),
    })

    result = aggregate_data(df)

    assert result.shape == (0, 31)


def test_aggregate_with_nulls() -> None:
    df = pl.DataFrame([
        {"country": "Test", "year": 2020, "population": 1000, "birth_rate": 10.0,
         "death_rate": 5.0, "life_expectancy": 70.0, "urban_population": 800,
         "urban_pct": 80.0, "source": "test", "timestamp": "2020-01-01"},
        {"country": "Test", "year": 2021, "population": None, "birth_rate": None,
         "death_rate": None, "life_expectancy": None, "urban_population": None,
         "urban_pct": None, "source": "test", "timestamp": "2020-01-01"},
    ])

    result = aggregate_data(df)

    assert result["period"].to_list() == ["2020-2024"]
    assert result["population_count"].to_list() == [1]
    assert result["population_sum"].to_list() == [1000]
    assert result["birth_rate_count"].to_list() == [1]
    assert result["birth_rate_sum"].to_list() == [10.0]


def build_save_df() -> pl.DataFrame:
    return pl.DataFrame({
        "country": ["Test"], "year": [2020], "population": [1000],
        "birth_rate": [10.0], "death_rate": [5.0], "life_expectancy": [70.0],
        "urban_population": [800], "urban_pct": [80.0], "source": ["test"],
        "timestamp": ["2020-01-01"],
    })


def test_save_parquet_success(tmp_path: Path) -> None:
    df = build_save_df()
    path = str(tmp_path / "test.parquet")

    save_to_parquet(df, path)

    assert Path(path).exists()
    loaded = pl.read_parquet(path)
    assert loaded.shape == df.shape
    assert loaded.columns == df.columns


def test_save_parquet_invalid_path() -> None:
    df = build_save_df()

    with pytest.raises(Exception):
        save_to_parquet(df, "/invalid/path/output.parquet")


def test_save_parquet_roundtrip(tmp_path: Path) -> None:
    df = build_save_df()
    path = str(tmp_path / "roundtrip.parquet")

    save_to_parquet(df, path)

    loaded = pl.read_parquet(path)
    assert loaded["year"].to_list() == [2020]
    assert loaded["population"].to_list() == [1000]
    assert loaded["birth_rate"].to_list() == [10.0]


def build_duckdb_df(tmp_path: Path, years: list[int]) -> str:
    rows: list[dict] = []
    for y in years:
        rows.append({
            "country": "Test", "year": y, "population": 1000, "birth_rate": 10.0,
            "death_rate": 5.0, "life_expectancy": 70.0, "urban_population": 800,
            "urban_pct": 80.0, "source": "test", "timestamp": "2020-01-01",
        })
    path = str(tmp_path / "test_duckdb.parquet")
    pl.DataFrame(rows).write_parquet(path)
    return path


def test_duckdb_returns_correct_periods(tmp_path: Path) -> None:
    path = build_duckdb_df(tmp_path, [2019, 2020])

    result = analyze_with_duckdb(path)

    assert result["period"].to_list() == ["2015-2019", "2020-2024"]
    assert result["count"].to_list() == [1, 1]


def test_duckdb_all_years(tmp_path: Path) -> None:
    path = build_duckdb_df(tmp_path, list(range(2015, 2025)))

    result = analyze_with_duckdb(path)

    assert result["period"].to_list() == ["2015-2019", "2020-2024"]
    assert result["count"].to_list() == [5, 5]


def test_duckdb_aggregate_values(tmp_path: Path) -> None:
    path = build_duckdb_df(tmp_path, [2015, 2020])

    result = analyze_with_duckdb(path)

    assert result["population_avg"].to_list() == [1000.0, 1000.0]
    assert result["birth_rate_avg"].to_list() == [10.0, 10.0]
    assert result["death_rate_avg"].to_list() == [5.0, 5.0]


def test_duckdb_invalid_path() -> None:
    with pytest.raises(Exception):
        analyze_with_duckdb("/nonexistent/input.parquet")


def test_duckdb_empty_data(tmp_path: Path) -> None:
    path = str(tmp_path / "empty.parquet")
    pl.DataFrame({
        "country": pl.Series([], dtype=pl.String),
        "year": pl.Series([], dtype=pl.Int64),
        "population": pl.Series([], dtype=pl.Int64),
        "birth_rate": pl.Series([], dtype=pl.Float64),
        "death_rate": pl.Series([], dtype=pl.Float64),
        "life_expectancy": pl.Series([], dtype=pl.Float64),
        "urban_population": pl.Series([], dtype=pl.Int64),
        "urban_pct": pl.Series([], dtype=pl.Float64),
        "source": pl.Series([], dtype=pl.String),
        "timestamp": pl.Series([], dtype=pl.String),
    }).write_parquet(path)

    result = analyze_with_duckdb(path)

    assert result.shape == (0, 9)


def test_compare_performance_runs(tmp_path: Path) -> None:
    path = build_duckdb_df(tmp_path, [2015, 2020])

    compare_performance(path)


def build_viz_df() -> pl.DataFrame:
    return pl.DataFrame({
        "country": ["Test"] * 5,
        "year": [2015, 2016, 2017, 2018, 2019],
        "population": [1000] * 5,
        "birth_rate": [10.0, 9.5, 9.0, 8.5, 8.0],
        "death_rate": [4.0, 4.5, 5.0, 5.5, 6.0],
        "life_expectancy": [70.0, 70.5, 71.0, 71.5, 72.0],
        "urban_population": [800, 805, 810, 815, 820],
        "urban_pct": [80.0, 80.5, 81.0, 81.5, 82.0],
        "source": ["test"] * 5,
        "timestamp": ["2020-01-01"] * 5,
    })


def test_plot_trends_creates_png(tmp_path: Path) -> None:
    df = build_viz_df()

    out = plot_trends(df, str(tmp_path))

    assert Path(out).exists()
    assert out.endswith(".png")
    assert Path(out).stat().st_size > 0


def test_plot_trends_invalid_dir() -> None:
    df = build_viz_df()

    with pytest.raises(Exception):
        plot_trends(df, "/invalid/path/that/does/not/exist")


def test_plot_period_comparison_creates_html(tmp_path: Path) -> None:
    df = build_viz_df()
    parquet_path = str(tmp_path / "viz_test.parquet")
    df.write_parquet(parquet_path)

    out = plot_period_comparison(parquet_path, str(tmp_path))

    assert Path(out).exists()
    assert out.endswith(".html")
    assert Path(out).stat().st_size > 0


def test_plot_period_comparison_invalid_path(tmp_path: Path) -> None:
    with pytest.raises(Exception):
        plot_period_comparison("/nonexistent/data.parquet", str(tmp_path))
