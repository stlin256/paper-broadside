"""Original, standard-library-only TVBench ES regeneration audit; no model calls.
Only aggregate statistics are emitted. Source JSONs are read in memory.
"""
import argparse
from collections import Counter
from hashlib import sha256
from fractions import Fraction
from itertools import combinations, permutations
import json
from pathlib import Path
import random
from urllib.request import urlopen

SOURCES = {
    'initial': ('4501d2f1152782217d1dc4eaccceb558b067805b', 'de5067296c74acc26e7d072b9dc849317c8603d2da05b6dfa19998392ee94205'),
    'frozen': ('1d933b2aced8da5d6b315bb6a37807d126e05526', '0204be63082e6b44024e6b0bebc81227d5c040581c72c5248e41b7795c27cd3c'),
}
SEEDS = (0, 1, 2, 3, 42, 20261230)

def read(name, local):
    rev, digest = SOURCES[name]
    url = f'https://huggingface.co/datasets/FunAILab/TVBench/resolve/{rev}/json/egocentric_sequence.json'
    raw = Path(local).read_bytes() if local else urlopen(url, timeout=60).read()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Input digest mismatch: '+name)
    return json.loads(raw)

def tokens(text):
    return tuple(text.split(', '))

def adjacent(a, b):
    if len(a) != len(b):
        return False
    mismatches = [i for i, (x,y) in enumerate(zip(a,b)) if x != y]
    return (len(mismatches) == 2 and
            a[mismatches[0]] == b[mismatches[1]] and
            a[mismatches[1]] == b[mismatches[0]])

def degrees(options):
    degree = [0] * len(options)
    for i,j in combinations(range(len(options)), 2):
        if adjacent(options[i], options[j]):
            degree[i] += 1
            degree[j] += 1
    return degree

def select(options, wanted):
    """Uses a single question's four options; no labels or cross-row lookup."""
    d = degrees(options)
    return options[d.index(wanted)] if d.count(wanted) == 1 else None

def score(options_and_answers, wanted):
    hits = misses = abstentions = 0
    for opts, answer in options_and_answers:
        prediction = select(opts, wanted)
        abstentions += prediction is None
        hits += prediction == answer
        misses += prediction is not None and prediction != answer
        # Check the prediction invariant under every candidate permutation.
        for order in permutations(opts):
            if select(order, wanted) != prediction:
                raise AssertionError('Option order affects prediction')
    return {'correct':hits, 'wrong':misses, 'abstain':abstentions,
            'n':hits+misses+abstentions}

def prepare(rows, require_distinct=True):
    pairs = []
    for row in rows:
        opts = tuple(tokens(x) for x in row['candidates'])
        answer = tokens(row['answer'])
        if len(opts) != 4 or opts.count(answer) < 1 or (require_distinct and len(set(opts)) != 4):
            raise ValueError('Invalid candidate set')
        if any(Counter(x) != Counter(answer) for x in opts):
            raise ValueError('Candidate action multisets differ')
        pairs.append((opts,answer))
    return pairs

def distance_unique(a,b):
    if len(set(a)) != len(a) or Counter(a) != Counter(b):
        return None
    permutation = [a.index(t) for t in b]
    visited = set()
    cycles = 0
    for i in range(len(a)):
        if i not in visited:
            cycles += 1
            j = i
            while j not in visited:
                visited.add(j)
                j = permutation[j]
    return len(a)-cycles

