import duckdb
import pandas as pd

con = duckdb.connect("data/market.duckdb")

CRISES = {
    "GFC": ("2008-09-01", "2009-03-31"),
    "COVID": ("2020-02-01", "2020-04-30"),
    "2022": ("2022-01-01", "2022-12-31"),
}

rets = con.execute("""
    SELECT instrument_id, date,
           LEAD(log_ret) OVER (PARTITION BY instrument_id ORDER BY date) AS next_ret
    FROM v_returns
""").fetchdf()
rets["date"] = pd.to_datetime(rets["date"])

fc = con.execute(
    "SELECT instrument_id, date, model, var95 FROM var_forecasts"
).fetchdf()
fc["date"] = pd.to_datetime(fc["date"])

df = fc.merge(rets, on=["instrument_id", "date"])
df["breach95"] = (-df["next_ret"] > df["var95"])
df = df.dropna(subset=["next_ret"])

rows = []
for crisis, (start, end) in CRISES.items():
    start = pd.to_datetime(start)
    end = pd.to_datetime(end)
    for (iid, model), g in df.groupby(["instrument_id", "model"]):
        g = g.sort_values("date")
        pre = g[g["date"] < start].tail(20)["var95"].mean()
        w = g[(g["date"] >= start) & (g["date"] <= end)]
        peak = w["var95"].max()
        crossed = w[w["var95"] >= 2 * pre]
        days_to_2x = (crossed["date"].iloc[0] - start).days if not crossed.empty else None
        rows.append({"crisis": crisis, "instrument_id": iid, "model": model,
                     "pre_var": pre, "peak_var": peak, 
                     "peak_ratio": peak / pre,
                     "days_to_2x": days_to_2x,
                     "breaches": int(w["breach95"].sum())})

out = pd.DataFrame(rows)
out["pre_var"] = out["pre_var"].round(4)
out["peak_var"] = out["peak_var"].round(4)
out["peak_ratio"] = out["peak_ratio"].round(4)

for crisis in CRISES: 
    print("=" * 70)
    print(crisis)
    print("=" * 70)
    print(out[out["crisis"] == crisis].drop(columns=["crisis"]).to_string(index=False))
    print()

con.close()