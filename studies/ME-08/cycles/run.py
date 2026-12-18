"""Reproducible computational pilot. Only --capture writes, once."""
import argparse
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(data):
    return json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    protocol = ROOT / "protocol.json"
    spec = json.loads(protocol.read_bytes())
    inputs = {name: digest(ROOT / name) for name in spec["inputs_sha256"]}
    for name, pin in spec["previous_sha256"].items():
        require(digest(ROOT.parent / name) == pin, "first experiment changed")
    require(inputs == spec.get("inputs_sha256", {}), "exchange fixture mismatch")
    result = {
        "id": spec["id"], "version": spec["version"], "evidence": spec["evidence"],
        "protocol_sha256": digest(protocol), "code_sha256": digest(Path(__file__)),
        "inputs_sha256": inputs, **experiment(),
    }
    output = ROOT / "result.json"
    data = encode(result)
    if args.capture:
        with output.open("x", encoding="utf-8") as file:
            file.write(data)
    else:
        require(output.read_bytes() == data.encode(), "result mismatch")
    print(encode(result["summary"]), end="")


from itertools import product


ACTIONS = (-2, -1, 0, 1, 2)
RATINGS = (30, 40, 50, 60)


def speed_trace(meta):
    data = (ROOT / meta["url"].split("/")[-1]).read_bytes()
    original = data.replace(b"\n", b"\r\n")
    require(len(original) == meta["bytes"] and hashlib.sha256(original).hexdigest() == meta["sha256"],
            "EPA source identity")
    rows = [line.split() for line in data.decode("ascii").splitlines()[2:]]
    require([int(i) for i, v in rows] == list(range(len(rows))), "nonuniform source seconds")
    speed = [float(v) * 0.44704 for i, v in rows]
    require(speed[0] == speed[-1] == min(speed) == 0, "stationary endpoints")
    return speed


def road(speed, mass):
    forces = []
    length = dissipated = 0
    for v, w in zip(speed, speed[1:]):
        mean = (v + w) / 2
        length += mean
        rolling = mass * 9.81 * 0.01 * mean
        drag = 0.5 * 1.225 * 0.62 * (v**3 + v*v*w + v*w*w + w**3) / 4
        forces.append((mass * (w*w-v*v) / 2 + rolling + drag) / 1000)
        # Simpson's rule integrates the cubic speed term independently.
        dissipated += rolling + 0.5 * 1.225 * 0.62 * (v**3 + 4*mean**3 + w**3) / 6
    require(abs(sum(forces)*1000 - dissipated) < 1e-5, "road energy closure")
    return forces, length / 1000


def plant(rating, power, regen, u):
    need = power + (rating - 30) / 30
    assist = 9*u if u >= 0 else 10*u/0.9
    if need < 0:
        if u > 0 or (u < 0 and not regen) or assist < need:
            return None
        return 0.0, 0.0, assist - need
    engine = need - assist
    if not 0 <= engine <= rating:
        return None
    efficiency = 0.39 - 0.18 * (engine/rating - 0.75)**2 - (rating-30)/3000
    return engine/efficiency, engine, 0.0


def optimize(rating, requests, heat_limit, regen):
    # State energy is stored in 10 kJ steps. Path bytes encode action + 2.
    states = {(15, 0): (0.0, b"")}
    for p in requests:
        options = [(u, point[0]) for u in ACTIONS if (point := plant(rating, p, regen, u))]
        nxt = {}
        for (stock, heat), (fuel, actions) in states.items():
            for u, cost in options:
                new = stock - u
                hot = max(0, heat - 1) + abs(u)
                if new < 0 or new > 30 or hot > 5 * heat_limit:
                    continue
                key = new, hot
                if key not in nxt or fuel + cost < nxt[key][0]:
                    nxt[key] = fuel + cost, actions + bytes([u+2])
        # Less heat with the same stock and no more fuel dominates exactly.
        states = {}
        best = {}
        for key in sorted(nxt):
            stock, heat = key
            if stock not in best or nxt[key][0] < best[stock]:
                best[stock] = nxt[key][0]
                states[key] = nxt[key]
        if not states:
            break
    return min((v for (s, h), v in states.items() if s == 15), default=None)


