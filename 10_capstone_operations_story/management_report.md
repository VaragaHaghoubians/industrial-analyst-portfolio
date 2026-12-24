# Management report: where to look first

**Synthetic data.** 2026-01-01 to 2026-04-30, 4 machines, 3 shifts. This is a learning project, not a real factory. `operations_story.py` writes this file, so every number comes from the script.

## Summary

The factory made 687,644 units with 20,468 defects, a defect rate of 2.98%. There are two separate problems:

1. **Press B loses the most production, mostly through downtime.** It was stopped 14.9% of planned time, the other machines 6.1% to 6.3%. It accounts for 38.1% of all estimated lost units.
2. **Welder D has the worst quality.** Its defect rate is 4.82%, and the next machine is at 2.38%. The worst combination is Welder D on the night shift, at 5.42%.

The night shift also has more defects than the others, 3.57% against 2.69% (evening) and 2.65% (morning).

## Lost units

| Machine | Defects | Downtime (estimated) | Total | Share |
|---|---|---|---|---|
| Press B | 3,805 | 27,982 | 31,787 | 38.1% |
| Welder D | 8,503 | 11,898 | 20,401 | 24.4% |
| Welder C | 4,040 | 11,910 | 15,950 | 19.1% |
| Press A | 4,120 | 11,276 | 15,396 | 18.4% |

Downtime is 75.5% of the estimated loss. Welder D comes second, with 24.4%.

![Estimated lost units per machine](chart_lost_units.png)

## How sure I am

Differences in percentage points, with 95% intervals adjusted for 18 comparisons:

| Comparison | Difference | Interval |
|---|---|---|
| Downtime, Press B vs Press A | +8.82 | 6.87 to 10.84 |
| Downtime, Press B vs Welder C | +8.55 | 6.73 to 10.50 |
| Downtime, Press B vs Welder D | +8.56 | 6.64 to 10.56 |
| Defect rate, Welder D vs Press A | +2.46 | 2.07 to 2.84 |
| Defect rate, Welder D vs Press B | +2.44 | 2.06 to 2.83 |
| Defect rate, Welder D vs Welder C | +2.53 | 2.13 to 2.93 |
| Defect rate, Night vs Morning | +0.92 | 0.60 to 1.23 |
| Defect rate, Night vs Evening | +0.88 | 0.54 to 1.22 |

All of these intervals are above zero. These defect rate differences were too small to be sure about, so I do not rank them: Press B vs Press A; Press A vs Welder C; Press B vs Welder C; Evening vs Morning.

## What I would investigate

1. **Press B, downtime.** Log the reason for every stop, then start with the reason that costs the most minutes.
2. **Welder D, quality.** Sort its defects by type, and check settings and wear, starting with the night shift.
3. **Night shift, all machines.** Compare staffing, materials and handover with the other shifts.

## Limits

- The problems were built into the synthetic data, so finding them shows that the method works and nothing more.
- The data says where the problems are. It does not say why, and these are not proven savings.
- Lost units from downtime assume the machine would have run at its own average speed. Planned stops are not separated out.
- 17 of 1,440 rows were incomplete and left out, so the totals are slightly low.
- The intervals assume that days are independent. The day to day autocorrelation of the defect rate was 0.10.
