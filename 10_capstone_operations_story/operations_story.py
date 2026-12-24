# Project 10 - Capstone: one operations story from raw data to a management report
# Question: which machines and shifts should an operations manager look at first
# to reduce defects and production losses?
#
# This puts projects 1 to 5 together on ONE shared dataset:
#   make data -> clean (project 2) -> SQL (project 1) -> charts (project 3)
#   -> statistics (project 5) -> management report
# All the data is SYNTHETIC. I built the problems in on purpose (see step 1),
# so this shows the method, not a discovery about a real factory.
# The report is written by this script, so its numbers always match the output.

import sqlite3

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")  # lets me save charts to files without a window popping up
import matplotlib.pyplot as plt

np.random.seed(10)  # same random numbers every time, so results are repeatable

LINES = {"Press A": "Line 1", "Press B": "Line 1", "Welder C": "Line 2", "Welder D": "Line 2"}
MACHINES = list(LINES)
SHIFTS = ["Morning", "Evening", "Night"]
PLANNED_MINUTES = 480  # one 8-hour shift
DAYS = 120


def title(text):
    print("\n" + "=" * 70)
    print(text)
    print("=" * 70)


# ---------- step 1: make one shared raw dataset, with typical export problems ----------
title("STEP 1. Synthetic raw data")
rows = []
for day in pd.date_range("2026-01-01", periods=DAYS, freq="D"):
    for machine in MACHINES:
        for shift in SHIFTS:
            # Press B is my "often stopped" machine
            avg_downtime = 75 if machine == "Press B" else 30
            downtime = int(min(np.random.gamma(2, avg_downtime / 2), 400))
            units = int((PLANNED_MINUTES - downtime) * np.random.uniform(0.95, 1.25))
            # Welder D is my "bad quality" machine, and nights are a bit worse everywhere
            base_rate = 0.045 if machine == "Welder D" else 0.020
            if shift == "Night":
                base_rate += 0.010
            # the real rate moves around from shift to shift, so I draw it from a beta
            true_rate = np.random.beta(base_rate * 150, (1 - base_rate) * 150)
            defects = np.random.binomial(units, true_rate)
            rows.append([day.date().isoformat(), machine, LINES[machine], shift,
                         PLANNED_MINUTES, downtime, units, defects])

raw = pd.DataFrame(rows, columns=["date", "machine", "line", "shift", "planned_minutes",
                                  "downtime_minutes", "units_made", "defects"])
expected_rows = len(raw)

# now I break it on purpose. All the broken rows are different rows.
raw = raw.astype({"units_made": object, "defects": object, "downtime_minutes": object})
bad = np.random.choice(expected_rows, 60, replace=False)
raw.loc[bad[:20], "machine"] = " " + raw.loc[bad[:20], "machine"].str.lower() + " "
raw.loc[bad[20:35], "shift"] = None                # shift not filled in
raw.loc[bad[35:41], "units_made"] = "unknown"      # text instead of a number
raw.loc[bad[41:47], "defects"] = None              # missing count
raw.loc[bad[47:52], "downtime_minutes"] = 9999     # impossible, a shift is 480 minutes
raw = pd.concat([raw, raw.loc[bad[52:60]]])        # 8 rows exported twice
raw.to_csv("raw_operations.csv", index=False)
print("Saved raw_operations.csv with shape", raw.shape)

# ---------- step 2: load it back and clean it, counting every problem ----------
title("STEP 2. Data quality and cleaning")
df = pd.read_csv("raw_operations.csv")
quality = {}

quality["duplicate rows removed"] = int(df.duplicated().sum())
df = df.drop_duplicates().reset_index(drop=True)

fixed_names = df["machine"].str.strip().str.title()
quality["machine names fixed"] = int((fixed_names != df["machine"]).sum())
df["machine"] = fixed_names

