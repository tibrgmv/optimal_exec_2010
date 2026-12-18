"""Optional archive cross-check. Read only the local KDB block directory, never event payloads."""

import argparse
from multiprocessing import Pool
from pathlib import Path
import struct
import numpy as np
from afs.book import jobs, read, OUT
from studies.moex_stats import save


def security(directory, symbol, day):
    path = directory / f"{day[:4]}-{day[4:6]}-{day[6:]}.bin"
    with path.open("rb") as stream:
        signature, n = struct.unpack("<3sI", stream.read(7))
        if signature != b"KDB" or not 1 <= n <= 100000:
            raise ValueError(f"Unsupported KDB directory {path}")
        for _ in range(n):
            block = stream.read(128)
            if block[73:99].rstrip(b"\x00 ").decode("ascii", errors="ignore").split() == [symbol, "TQBR"]:
                tick, price = struct.unpack_from("<Qf", block, 41)
                return tick / 1e8, price * 1e8 / tick
    raise ValueError(f"{symbol} missing in {path}")


def verify(args):
    job, directory = args
    tape, a = read(job)
    symbol, day = job
    tick, lot = security(directory, symbol, day)
    book = tape.book
    unsorted = np.zeros(len(book), bool)
    missing = unsorted.copy()
    for h, s in enumerate([1, -1]):
        p, q = book[:, h, :, 0], book[:, h, :, 1]
        missing |= ((p <= 0) | (q <= 0)).any(1)
        unsorted |= (s * np.diff(p, axis=1) <= 0).any(1)
    return dict(
        symbol=symbol,
        date=day,
        tick_rub=tick,
        implied_lot=round(lot, 5),
        rows=a["rows"],
        missing_level=int(missing.sum()),
        bad_level_order=int(unsorted.sum()),
        raw_nonpositive_spread=a["crossed"],
        crossed=int((tape.spread <= 0).sum()),
        min_step_ns=a["min_update_ns"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    with Pool(4) as pool:
        rows = pool.map(verify, [(job, args.directory) for job in jobs("train") + jobs("holdout")])
    save(rows, "source")
