from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import polars as pl
import plotly.graph_objects as go

matplotlib.use("Agg")

HERE = Path(__file__).parent


def plot_trends(df: pl.DataFrame, output_dir: str) -> str:
    df = df.sort("year")
    years = df["year"].to_list()
    birth_rate = df["birth_rate"].to_list()
    death_rate = df["death_rate"].to_list()
    life_exp = df["life_expectancy"].to_list()

    fig, ax1 = plt.subplots(figsize=(10, 5))
    fig.patch.set_facecolor("white")

    ax1.set_xlabel("Год")
    ax1.set_ylabel("Рождаемость / Смертность (на 1000 чел.)", color="tab:blue")
    ax1.plot(years, birth_rate, "o-", color="tab:blue", label="Рождаемость")
    ax1.plot(years, death_rate, "s--", color="tab:red", label="Смертность")
    ax1.tick_params(axis="y", labelcolor="tab:blue")
    ax1.legend(loc="upper left")
    ax1.set_xticks(years)
    ax1.grid(True, alpha=0.3)

    ax2 = ax1.twinx()
    ax2.set_ylabel("Ожидаемая продолжительность жизни (лет)", color="tab:green")
    ax2.plot(years, life_exp, "d-.", color="tab:green", label="Продолж. жизни")
    ax2.tick_params(axis="y", labelcolor="tab:green")
    ax2.legend(loc="upper right")

    plt.title("Демографические показатели России (2015–2024)")
    fig.tight_layout()

    out = str(Path(output_dir) / "demographic_trends.png")
    plt.savefig(out, dpi=150)
    plt.close(fig)
    print(f"Saved trends chart to {out}")
    return out


def plot_period_comparison(parquet_path: str, output_dir: str) -> str:
    df = pl.read_parquet(parquet_path)
    df = df.with_columns(
        pl.when(pl.col("year") < 2020)
        .then(pl.lit("2015-2019"))
        .otherwise(pl.lit("2020-2024"))
        .alias("period")
    )

    agg = df.group_by("period").agg(
        pl.col("population").mean().alias("population_avg"),
        pl.col("birth_rate").mean().alias("birth_rate_avg"),
        pl.col("death_rate").mean().alias("death_rate_avg"),
        pl.col("life_expectancy").mean().alias("life_exp_avg"),
        pl.col("urban_pct").mean().alias("urban_pct_avg"),
    ).sort("period")

    periods = agg["period"].to_list()
    metrics = [
        ("birth_rate_avg", "Рождаемость (на 1000)", "blue"),
        ("death_rate_avg", "Смертность (на 1000)", "red"),
        ("life_exp_avg", "Продолж. жизни (лет)", "green"),
        ("urban_pct_avg", "Доля гор. населения (%)", "orange"),
    ]

    fig = go.Figure()
    for col, name, color in metrics:
        fig.add_trace(go.Bar(
            name=name,
            x=periods,
            y=[float(v) for v in agg[col].to_list()],
            marker_color=color,
            text=[f"{float(v):.2f}" for v in agg[col].to_list()],
            textposition="auto",
        ))

    fig.update_layout(
        title="Сравнение периодов 2015–2019 и 2020–2024",
        xaxis_title="Период",
        yaxis_title="Значение",
        barmode="group",
        template="plotly_white",
        legend_title="Метрика",
    )

    out = str(Path(output_dir) / "period_comparison.html")
    fig.write_html(out, include_plotlyjs="cdn")
    print(f"Saved period comparison chart to {out}")
    return out


def main() -> None:
    parquet_path = str(HERE / "../data/demographic_data.parquet")
    output_dir = str(HERE / "../data/charts")

    df = pl.read_parquet(parquet_path)

    plot_trends(df, output_dir)
    plot_period_comparison(parquet_path, output_dir)


if __name__ == "__main__":
    main()
