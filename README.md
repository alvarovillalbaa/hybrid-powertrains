# Hybrid powertrains

**Does joint engine rating and battery scheduling reduce charge-sustaining fuel input?**

- [ME-08 · Charge-sustaining hybrid co-design](studies/ME-08/README.md)
- [ME-08 · City selection and highway transfer](studies/ME-08/cycles/README.md)

## Reproduce

Run the following offline checks from this repository using CPython 3.12. Each check preserves the original observations.

```sh
python3.12 -B studies/ME-08/cycles/run.py --verify
python3.12 -B studies/ME-08/run.py --verify
```

The linked reports specify the evidence boundary, input sources and transfer limits.
