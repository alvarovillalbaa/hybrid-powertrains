# ME-08 · City selection and highway transfer

**Sequential and joint selection both picked the smallest candidate, 30 kW.** All six held-out highway conditions per braking strategy completed with equal terminal battery energy. The two selection rules saved exactly zero relative to each other. Allowing quantized regeneration reduced modeled mean highway fuel input by **3.69%** over these scenarios.

| Braking | UDDS at 1500 kg (MJ) | HWFET at 1300 kg | HWFET at 1500 kg | HWFET at 1800 kg |
| --- | ---: | ---: | ---: | ---: |
| Friction only | 14.229 | 100.265 | 106.624 | 116.274 |
| Regeneration available | 12.258 | 96.887 | 102.797 | 111.552 |

Highway columns report modeled MJ of fuel input per 100 km. Each tested heat cap gave the same highway outcome at a fixed mass and strategy. The six cases per strategy represent three distinct masses under two limits. They are deterministic sensitivity cases.

## Public inputs

The US Environmental Protection Agency [dynamometer schedule index](https://www.epa.gov/vehicle-and-fuel-emissions-testing/dynamometer-drive-schedules) provides target speeds, sampled at one second. The [EPA standard open data license](https://edg.epa.gov/EPA_Data_License.html) states the agency’s default terms. These data describe prescribed motion. Vehicle properties and simulated outcomes are our assumptions and calculations.

| Schedule | Duration | Integrated distance | Local trace |
| --- | ---: | ---: | --- |
| [Urban Dynamometer Driving Schedule](https://www.epa.gov/sites/default/files/2015-10/uddscol.txt) | 1369 s | 11.99024 km | [uddscol.txt](uddscol.txt) |
| [Highway Fuel Economy Test](https://www.epa.gov/sites/default/files/2015-10/hwycol.txt) | 765 s | 16.50655 km | [hwycol.txt](hwycol.txt) |

The two local files use LF line endings. The [protocol](protocol.json) records local and original SHA-256 values and original lengths. Each replay restores CRLF in memory to check the source bytes and verifies the entire second sequence and stationary endpoints.

## Comparison

We integrate a linear speed ramp between target points, treating 1 mph as 0.44704 m/s. Wheel work combines kinetic energy change, rolling resistance with coefficient 0.01 and aerodynamic drag with assumed air density 1.225 kg/m³ and drag area 0.62 m². An independent Simpson integral checks cumulative road losses.

The [first study](../README.md) supplies the four engine ratings, load-dependent efficiency and assumed rating penalty. Each 1 s decision transfers up to two 10 kJ battery units at 90% efficiency per direction. Capacity is 300 kJ. The dynamic program enforces a 150 kJ opening and terminal stock, keeps the v1 heat-index update per step and scales its cap by five. This thermal proxy is uncalibrated. Under negative net demand, only available braking work can recharge storage. Friction dissipates the remainder.

Each braking variant selects the smallest feasible rating and minimum fuel rating on UDDS at 1500 kg and heat cap 3. Each selected rating is frozen for HWFET at 1300, 1500 and 1800 kg under caps 2 and 4. Dispatch has perfect future information on each trace. Eight short exhaustive searches check the optimizer. Twenty engine transition comparisons check agreement with the previous model. All energy balances, action digests, selection alternatives and paired cases are in the [result](result.json).

This is a public-input simulation. It does not estimate an actual vehicle's economy, meet an EPA certification procedure or establish that 30 kW suffices beyond this demand model. A finer power grid and independently measured efficiency map would test the dependence on assumed losses and quantized braking.

Run `python3.12 -I -S -B run.py --verify` here for offline byte replay against the CPython 3.12.14 capture.
