import duckdb
import pandas as pd

con = duckdb.connect("data/market.duckdb")

rets = con.execute("""
    SELECT instrument_id, date, 
        LEAD(log_ret) OVER (PARTITION BY instrument_id ORDER BY date) AS next_ret
    FROM v_returns
""").fetchdf()

rets["date"] = pd.to_datetime(rets["date"])

fc = con.execute(
    "SELECT instrument_id, date, model, var99 FROM var_forecasts"
).fetchdf()
fc["date"] = pd.to_datetime(fc["date"])

df = fc.merge(rets, on=["instrument_id", "date"])
df["breach99"] = (-df["next_ret"] > df["var99"])
df = df.dropna(subset=["next_ret"])


MULT = [3.00] * 5 + [3.40, 3.50, 3.65, 3.75, 3.85]

rows = []
for (iid, model), g in df.groupby(["instrument_id", "model"]): 
    g = g.sort_values("date")
    tail = g.tail(250)
    n = int(tail["breach99"].sum())
    zone = "green" if n <= 4 else ("yellow" if n <= 9 else "red")
    mult = MULT[n] if n < 10 else 4.00
    rows.append({"instrument_id": iid, "model": model, 
                 "breaches_250": n, "zone": zone, "multiplier": mult })

out = pd.DataFrame(rows).sort_values(["instrument_id", "model"])
print(out.to_string(index=False))
con.close()