def simulate(rating, demands, cap, regen):
    optimum = optimize(rating, demands, cap, regen)
    if optimum is None:
        return {"feasible": False}
    cost, path = optimum
    require(len(path) == len(demands), "partial trajectory")
    units = [v - 2 for v in path]
    stock, heat, max_heat = 150, 0, 0
    shaft = brake = losses = recovered = fuel = 0
    for u, p in zip(units, demands):
        q, engine, friction = plant(rating, p, regen, u)
        stock -= 10*u
        heat = max(0, heat - 1) + abs(u)
        max_heat = max(max_heat, heat)
        require(0 <= stock <= 300 and heat <= 5*cap, "stock or heat limit")
        fuel += q
        shaft += engine
        brake += friction
        losses += abs(10*u) * (0.1 if u >= 0 else 1/0.9 - 1)
        if p + (rating-30)/30 < 0:
            recovered -= 10*u
    residual = abs(shaft - brake - sum(demands) - len(demands)*(rating-30)/30 - losses)
    require(residual < 1e-6 and stock == 150 and abs(fuel-cost) < 1e-6, "dispatch balance")
    require(regen or recovered == 0, "unexpected energy recovery")
    return {"feasible": True, "fuel_kJ": cost, "heat_peak": max_heat,
            "braking_recovered_kJ": recovered, "friction_kJ": brake, "engine_kJ": shaft,
            "battery_loss_kJ": losses, "balance_error_kJ": residual,
            "terminal_kJ": stock, "action_sha256": hashlib.sha256(path).hexdigest()}


def reference_checks():
    import runpy
    old = runpy.run_path(str(ROOT.parent / "run.py"))
    for rating in RATINGS:
        for u in ACTIONS:
            result = plant(rating, 24, False, u)
            prior = old["transition"]((3, 0), rating, 24, u, 3)
            require((result is None) == (prior is None), "legacy map feasibility")
            if prior:
                require(abs(5 * result[0] - prior[1]) < 1e-8, "legacy map changed")
    demand = (12, -14, 30, -25, 16)
    for rating in RATINGS:
        for regen in (True, False):
            costs = []
            for sequence in product(ACTIONS, repeat=len(demand)):
                if sum(sequence) != 0:
                    continue
                # All five-stage paths satisfy stock and cap=3 by construction.
                samples = [plant(rating, p, regen, u) for p, u in zip(demand, sequence)]
                if all(samples):
                    costs.append(sum(r[0] for r in samples))
            require(abs(min(costs) - optimize(rating, demand, 3, regen)[0]) < 1e-7,
                    "short dispatch disagrees with enumeration")


def experiment():
    reference_checks()
    sources = json.loads((ROOT / "protocol.json").read_bytes())["sources"]
    urban, highway = map(speed_trace, sources)
    require((len(urban), len(highway)) == (1370, 766), "incomplete traces")
    city, urban_km = road(urban, 1500)
    summary = {"UDDS_km": round(urban_km, 5)}
    cases, screen = [], []
    for mode, regen in (("friction", False), ("regen", True)):
        training = {r: simulate(r, city, 3, regen) for r in RATINGS}
        for rating, row in training.items():
            screen.append({"mode": mode, "rating_kW": rating, **row})
        eligible = [r for r in RATINGS if training[r]["feasible"]]
        if not eligible:
            summary[mode + "_status"] = "no feasible urban rating"
            continue
        choices = {"sequential": min(eligible), "joint": min(eligible, key=lambda r: training[r]["fuel_kJ"])}
        for name, rating in choices.items():
            summary[mode + "_" + name + "_kW"] = rating
        paired = []
        for mass, cap in product((1300, 1500, 1800), (2, 4)):
            demands, km = road(highway, mass)
            summary["HWFET_km"] = round(km, 5)
            trials = {r: simulate(r, demands, cap, regen) for r in sorted(set(choices.values()))}
            for name, rating in choices.items():
                result = trials[rating]
                if result["feasible"]:
                    result["MJ_100km"] = result["fuel_kJ"] / (10*km)
                cases.append({"mode": mode, "arm": name, "mass_kg": mass, "heat_cap": cap,
                              "rating_kW": rating, **result})
            if all(row["feasible"] for row in trials.values()):
                paired.append([trials[choices[name]]["fuel_kJ"] for name in ("sequential", "joint")])
        summary[mode + "_valid_pairs"] = len(paired)
        if paired:
            summary[mode + "_paired_saving_kJ"] = round(sum(s-j for s, j in paired)/len(paired), 5)
            summary[mode + "_mean_joint_MJ_100km"] = round(sum(j for s, j in paired)/(10*km*len(paired)), 5)
    return {"summary": summary, "cases": cases, "UDDS_selection": screen,
            "checks": {"duration_s": [len(urban)-1, len(highway)-1], "reconstructed_sources": 2,
                       "v1_transition_checks": 20, "enumerated_reference_checks": 8}}



if __name__ == "__main__":
    main()