# A machine runs exactly 3 shifts a day. If only one shift label is missing for that
# machine and day, the other two rows tell me which one it is, so this is not a guess.
quality["missing shifts found"] = int(df["shift"].isna().sum())
filled = 0
for i in df.index[df["shift"].isna()]:
    same_day = df[(df["date"] == df.loc[i, "date"]) & (df["machine"] == df.loc[i, "machine"])]
    left = set(SHIFTS) - set(same_day["shift"].dropna())
    if len(left) == 1:
        df.loc[i, "shift"] = left.pop()
        filled += 1
quality["missing shifts filled in"] = filled

for col in ["units_made", "defects", "downtime_minutes"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
df.loc[~df["downtime_minutes"].between(0, PLANNED_MINUTES), "downtime_minutes"] = np.nan
df.loc[df["defects"] > df["units_made"], "defects"] = np.nan

# In project 2 I filled gaps with the median. Here units and defects ARE the answer,
# so I leave incomplete rows out instead of inventing values.
incomplete = df[["shift", "units_made", "defects", "downtime_minutes"]].isna().any(axis=1)
quality["incomplete rows left out"] = int(incomplete.sum())
df = df[~incomplete].astype({"units_made": int, "defects": int, "downtime_minutes": int})
df.to_csv("clean_operations.csv", index=False)

for name, count in quality.items():
    print(f"{name}: {count}")
print(f"Saved clean_operations.csv with {len(df)} of {expected_rows} expected rows")
assert not df.duplicated(["date", "machine", "shift"]).any()

# ---------- step 3: business questions in SQL ----------
# defect rate = total defects / total units for the group (not the average of daily rates)
# lost units  = defects + the units the machine could have made in its downtime,
#               at its own average speed while it was running
conn = sqlite3.connect("operations.db")
df.to_sql("production", conn, if_exists="replace", index=False)


def ask(question, query):
    title(question)
    result = pd.read_sql_query(query, conn)
    print(result.round(2).to_string(index=False))
    return result


by_machine = ask("STEP 3, Q1. Production, defects and downtime per machine", """
SELECT machine,
       SUM(units_made)       AS units,
       SUM(defects)          AS defects,
       100.0 * SUM(defects) / SUM(units_made)                AS defect_rate_pct,
       SUM(downtime_minutes) AS downtime_min,
       100.0 * SUM(downtime_minutes) / SUM(planned_minutes)  AS downtime_pct
FROM production
GROUP BY machine
ORDER BY defect_rate_pct DESC
""")

by_shift = ask("STEP 3, Q2. The same per shift", """
SELECT shift,
       SUM(units_made)       AS units,
       SUM(defects)          AS defects,
       100.0 * SUM(defects) / SUM(units_made)                AS defect_rate_pct,
       SUM(downtime_minutes) AS downtime_min,
       100.0 * SUM(downtime_minutes) / SUM(planned_minutes)  AS downtime_pct
FROM production
GROUP BY shift
ORDER BY defect_rate_pct DESC
""")

losses = ask("STEP 3, Q3. Estimated lost units per machine, biggest first (CTE)", """
WITH totals AS (
    SELECT machine,
           SUM(defects) AS defect_units,
           SUM(downtime_minutes) * 1.0 * SUM(units_made)
               / SUM(planned_minutes - downtime_minutes) AS downtime_units
    FROM production
    GROUP BY machine
)
SELECT machine, defect_units, downtime_units,
       defect_units + downtime_units AS lost_units,
       100.0 * (defect_units + downtime_units)
           / SUM(defect_units + downtime_units) OVER () AS share_pct
FROM totals
ORDER BY lost_units DESC
""")

cells = ask("STEP 3, Q4. Defect rate for every machine and shift, ranked (window function)", """
SELECT RANK() OVER (ORDER BY 1.0 * SUM(defects) / SUM(units_made) DESC) AS place,
       machine, shift,
       100.0 * SUM(defects) / SUM(units_made) AS defect_rate_pct
FROM production
GROUP BY machine, shift
ORDER BY place
""")
conn.close()

# ---------- step 4: is it real or just noise? ----------
title("STEP 4. Statistics")
# A simple test on all units would assume every unit is an independent coin flip.
# I check that first: if it were true, this ratio would be close to 1.
group = df.groupby(["machine", "shift"])
rate = group["defects"].transform("sum") / group["units_made"].transform("sum")
chi2 = ((df["defects"] - df["units_made"] * rate) ** 2 / (df["units_made"] * rate * (1 - rate))).sum()
dispersion = chi2 / (len(df) - len(cells))
print(f"Variance compared with pure coin-flip noise: {dispersion:.2f} times (1 would be fine)")

# So I use a bootstrap over whole days instead: draw 120 days with replacement, recompute
# the defect rates, repeat many times. All machines and shifts of one day stay together.
# It still needs the days to be independent of each other, so I check that too: does a
# high day follow a high day? (lag-1 autocorrelation, near 0 is good)
daily = df.groupby("date")[["defects", "units_made"]].sum()
daily_rate = daily["defects"] / daily["units_made"]
autocorr = daily_rate.autocorr(1)
print(f"Day to day autocorrelation of the defect rate: {autocorr:.2f} "
      f"(roughly within +/-{1.96 / np.sqrt(len(daily)):.2f} is what chance gives)")

BOOT = 20000
names = {"machine": MACHINES, "shift": SHIFTS}
pairs = [(col, a, b) for col in names for i, a in enumerate(names[col]) for b in names[col][i + 1:]]
measures = {"defect rate": ("defects", "units_made"), "downtime": ("downtime_minutes", "planned_minutes")}
# many comparisons means many chances to be fooled, so I split the 5% between them (Bonferroni)
n_tests = len(pairs) * len(measures)
alpha = 0.05 / n_tests
picks = np.random.multinomial(DAYS, [1 / DAYS] * DAYS, size=BOOT)  # times each day is drawn

tests = []
for measure, (top, bottom) in measures.items():
    boot, point = {}, {}
    for col in names:
        t = df.pivot_table(index="date", columns=col, values=top, aggfunc="sum", fill_value=0)
        b = df.pivot_table(index="date", columns=col, values=bottom, aggfunc="sum", fill_value=0)
        for name in names[col]:
            boot[name] = 100 * (picks @ t[name].to_numpy()) / (picks @ b[name].to_numpy())
            point[name] = 100 * t[name].sum() / b[name].sum()
    for col, a, b in pairs:
        if point[a] < point[b]:
            a, b = b, a  # always worse minus better, easier to read
        low, high = np.quantile(boot[a] - boot[b], [alpha / 2, 1 - alpha / 2])
        tests.append([measure, a, b, point[a] - point[b], low, high, "yes" if low > 0 else "no"])
tests = pd.DataFrame(tests, columns=["measure", "higher", "lower", "diff_points", "ci_low", "ci_high", "clear"])
print(f"\nDifferences in percentage points, 95% intervals adjusted for {n_tests} comparisons:")
print(tests.round(2).to_string(index=False))
print("clear = the whole interval is above zero")
defect_tests = tests[tests["measure"] == "defect rate"]
downtime_tests = tests[tests["measure"] == "downtime"]

# ---------- step 5: charts ----------
BLUE, GRAY, INK = "#257de0", "#c2c2c2", "#666666"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GRAY, "xtick.color": INK, "ytick.color": INK,
                     "axes.labelcolor": INK, "axes.titlelocation": "left"})


