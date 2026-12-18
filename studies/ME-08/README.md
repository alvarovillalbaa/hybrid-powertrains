# ME-08 · Charge-sustaining hybrid co-design

**Does joint engine rating and battery scheduling reduce charge-sustaining fuel input?**

The smallest feasible engine and the nominal joint optimum both rated **40 kW**. Both completed all 12 held-out cycle–heat combinations at an average 2734.91 kJ of fuel input. The paired saving was **zero**. The methods used the same dispatch algorithm, so identical ratings produce identical schedules here.

## What was measured

An eight-stage traction request uses 5 s intervals. Four engine ratings from 30 to 60 kW face an assumed parasitic load that grows with rating and a load-dependent conversion curve. The battery starts with three of six 50 kJ units and must end with exactly three. Each stage can transfer up to two units either way with 90% efficiency per direction. The heat index cools by one count each stage and gains the absolute number of units transferred. This dimensionless proxy has no calibrated temperature meaning.

Dynamic programming minimizes fuel over stock and heat states with perfect future knowledge. Both choices see one training cycle with heat cap 3. Four reordered demands and three heat caps define the held-out comparison. Exhaustive enumeration checks eight five-stage subproblems against the optimizer, sharing the same transition model. An independent energy ledger reconciles net engine work, traction demand, parasitic work and round-trip losses.

The result is an offline reference for a discrete toy drivetrain. A follow-up should vary total cycle energy and use an explicit thermal model, with the same terminal inventory and a causal controller evaluated separately.

## Scope and reproducibility

The [FASTSim overview](https://www.nlr.gov/transportation/fastsim) provides vehicle powertrain context. No vehicle maps or FASTSim code were imported.
All values are explicit study assumptions or synthetic outputs. Held-out conditions were excluded from selection. They were visible to the author.

[Study protocol](protocol.json) · [Calculation](run.py) · [First result and case records](result.json)

Run `python3.12 -B run.py --verify` in this directory. The standard-library runner recomputes the cases and checks exact JSON bytes, including source, protocol and input hashes. The original runtime was CPython 3.12.14. A different math library can change the last digits. Preserve any discrepancy for investigation. The capture option uses exclusive creation to protect the initial record.
