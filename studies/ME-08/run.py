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
    inputs = {path.name: digest(path) for path in ROOT.glob("ME-*.json")}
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


def transition(state, rating, load, units, heat_limit):
    # A positive action discharges 50 kJ per unit over a 5-second stage.
    stock, heat = state
    stock -= units
    heat = max(0, heat - 1) + abs(units)
    if not 0 <= stock <= 6 or heat > heat_limit:
        return None
    assist = 9 * units if units >= 0 else 10 * units / 0.9
    engine = load + (rating - 30) / 30 - assist
    if not 0 <= engine <= rating:
        return None
    efficiency = 0.39 - 0.18 * (engine / rating - 0.75)**2 - (rating - 30) / 3000
    return (stock, heat), engine * 5 / efficiency


def optimize(rating, cycle, limit):
    ledger = {(3, 0): (0, ())}
    for power in cycle:
        next_states = {}
        for state, (fuel, controls) in ledger.items():
            for u in ACTIONS:
                entry = transition(state, rating, power, u, limit)
                if entry is None:
                    continue
                new_state, cost = entry
                candidate = (fuel + cost, controls + (u,))
                if new_state not in next_states or candidate < next_states[new_state]:
                    next_states[new_state] = candidate
        ledger = next_states
    return min((v for (stock, heat), v in ledger.items() if stock == 3), default=None)


def reference(rating, cycle, limit):
    valid = []
    for controls in product(ACTIONS, repeat=len(cycle)):
        if sum(controls) != 0:
            continue
        state, fuel = (3, 0), 0
        for load, u in zip(cycle, controls):
            entry = transition(state, rating, load, u, limit)
            if entry is None:
                break
            state, cost = entry
            fuel += cost
        else:
            valid.append((fuel, controls))
    return min(valid, default=None)


def experiment():
    train = (10, 30, 46, 5, 20, 45, 33, 12)
    test = [((46, 45, 33, 30, 20, 12, 10, 5), cap) for cap in (2, 3, 4)]
    test += [(cycle, cap) for cycle in (train[::-1], train[3:] + train[:3],
                                        (5, 10, 12, 20, 30, 33, 45, 46)) for cap in (2, 3, 4)]
    for rating in RATINGS:
        for cap in (2, 4):
            short = train[:5]
            require(optimize(rating, short, cap) == reference(rating, short, cap),
                    "enumeration disagrees")
    scores = [(r, optimize(r, train, 3)) for r in RATINGS]
    feasible = [(r, result) for r, result in scores if result]
    choices = {"sequential": min(feasible)[0], "joint": min(feasible, key=lambda x: x[1])[0]}
    cases, summary = [], {}
    for name, rating in choices.items():
        total, failures = 0, 0
        for cycle, cap in test:
            trial = optimize(rating, cycle, cap)
            record = {"arm": name, "power_kW": cycle, "heat_limit": cap, "feasible": bool(trial)}
            if trial:
                fuel, controls = trial
                require(sum(controls) == 0, "terminal stock mismatch")
                power_from_engine = sum(p + (rating - 30) / 30 -
                                        (9 * u if u >= 0 else 10*u/0.9)
                                        for p, u in zip(cycle, controls))
                losses = sum(max(0, u) * 50 * (1/0.9 - 0.9) for u in controls)
                balance = 5 * (power_from_engine - sum(cycle) - len(cycle)*(rating-30)/30)
                require(abs(balance - losses) < 1e-8, "wheel energy ledger")
                record.update(fuel_kJ=fuel, actions=controls, losses_kJ=losses)
                total += fuel
            else:
                failures += 1
            cases.append(record)
        summary[name + "_kW"] = rating
        summary[name + "_failures"] = failures
        summary[name + "_mean_pass_fuel_kJ"] = round(total / (len(test) - failures), 5)
    matched = [(a, b) for a, b in zip(cases[:len(test)], cases[len(test):])
               if a["feasible"] and b["feasible"]]
    summary["paired"] = len(matched)
    summary["paired_mean_saving_kJ"] = round(
        sum(a["fuel_kJ"] - b["fuel_kJ"] for a, b in matched) / len(matched), 5)
    return {"summary": summary, "cases": cases,
            "checks": {"exhaustive_comparisons": 8, "training": scores, "terminal_equality": True}}



if __name__ == "__main__":
    main()
