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
