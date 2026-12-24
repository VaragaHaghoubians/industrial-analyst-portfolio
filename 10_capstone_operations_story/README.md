# Project 10, capstone, one operations story

Which machines and shifts should an operations manager look at first to reduce defects and production losses?

This project puts the skills from projects 1 to 5 together on one shared dataset, from a messy export to a short management report. The data is synthetic.

## Status

| Planned item | Status |
|---|---|
| Shared synthetic dataset | done, raw_operations.csv and clean_operations.csv |
| SQL queries and Python analysis | done, operations_story.py |
| Charts | done, three png files |
| One-page management summary | done, [management_report.md](management_report.md) |
| Power BI dashboard and screenshot | **not done**, there is no .pbix and no screenshot in this folder |

## How to run it

```
python operations_story.py
```

It prints every step and saves the two csv files, the three charts, the report and operations.db. The database is not in the repo, the script makes it again on every run.

## What the script does

1. Makes 120 days of production for 4 machines and 3 shifts, then breaks some rows on purpose.
2. Cleans the export with pandas and counts every problem it finds.
3. Answers four business questions in SQL, with GROUP BY, a CTE and window functions.
4. Checks which differences are real, with bootstrap confidence intervals.
5. Draws the charts and writes the management report from the results.

I clean before the SQL step, because misspelled machine names would split one machine into two groups.

## What I found in the sample data

Press B loses the most production, about 38 percent of all estimated lost units, mostly through downtime.

Welder D has the worst quality, a 4.82 percent defect rate against about 2.3 to 2.4 percent on the other machines.

The night shift has a 3.57 percent defect rate, compared to about 2.7 percent on the other two shifts.

![Estimated lost units per machine](chart_lost_units.png)

![Defect rate by machine and shift](chart_defect_rate_heatmap.png)

![Differences in defect rate with intervals](chart_differences.png)

## Things I learned doing this

The machine with the worst defect rate is not the machine that loses the most units. I only saw that after putting defects and downtime in the same unit.

Defect rate is total defects divided by total units for the group. Averaging the daily rates would give a small day the same weight as a big day.

A simple test on all units would treat every unit as an independent coin flip. The variance here is about 4.4 times bigger than that, so I resample whole days instead.

With 18 comparisons some would look real by luck, so I made the intervals wider to allow for it.

## Limits

I built the problems into the data myself: Press B stops more, Welder D makes more defects, and nights are worse. Finding them shows that the method works. It says nothing about a real factory.

The data shows where to look, not why it happens.

Lost units from downtime are an estimate. They assume a stopped machine would have run at its own average speed.
