import time
from pathlib import Path

import duckdb
import polars as pl

HERE = Path(__file__).parent


def analyze_with_duckdb(path: str) -> pl.DataFrame:
    conn = duckdb.connect()

    t0 = time.perf_counter()

    result = conn.execute(
        """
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
        """,
        [path],
    ).fetchdf()

    t1 = time.perf_counter()
    duckdb_time = t1 - t0

    duck_df = pl.from_pandas(result)
    print(f"\nDuckDB query ({duckdb_time:.4f}s):")
    print(duck_df)

    conn.close()
    return duck_df


def compare_performance(parquet_path: str) -> None:
    df = pl.read_parquet(parquet_path)

    t0 = time.perf_counter()
    df = df.with_columns(
        pl.when(pl.col("year") < 2020)
        .then(pl.lit("2015-2019"))
        .otherwise(pl.lit("2020-2024"))
        .alias("period")
    )
    agg_cols = ["population", "birth_rate", "death_rate", "life_expectancy", "urban_population", "urban_pct"]
    aggs = [pl.col(c).count().alias(f"{c}_count") for c in agg_cols]
    aggs += [pl.col(c).sum().alias(f"{c}_sum") for c in agg_cols]
    aggs += [pl.col(c).mean().alias(f"{c}_avg") for c in agg_cols]
    aggs += [pl.col(c).min().alias(f"{c}_min") for c in agg_cols]
    aggs += [pl.col(c).max().alias(f"{c}_max") for c in agg_cols]
    polars_result = df.group_by("period").agg(aggs).sort("period")
    t1 = time.perf_counter()
    polars_time = t1 - t0

    conn = duckdb.connect()
    t0 = time.perf_counter()
    duck_result = conn.execute(
        """
        SELECT
            CASE WHEN year < 2020 THEN '2015-2019' ELSE '2020-2024' END AS period,
            COUNT(*) AS count,
            AVG(population) AS population_avg,
            AVG(birth_rate) AS birth_rate_avg,
            AVG(death_rate) AS death_rate_avg,
            AVG(life_expectancy) AS life_exp_avg,
            AVG(urban_population) AS urban_pop_avg,
            AVG(urban_pct) AS urban_pct_avg
        FROM read_parquet(?)
        WHERE year BETWEEN 2015 AND 2024
        GROUP BY period
        ORDER BY period
        """,
        [parquet_path],
    ).fetchdf()
    t1 = time.perf_counter()
    duckdb_time = t1 - t0
    conn.close()

    speedup = polars_time / duckdb_time if duckdb_time > 0 else float("inf")

    print(f"\nPerformance comparison:")
    print(f"  Polars: {polars_time:.4f}s")
    print(f"  DuckDB: {duckdb_time:.4f}s")
    print(f"  DuckDB is {speedup:.2f}x {'faster' if speedup > 1 else 'slower'} than Polars")


if __name__ == "__main__":
    parquet = str(HERE / "../data/demographic_data.parquet")
    analyze_with_duckdb(parquet)
    compare_performance(parquet)
