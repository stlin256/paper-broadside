"""Predict from anonymous lengths only. Read one positive integer per line on stdin."""
import sys


def predict(n):
    return ["yes"] * (n // 2) + ["no"] * (n - n // 2)


if __name__ == "__main__":
    for line in sys.stdin:
        length = int(line)
        if length <= 0:
            raise ValueError("All lists must be nonempty")
        print(*predict(length))
