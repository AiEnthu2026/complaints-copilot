import sys
from multiprocessing import Pool

from agent import usage


def work(n: int) -> None:
    for _ in range(n):
        usage.record(1)


if __name__ == "__main__":
    procs, per = int(sys.argv[1]), int(sys.argv[2])
    before = usage.today_total()
    with Pool(procs) as p:
        p.map(work, [per] * procs)
    after = usage.today_total()
    print(f"expected +{procs * per}, got +{after - before}")