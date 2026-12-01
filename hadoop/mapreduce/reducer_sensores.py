#!/usr/bin/env python3
"""Reducer de Hadoop Streaming para consolidar conteos y promedios históricos desde HDFS."""

import sys


def emit(key: str, count: int, total: float, is_var: bool) -> None:
    if key is None:
        return
    if is_var and count > 0:
        print(f"{key}\tcount={count}\tsum={total:.2f}\tavg={total / count:.4f}")
    else:
        print(f"{key}\tcount={count}")


def main() -> None:
    current_key = None
    count = 0
    total = 0.0
    is_var = False

    for line in sys.stdin:
        line = line.strip()
        if not line or "\t" not in line:
            continue
        key, val = line.split("\t", 1)

        if key != current_key:
            emit(current_key, count, total, is_var)
            current_key = key
            count = 0
            total = 0.0
            is_var = key.startswith("var:")

        if is_var and "," in val:
            v_str, c_str = val.split(",", 1)
            total += float(v_str)
            count += int(c_str)
        else:
            count += int(val)

    emit(current_key, count, total, is_var)


if __name__ == "__main__":
    main()