def save(name):
    plt.tight_layout()
    plt.savefig(name, dpi=130)
    plt.close()


# chart 1: defect rate heatmap, machine by shift
grid = cells.pivot(index="machine", columns="shift", values="defect_rate_pct")
grid = grid.loc[by_machine["machine"], SHIFTS]
fig, ax = plt.subplots(figsize=(7, 4))
cmap = matplotlib.colors.LinearSegmentedColormap.from_list("blues", ["#cce3fd", "#338ced", "#0e3d7e"])
image = ax.pcolormesh(grid.to_numpy(), cmap=cmap, edgecolors="white", linewidth=2)
ax.invert_yaxis()
ax.set_xticks(np.arange(len(SHIFTS)) + 0.5, SHIFTS)
ax.set_yticks(np.arange(len(grid)) + 0.5, grid.index)
ax.tick_params(length=0)
ax.spines[:].set_visible(False)
middle = (grid.to_numpy().min() + grid.to_numpy().max()) / 2
for y in range(len(grid)):
    for x in range(len(SHIFTS)):
        value = grid.iloc[y, x]
        ax.text(x + 0.5, y + 0.5, f"{value:.1f}%", ha="center", va="center",
                color="white" if value > middle else "#191919")
fig.colorbar(image, label="defect rate (%)").outline.set_visible(False)
ax.set_title("Defect rate by machine and shift (synthetic data)")
save("chart_defect_rate_heatmap.png")

