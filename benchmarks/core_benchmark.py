"""Opt-in reproducible microbenchmark; no timing thresholds in CI."""
import argparse
import statistics
import tempfile
import time
from pathlib import Path

from orion.core import Core
from orion.memory import Memory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations",type=int,default=100)
    args = parser.parse_args()
    if not 1 <= args.iterations <= 10000:
        parser.error("iterations must be 1–10000")
    with tempfile.TemporaryDirectory() as tmp:
        core = Core(Memory(Path(tmp)/"bench.sqlite3"))
        for command in ("remember benchmark value","recall benchmark","search benchmark"):
            samples = []
            for _ in range(args.iterations):
                start = time.perf_counter()
                result = core.execute(command)
                samples.append((time.perf_counter()-start)*1000)
                if not result.ok:
                    raise RuntimeError(result.code)
            ordered = sorted(samples)
            print(f"{command.split()[0]} n={len(samples)} median_ms={statistics.median(samples):.3f} p95_ms={ordered[(95*len(samples)+99)//100-1]:.3f}")


if __name__ == "__main__":
    main()
