"""Only candidate IDs, no questions, labels, video or metadata.
Batch input: JSON array of pairs per line. Online: one pair per line, null resets.
Returns 0 for first option and 1 for second. Ties go to the first.
"""
import json
import sys
from collections import Counter

if __name__ == "__main__":
    past = Counter()
    for line in sys.stdin:
        item = json.loads(line)
        if "--past" in sys.argv:
            if item is None:
                past.clear()
                continue
            left, right = item
            print(int(past[left] < past[right]), flush=True)
            past.update(item)
        else:
            counts = Counter(x for pair in item for x in pair)
            print(json.dumps([int(counts[a] < counts[b]) for a, b in item]))