# chart 2: where the lost units come from
bars = losses.iloc[::-1]
fig, ax = plt.subplots(figsize=(7, 3.8))
ax.barh(bars["machine"], bars["downtime_units"], height=0.55, color=BLUE,
        edgecolor="white", linewidth=1.5, label="downtime (estimated)")
ax.barh(bars["machine"], bars["defect_units"], left=bars["downtime_units"], height=0.55,
        color="#f47230", edgecolor="white", linewidth=1.5, label="defects")
for y, total in enumerate(bars["lost_units"]):
    ax.text(total, y, f"  {total:,.0f}", va="center", color="#191919")
ax.set_xlim(0, losses["lost_units"].max() * 1.15)
ax.xaxis.set_major_formatter("{x:,.0f}")
ax.set_xlabel(f"lost units over {DAYS} days")
ax.set_title("Estimated lost units per machine (synthetic data)", pad=28)
ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(0, 1), labelcolor=INK)
save("chart_lost_units.png")

# chart 3: the differences with their uncertainty
shown = defect_tests.sort_values("diff_points").reset_index(drop=True)
fig, ax = plt.subplots(figsize=(7, 4.2))
ax.axvline(0, color=INK, linewidth=1)
for y, t in shown.iterrows():
    color = BLUE if t["clear"] == "yes" else "#8a8a8a"
    ax.plot([t["ci_low"], t["ci_high"]], [y, y], color=color, linewidth=2)
    ax.plot(t["diff_points"], y, "o", color=color, markersize=8,
            markerfacecolor=color if t["clear"] == "yes" else "white")
ax.set_yticks(range(len(shown)), shown["higher"] + " vs " + shown["lower"])
ax.set_xlabel("difference in defect rate (percentage points)\n"
              "filled = clearly above zero, hollow = could be noise")
ax.set_title("How sure am I about each difference? (synthetic data)")
save("chart_differences.png")
print("\nSaved 3 charts as png files.")

# ---------- step 6: the management report, filled in from the results above ----------
worst = by_machine.iloc[0]
lossy = losses.iloc[0]
second_loss = losses.iloc[1]
lossy_downtime = by_machine.set_index("machine").loc[lossy["machine"], "downtime_pct"]
others = by_machine[by_machine["machine"] != lossy["machine"]]["downtime_pct"]
bad_shift = by_shift.iloc[0]
hot = cells.iloc[0]
machine_tests = defect_tests[defect_tests["higher"] == worst["machine"]]
shift_tests = defect_tests[defect_tests["higher"] == bad_shift["shift"]]
stop_tests = downtime_tests[downtime_tests["higher"] == lossy["machine"]]
not_clear = defect_tests[defect_tests["clear"] == "no"]
total_units, total_defects = df["units_made"].sum(), df["defects"].sum()
downtime_share = 100 * losses["downtime_units"].sum() / losses["lost_units"].sum()

# The sentences below were written for this story. If someone changes the data and the
# story is no longer true, I want an error here and not a wrong report.
assert (machine_tests["clear"] == "yes").all() and len(machine_tests) == len(MACHINES) - 1
assert (shift_tests["clear"] == "yes").all() and len(shift_tests) == len(SHIFTS) - 1
assert (stop_tests["clear"] == "yes").all() and len(stop_tests) == len(MACHINES) - 1
assert lossy["machine"] != worst["machine"] and lossy["downtime_units"] > lossy["defect_units"]
assert lossy_downtime > others.max() and hot["machine"] == worst["machine"]


