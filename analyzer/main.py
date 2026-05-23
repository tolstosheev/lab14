from pathlib import Path

import polars as pl

try:
    from duckdb_analysis import analyze_with_duckdb, compare_performance
    from visualize import plot_trends, plot_period_comparison
except ImportError:
    from analyzer.duckdb_analysis import analyze_with_duckdb, compare_performance
    from analyzer.visualize import plot_trends, plot_period_comparison

HERE = Path(__file__).parent


def load_demographic_data(path: str) -> pl.DataFrame:
    return pl.read_ndjson(path)


def clean_demographic_data(df: pl.DataFrame) -> pl.DataFrame:
    before = df.shape[0]

    df = df.unique(subset=["year"], keep="first")
    removed = before - df.shape[0]
    print(f"Removed {removed} duplicate rows")

    for col in ["population", "urban_population"]:
        nulls = df[col].null_count()
        if nulls > 0:
            print(f"Filled {nulls} nulls in {col} with 0")
        df = df.with_columns(df[col].fill_null(0).alias(col))

    for col in ["birth_rate", "death_rate", "life_expectancy"]:
        nulls = df[col].null_count()
        if nulls > 0:
            median = df[col].median()
            fill = 0.0 if median is None else median
            print(f"Filled {nulls} nulls in {col} with median ({fill})")
            df = df.with_columns(df[col].fill_null(fill).alias(col))

    urban_pct_nulls = df["urban_pct"].null_count()
    if urban_pct_nulls > 0:
        df = df.with_columns(
            pl.when(
                (pl.col("population") > 0) & (pl.col("urban_population") > 0)
            )
            .then(pl.col("urban_population") / pl.col("population") * 100)
            .otherwise(pl.col("urban_pct"))
            .alias("urban_pct")
        )
        print(f"Recalculated {urban_pct_nulls} nulls in urban_pct")

    print(f"Shape after cleaning: {df.shape[0]} rows x {df.shape[1]} columns")
    return df


def aggregate_data(df: pl.DataFrame) -> pl.DataFrame:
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

    result = df.group_by("period").agg(aggs).sort("period")

    print("\nAggregation by period:")
    print(result)
    print()

    total = df.select(
        [pl.col(c).count().alias(f"{c}_count") for c in agg_cols]
        + [pl.col(c).sum().alias(f"{c}_sum") for c in agg_cols]
        + [pl.col(c).mean().alias(f"{c}_avg") for c in agg_cols]
        + [pl.col(c).min().alias(f"{c}_min") for c in agg_cols]
        + [pl.col(c).max().alias(f"{c}_max") for c in agg_cols]
    )
    print("Total aggregates:")
    print(total)

    return result


def save_to_parquet(df: pl.DataFrame, path: str) -> None:
    df.write_parquet(path)
    print(f"Saved {df.shape[0]} rows × {df.shape[1]} columns to {path}")


def main() -> None:
    df = load_demographic_data(str(HERE / "../data/demographic_data.json"))

    print("Before cleaning:")
    print(f"Shape: {df.shape[0]} rows x {df.shape[1]} columns")
    print(f"Total missing values: {int(df.null_count().sum_horizontal().to_numpy()[0])}")
    print()

    df = clean_demographic_data(df)

    print()
    print("First 5 rows after cleaning:")
    print(df.head(5))
    print()

    print("Column types:")
    for name, dtype in zip(df.columns, df.dtypes):
        print(f"  {name}: {dtype}")
    print()

    nulls = df.null_count()
    total_nulls = int(nulls.sum_horizontal().to_numpy()[0])
    print(f"Total missing values after cleaning: {total_nulls}")
    if total_nulls > 0:
        print("Null counts per column:")
        for col in df.columns:
            n = int(nulls[col].to_numpy()[0])
            if n > 0:
                print(f"  {col}: {n}")

    aggregate_data(df)

    save_to_parquet(df, str(HERE / "../data/demographic_data.parquet"))

    analyze_with_duckdb(str(HERE / "../data/demographic_data.parquet"))
    compare_performance(str(HERE / "../data/demographic_data.parquet"))

    charts_dir = str(HERE / "../data/charts")
    plot_trends(df, charts_dir)
    plot_period_comparison(str(HERE / "../data/demographic_data.parquet"), charts_dir)


if __name__ == "__main__":
    main()
