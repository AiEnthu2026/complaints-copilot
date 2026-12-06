import csv
import statistics
import sys
import time
from pathlib import Path

from agent.tools import sql, vector
from agent.tools.sql import get_complaint


def timed(fn, *args, **kwargs):
    start = time.perf_counter()
    fn(*args, **kwargs)
    return time.perf_counter() - start


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    with Path("eval/dev_set.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))[:n]
    r_times, s_times = [], []
    for i, row in enumerate(rows):
        cid = int(row["complaint_id"])
        c = get_complaint(cid)
        r = timed(vector.search, c["narrative"], k=5, exclude_id=cid)
        s = timed(sql.get_stats, row["true_issue"], c["company"])
        if i:
            r_times.append(r)
            s_times.append(s)
    print(f"retrieve median {statistics.median(r_times):.2f}s, "
          f"stats median {statistics.median(s_times):.2f}s (n={len(r_times)})")


if __name__ == "__main__":
    main()