def gaps(table):
    return "\n".join(
        f"| {t.measure.capitalize()}, {t.higher} vs {t.lower} | +{t.diff_points:.2f} | {t.ci_low:.2f} to {t.ci_high:.2f} |"
        for t in table.itertuples())


loss_table = "\n".join(
    f"| {r.machine} | {r.defect_units:,.0f} | {r.downtime_units:,.0f} | {r.lost_units:,.0f} | {r.share_pct:.1f}% |"
    for r in losses.itertuples())

report = f"""# Management report: where to look first

**Synthetic data.** {df['date'].min()} to {df['date'].max()}, {len(MACHINES)} machines, {len(SHIFTS)} shifts. This is a learning project, not a real factory. `operations_story.py` writes this file, so every number comes from the script.

## Summary

The factory made {total_units:,} units with {total_defects:,} defects, a defect rate of {100 * total_defects / total_units:.2f}%. There are two separate problems:

1. **{lossy['machine']} loses the most production, mostly through downtime.** It was stopped {lossy_downtime:.1f}% of planned time, the other machines {others.min():.1f}% to {others.max():.1f}%. It accounts for {lossy['share_pct']:.1f}% of all estimated lost units.
2. **{worst['machine']} has the worst quality.** Its defect rate is {worst['defect_rate_pct']:.2f}%, and the next machine is at {by_machine.iloc[1]['defect_rate_pct']:.2f}%. The worst combination is {hot['machine']} on the {hot['shift'].lower()} shift, at {hot['defect_rate_pct']:.2f}%.

The {bad_shift['shift'].lower()} shift also has more defects than the others, {bad_shift['defect_rate_pct']:.2f}% against {by_shift.iloc[1]['defect_rate_pct']:.2f}% ({by_shift.iloc[1]['shift'].lower()}) and {by_shift.iloc[2]['defect_rate_pct']:.2f}% ({by_shift.iloc[2]['shift'].lower()}).

## Lost units

| Machine | Defects | Downtime (estimated) | Total | Share |
|---|---|---|---|---|
{loss_table}

Downtime is {downtime_share:.1f}% of the estimated loss. {second_loss['machine']} comes second, with {second_loss['share_pct']:.1f}%.

![Estimated lost units per machine](chart_lost_units.png)

## How sure I am

Differences in percentage points, with 95% intervals adjusted for {n_tests} comparisons:

| Comparison | Difference | Interval |
|---|---|---|
{gaps(pd.concat([stop_tests, machine_tests, shift_tests]))}

All of these intervals are above zero. These defect rate differences were too small to be sure about, so I do not rank them: {'; '.join(not_clear['higher'] + ' vs ' + not_clear['lower'])}.

## What I would investigate

1. **{lossy['machine']}, downtime.** Log the reason for every stop, then start with the reason that costs the most minutes.
2. **{worst['machine']}, quality.** Sort its defects by type, and check settings and wear, starting with the {hot['shift'].lower()} shift.
3. **{bad_shift['shift']} shift, all machines.** Compare staffing, materials and handover with the other shifts.

## Limits

- The problems were built into the synthetic data, so finding them shows that the method works and nothing more.
- The data says where the problems are. It does not say why, and these are not proven savings.
- Lost units from downtime assume the machine would have run at its own average speed. Planned stops are not separated out.
- {quality['incomplete rows left out']} of {expected_rows:,} rows were incomplete and left out, so the totals are slightly low.
- The intervals assume that days are independent. The day to day autocorrelation of the defect rate was {autocorr:.2f}.
"""
with open("management_report.md", "w", encoding="utf-8") as f:
    f.write(report)
title("STEP 5. Management report (saved as management_report.md)")
print(report)