def regenerate(pairs, seed):
    rng = random.Random(seed)
    generated = []
    pools = []
    for opts, answer in pairs:
        pool = set()
        for i,j in combinations(range(len(answer)),2):
            variant = list(answer)
            variant[i],variant[j] = variant[j],variant[i]
            variant = tuple(variant)
            if variant != answer:
                pool.add(variant)
        pool = sorted(pool)
        if len(pool) < 3:
            raise ValueError('Fewer than three distinct single-swap negatives')
        pools.append(len(pool))
        negatives = iter(rng.sample(pool,3))
        # Preserve the correct slot of the frozen release, replace only negatives.
        new_options = tuple(answer if o == answer else next(negatives) for o in opts)
        generated.append((new_options,answer))
    return generated, pools

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--initial')
    parser.add_argument('--frozen')
    args = parser.parse_args()
    initial_raw,frozen_raw = read('initial',args.initial),read('frozen',args.frozen)
    initial,frozen = prepare(initial_raw, require_distinct=False),prepare(frozen_raw)
    if len(initial) != len(frozen):
        raise ValueError('Version sizes differ')
    stats = {'sources': {k:{'revision':v[0],'sha256':v[1]} for k,v in SOURCES.items()},
             'method':'Regenerate three distinct single-swap negatives; frozen correct slot unchanged',
             'seeds':list(SEEDS), 'n':len(frozen),
             'initial':{'isolated':score(initial,0),'hub':score(initial,3)},
             'frozen':{'isolated':score(frozen,0),'hub':score(frozen,3)}}
    stats['initial']['distinct_candidate_count_histogram'] = dict(Counter(len(set(o)) for o,a in initial))
    stats['initial']['answer_appearance_histogram'] = dict(Counter(o.count(a) for o,a in initial))
    stats['all_answers_have_distinct_actions'] = all(len(set(a))==len(a) for _,a in initial+frozen)
    changes = Counter()
    distances = Counter()
    center_edges_initial = center_edges_frozen = 0
    candidate_changes = Counter()
    initial_to_frozen_distractors_unchanged = 0
    for old_row,new_row,(old_opts,old_answer),(new_opts,new_answer) in zip(initial_raw,frozen_raw,initial,frozen):
        changes['same_question'] += old_row['question'] == new_row['question']
        changes['same_video_basename'] += Path(old_row['video']).name == Path(new_row['video']).name
        changed = [i for i in range(4) if old_opts[i]!=new_opts[i]]
        candidate_changes[len(changed)] += 1
        new_correct_slot = new_opts.index(new_answer)
        if changed == [new_correct_slot] and old_opts[new_correct_slot] == old_answer:
            changes['only_correct_slot_replaced'] += 1
        changes['new_correct_slot_was_old_answer'] += old_opts[new_correct_slot] == old_answer
        distances[str(distance_unique(old_answer,new_answer))] += 1
        center_edges_initial += sum(adjacent(old_answer,o) for o in old_opts if o!=old_answer)
        center_edges_frozen += sum(adjacent(new_answer,o) for o in new_opts if o!=new_answer)
        initial_to_frozen_distractors_unchanged += all(old_opts[i]==new_opts[i] for i in range(4) if i!=new_correct_slot)
    stats['version_comparison'] = dict(changes)
    stats['version_comparison']['changed_candidate_count_histogram'] = dict(sorted(candidate_changes.items()))
    stats['version_comparison']['min_transpositions_old_to_new_answer'] = dict(sorted(distances.items()))
    stats['version_comparison']['all_three_distractors_unchanged'] = initial_to_frozen_distractors_unchanged
    stats['initial']['answer_to_negative_single_swap_edges'] = center_edges_initial
    stats['frozen']['answer_to_negative_single_swap_edges'] = center_edges_frozen
    unique_answers = sorted({a for o,a in frozen})
    exhaustive = Counter()
    answer_frequency = Counter(a for o,a in frozen)
    expected_hub_hits = Fraction()
    for answer in unique_answers:
        pool = set()
        for i,j in combinations(range(len(answer)),2):
            variant = list(answer)
            variant[i],variant[j] = variant[j],variant[i]
            if tuple(variant) != answer:
                pool.add(tuple(variant))
        pool = sorted(pool)
        edges = {(i,j):adjacent(pool[i],pool[j]) for i,j in combinations(range(len(pool)),2)}
        good = bad = 0
        for i,j,k in combinations(range(len(pool)),3):
            ij,ik,jk = edges[i,j],edges[i,k],edges[j,k]
            ambiguous = (ij and ik) or (ij and jk) or (ik and jk)
            bad += ambiguous
            good += not ambiguous
        expected_hub_hits += answer_frequency[answer] * Fraction(good,good+bad)
        exhaustive['unique_answers'] += 1
        exhaustive['candidate_triples'] += good+bad
        exhaustive['hub_correct'] += good
        exhaustive['hub_abstain'] += bad
        exhaustive['answers_with_any_hub_abstention'] += bad>0
    stats['exhaustive_unique_answer_pools'] = dict(exhaustive)
    stats['exhaustive_unique_answer_pools']['question_uniform_expected_accuracy'] = {'exact_fraction':str(expected_hub_hits/len(frozen)),'percent':float(expected_hub_hits/len(frozen)*100)}
    stats['frozen']['answers_with_repeated_action_tokens'] = sum(len(set(a))<len(a) for o,a in frozen)
    stats['regenerated'] = []
    for seed in SEEDS:
        regenerated,pool_sizes = regenerate(frozen,seed)
        shapes = Counter(','.join(map(str,sorted(degrees(o)))) for o,a in regenerated)
        stats['regenerated'].append({'seed':seed,'isolated':score(regenerated,0),'hub':score(regenerated,3),
            'sorted_degree_histogram':dict(shapes),'pool_size_min':min(pool_sizes),'pool_size_max':max(pool_sizes)})
    print(json.dumps(stats,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
