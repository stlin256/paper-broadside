"""Recompute Lin 2004, section 3.3 equations 8 and 9, using only Python."""
from fractions import Fraction
from itertools import combinations


def lcs(left, right):
    """Enumerate all subsequences, sufficient for these small examples."""
    for size in range(min(len(left), len(right)), -1, -1):
        if set(combinations(left, size)).intersection(combinations(right, size)):
            return size


def check(name, first, second):
    matrix = [[lcs(s, t) for t in second] for s in first]
    forward = sum(map(max, matrix))
    backward = sum(map(max, zip(*matrix)))
    words = sum(map(len, first + second))
    score8 = Fraction(forward + backward, words)
    score9 = Fraction(2 * forward, words)
    reverse9 = Fraction(2 * backward, words)
    print(name, matrix, "A", forward, "B", backward, "words", words,
          "eq8", score8, "eq9", score9, "swapped_eq9", reverse9)
    assert (score8 == score9) == (forward == backward)


if __name__ == "__main__":
    words = ["北京", "下雨", "上海", "放晴"]
    check("one each", [words], [words])
    check("split second", [words], [words[:2], words[2:]])
    check("two each", [["a", "b"], ["c", "d"]], [["a", "c"], ["e", "f"]])
    check("same partition", [words[:2], words[2:]], [words[:2], words[2:]])
