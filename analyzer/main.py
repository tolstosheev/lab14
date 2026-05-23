import polars as pl
import sys


def load_demographic_data(path: str) -> pl.DataFrame:
    return pl.read_ndjson(path)


def main() -> None:
    df = load_demographic_data("../data/demographic_data.json")

    print("First 5 rows:")
    print(df.head(5))
    print()

    print(f"Shape: {df.shape[0]} rows x {df.shape[1]} columns")
    print()

    print("Column types:")
    for name, dtype in zip(df.columns, df.dtypes):
        print(f"  {name}: {dtype}")
    print()

    nulls = df.null_count()
    total_nulls = nulls.sum_horizontal().to_numpy()[0]
    print(f"Total missing values: {int(total_nulls)}")
    if total_nulls > 0:
        print("Null counts per column:")
        for col in df.columns:
            n = nulls[col].to_numpy()[0]
            if n > 0:
                print(f"  {col}: {int(n)}")


if __name__ == "__main__":
    main()
