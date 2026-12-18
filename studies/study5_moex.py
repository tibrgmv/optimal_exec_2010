"""Offline Study 5. Run from the repository root with python -m studies.study5_moex."""

import argparse
from multiprocessing import Pool
import numpy as np
from afs.book import SYMS, CLOCK, CACHE, OUT, FLOW_T, convert, extract, jobs
from studies import moex_stats as stats
from studies.moex_cost import score, schedules, shape_params
from studies.moex_sim import check


def process(job):
    convert(job)
    return extract(job)


def batches(split, workers):
    with Pool(workers) as pool:
        for item in pool.imap_unordered(process, jobs(split)):
            print(item, flush=True)


def simulation():
    inputs = {}
    for symbol in SYMS:
        sample = []
        for j in jobs("train"):
            if j[0] == symbol:
                z = stats.load(j)
                sample.append((z["shape"].mean(0), z["audit_noise"]))
        inputs[symbol] = tuple(np.mean(a, axis=0) for a in zip(*sample))
    check(inputs)


def bucket_counts(z):
    q = np.digitize(z["q"] / z["best"], [1.5, 3])
    d = np.digitize(z["d"], [2, 3, 5])
    return np.bincount(4 * q + d, minlength=12).reshape(3, 4)


def flow_table(sym, split, days, records):
    w = stats.weights(len(days))
    for k, end in enumerate(FLOW_T):
        dt = end - (FLOW_T[k - 1] if k else 0)
        data = np.array([a[k] for a in days])
        for j, label in enumerate(["gap", "old", "interior", "far", "beyond"]):
            total, n = (w @ data[:, :, j]).T
            records.append(
                dict(
                    symbol=sym,
                    split=split,
                    end_s=end,
                    location=label,
                    n=int(n[0]),
                    **stats.estimate(total / n / dt, "lots_per_s")
                )
            )


def collapse(sym, split, samples, records):
    for key in ["D", "E", "moving"]:
        k = stats.AGG.index(key)
        y = np.stack([samples[g][:, :, k] for g in stats.SIZES])
        # Average absolute separation over the short grid avoids inventing half-lives
        # on paths that cross 50% repeatedly or never cross it.
        disp = np.ptp(y[:, :, :7], axis=0).mean(1)
        high_low = y[2, :, 6] - y[0, :, 6]
        records.append(
            dict(
                symbol=sym,
                split=split,
                metric=key,
                **stats.estimate(disp, "range_1ms_1s"),
                **stats.estimate(high_low, "large_minus_small_1s")
            )
        )


def report(step):
    audits, shapes, features, buckets, records, flows, reg, disp, fits, costs, sch, calibration = (
        [] for _ in range(12)
    )
    pooled = {}
    for sym in SYMS:
        samples, design = {}, {}
        for split in ["train", "holdout"]:
            print(sym, split, flush=True)
            jd = [job for job in jobs(split) if job[0] == sym]
            data = [stats.load(j) for j in jd]
            for z in data:
                assert z["schema"] == 3
            profiles = np.stack([z["shape"] for z in data])
            spread = np.mean([z["audit_spread"] for z in data])
            boot = stats.shape_table(sym, split, profiles, spread, shapes)
            if split == "train":
                train_profile = boot
                f = boot[0]
                mid = np.array([z["audit_mid"] for z in data])
            day_sums, flow_sums, daily_design = [], [], []
            counts = np.zeros((3, 4), int)
            for (_, day), z in zip(jd, data):
                audits.append(stats.shape_day(z, day, split, sym))
                if step >= 1:
                    features.append(stats.features(sym, day, split, z, f))
                if step >= 2:
                    counts += bucket_counts(z)
                if step >= 3:
                    day_sums.append(stats.daily_curves(z))
                    daily_design.append(stats.flow_day(z, f))
                    flow_sums.append(
                        np.stack(
                            [np.nansum(z["net"][:, :, :5], axis=0), np.isfinite(z["net"][:, :, :5]).sum(0)],
                            axis=1,
                        )
                    )
            for i, label in enumerate(stats.SIZES):
                for j, depth in enumerate(["1", "2", "3-4", "5+"]):
                    buckets.append(
                        dict(
                            symbol=sym,
                            split=split,
                            volume=label,
                            ticks=depth,
                            events=counts[i, j],
                            eligible=int(counts[i, j] >= 200),
                        )
                    )
            if step >= 3:
                samples[split] = stats.curves(sym, split, day_sums, records)
                pooled.setdefault(split, []).append(samples[split]["all"])
                design[split] = np.stack(daily_design)
                flow_table(sym, split, flow_sums, flows)
                collapse(sym, split, samples[split], disp)
            if step >= 4 and split == "holdout":
                runs = [{k[4:]: v for k, v in z.items() if k.startswith("run_")} for z in data]
            del data
        if step >= 3:
            stats.regression(sym, design["train"], design["holdout"], reg)
            params = stats.fitting(sym, samples["train"], samples["holdout"], fits)
            q, alpha = shape_params(f)
            calibration.append(
                dict(
                    symbol=sym,
                    q=q,
                    alpha=alpha,
                    rho1=1 / params["E", "exp"][0],
                    rho2=1 / params["D", "exp"][0],
                    elasticity_range=np.ptp(stats.elasticity(f)),
                )
            )
        if step >= 4:
            score(sym, runs, f, params, costs)
            schedules(sym, train_profile, samples["train"], mid, sch)
    stats.audit_table(stats.save(audits, "days"))
    if step >= 1:
        stats.save(shapes, "shape")
        stats.summary_features(stats.save(features, "depth_days"))
    if step >= 2:
        stats.save(buckets, "buckets")
    if step >= 3:
        # Dates and bootstrap weights coincide across instruments. Give each symbol equal weight.
        combined = []
        for split, x in pooled.items():
            means = np.mean(x, axis=0)
            for i, t in enumerate(CLOCK):
                row = dict(split=split, seconds=t)
                for k, metric in enumerate(stats.AGG):
                    row.update(stats.estimate(means[:, i, k], metric))
                combined.append(row)
        stats.save(combined, "equal_stock")
        stats.save(records, "curves")
        stats.save(flows, "refill")
        stats.save(reg, "flow_regression")
        stats.save(disp, "collapse")
        stats.save(fits, "fits")
        stats.save(calibration, "calibration")
    if step >= 4:
        stats.save(costs, "run_cost")
        stats.save(sch, "schedules")
        from studies.moex_plot import plot

        plot()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["prepare", "simulate", "step0", "step1", "step2", "step3", "step4"]
    )
    parser.add_argument("--split", choices=["train", "holdout"], default="train")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.action == "prepare":
        batches(args.split, args.workers)
    elif args.action == "simulate":
        simulation()
    else:
        report(int(args.action[-1]))


if __name__ == "__main__":
    main()
