"""ACL 2024 long 481. Python 3. Run with pdftotext -layout output path."""
from decimal import Decimal
import re
import sys

lines = open(sys.argv[1], encoding='utf-8').read().split('\n')


def rows(lo, hi, n):
    for j in range(lo, hi+1):
        tokens = re.findall(r'(?<!\S)\d+(?:\.\d+)?(?=\s|$)', lines[j-1])
        assert len(tokens) >= n, ('Check PDF extraction', j)
        yield j, [int(Decimal(z)*10) for z in tokens[:n]]


def bounds(q, n):
    # For displayed q tenths of a percentage point, keep both ties.
    return ((2*q-1)*n+1999)//2000, ((2*q+1)*n)//2000


def feasible(q, n):
    lo, hi = bounds(q, n)
    return lo <= hi


def report(data, denominators):
    good = 0
    for j, r in data:
        parts = [bounds(q, n) for q, n in zip(r[:-1], denominators)]
        lo, hi = bounds(r[-1], sum(denominators))
        bad = [i for i, (x, y) in enumerate(parts) if x > y]
        if bad:
            assert len(bad) == 1
            i = bad[0]
            rest = sum(x for x, y in parts if x <= y)
            print('line', j, 'incompatible column', i+1, r[i]/10,
                  'denominator', denominators[i], 'counts compatible with total if only this cell changes', lo-rest, hi-rest)
        elif sum(x for x, y in parts) > hi or sum(y for x, y in parts) < lo:
            print('line', j, 'inconsistent average', r[-1]/10, 'requires', (lo, hi), 'sum of counts', sum(x for x, y in parts))
        else:
            good += 1
    print('compatible aggregate and categories', good, '/', len(data))


def minimum(data):
    # State for a given subtotal: minimum mismatched categories, count of
    # minimizing vectors and one witness. Averages are ignored in this step.
    dp = {0: (0, 1, [])}
    for i in range(9):
        prev, dp = dp, {}
        for m in range(1, 218):
            cost = sum(not feasible(r[i], m*15) for j, r in data)
            for old, (v, count, vec) in prev.items():
                y = old + m
                if y > 217:
                    continue
                if y not in dp or v + cost < dp[y][0]:
                    dp[y] = (v + cost, count, vec + [m])
                elif v + cost == dp[y][0]:
                    dp[y] = (v + cost, count + dp[y][1], dp[y][2])
    return dp[217]


base = [160, 140, 120, 160, 200, 80, 80, 60]
for table, a, b in [(2, 313, 333), (4, 386, 395)]:
    print('Table', table)
    good = 0
    for j, v in rows(a, b, 13):
        rates = v[4:12]
        pairs = [bounds(q, n) for q, n in zip(rates, base)]
        bad = [(i+1, q/10, n) for i, (q, n) in enumerate(zip(rates, base)) if not feasible(q, n)]
        if bad:
            print('line', j, 'bad (column, rate, denominator)', bad)
            continue
        assert all(x == y for x, y in pairs)
        total = sum(x for x, y in pairs)
        assert total == v[-1], j
        good += 1
        if j in (313, 315, 391, 393):
            print('headline line', j, 'successes', total, 'out of 1000')
    print('fully compatible rows', good, '/', b-a+1)
t7 = list(rows(686, 706, 10))
t8 = list(rows(715, 720, 10))
for table, data in [(7, t7), (8, t8)]:
    err, count, sizes = minimum(data)
    print('Table', table, 'minimum incompatible cells', err, 'minimizers', count, 'example', sizes)
    assert count == 1 and sizes == [30, 28, 28, 30, 14, 29, 7, 29, 22]
    report(data, [m*15 for m in sizes])
