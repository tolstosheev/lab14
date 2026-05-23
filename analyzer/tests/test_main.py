import polars as pl
import pytest
from pathlib import Path

from analyzer.main import load_demographic_data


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
