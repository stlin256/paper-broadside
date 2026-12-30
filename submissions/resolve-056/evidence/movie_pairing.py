#!/usr/bin/env python3
"""Original offline construction of anonymous, rating-grounded preference pairs.
No network requests, user IDs, timestamps, or individual rating values are emitted.
MovieLens-derived outputs retain MovieLens usage conditions, not CC BY.
"""
from collections import Counter, defaultdict
import csv
import hashlib
import io
import itertools
import random
import zipfile

SOURCE_URL = "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip"
SOURCE_SHA256 = "696d65a3dfceac7c45750ad32df2c259311949efec81f0f144fdfb91ebc9e436"
SEED = 20261230
MIN_POPULARITY = 20
POSITIVE_MIN = 4.0
NEGATIVE_MAX = 2.0
LICENSE_URL = "https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html"
CITATION = "F. Maxwell Harper and Joseph A. Konstan. 2015. The MovieLens Datasets: History and Context. ACM TiiS 5(4), Article 19. https://doi.org/10.1145/2827872"

def load(path):
 raw = path.read_bytes()
 got = hashlib.sha256(raw).hexdigest()
 if got != SOURCE_SHA256: raise ValueError(f"MovieLens ZIP hash mismatch: {got}")
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  movies = {int(r["movieId"]):r["title"] for r in csv.DictReader(io.StringIO(z.read("ml-latest-small/movies.csv").decode("utf-8")))}
  ratings = list(csv.DictReader(io.StringIO(z.read("ml-latest-small/ratings.csv").decode("utf-8"))))
  license_text = z.read("ml-latest-small/README.txt").decode("utf-8")
 if "any research purposes" not in license_text or "commercial or revenue-bearing" not in license_text:
  raise ValueError("Expected MovieLens usage conditions absent")
 popularity = Counter(int(r["movieId"]) for r in ratings)
 by_user = defaultdict(dict)
 for r in ratings:
  uid, mid, score = int(r["userId"]), int(r["movieId"]), float(r["rating"])
  if mid in by_user[uid]: raise ValueError("Duplicate user/movie rating needs review")
  by_user[uid][mid] = score
 positives, negatives = {}, {}
 for uid, rated in by_user.items():
  positives[uid] = {mid for mid,score in rated.items() if score >= POSITIVE_MIN and popularity[mid] >= MIN_POPULARITY}
  negatives[uid] = {mid for mid,score in rated.items() if score <= NEGATIVE_MAX and popularity[mid] >= MIN_POPULARITY}
 return movies, popularity, positives, negatives, {"movies":len(movies),"ratings":len(ratings),"anonymous_profiles":len(by_user),"popular_movies":sum(n>=MIN_POPULARITY for n in popularity.values())}

def eligible_pairs(positive, negative):
 result = []
 for ua, ub in itertools.combinations(sorted(positive),2):
  # Five cross-disliked positives provide one candidate and four context movies.
  if len(positive[ua] & negative[ub]) < 5: continue
  if len(positive[ub] & negative[ua]) < 5: continue
  if len(negative[ua] & negative[ub]) < 2: continue
  result.append((ua,ub))
 return result

def choose_disjoint(ordered, limit):
 selected, used = [], set()
 for ua,ub in ordered:
  if ua in used or ub in used: continue
  selected.append((ua,ub)); used.update([ua,ub])
  if len(selected) == limit: break
 return selected

def prompt(liked, choices):
 context = "; ".join(liked)
 options = "\n".join(f"({c['label']}) {c['title']}" for c in choices)
 return "Find a movie similar to these movies liked by a user: " + context + ".\nOptions:\n" + options + "\nAnswer with exactly one option letter."

def build(selected, strategy, movies, popularity, positive, negative):
 rank = lambda mids: sorted(mids,key=lambda m:(-popularity[m],m))
 pairs, examples = [], []
 option_rng = random.Random(SEED + (0 if strategy == "seeded_disjoint" else 1))
 for n,(ua,ub) in enumerate(selected,1):
  opposite_a = rank(positive[ua] & negative[ub])
  opposite_b = rank(positive[ub] & negative[ua])
  shared_negative = rank(negative[ua] & negative[ub])
  ca,cb = opposite_a[0],opposite_b[0]
  liked_a,liked_b = opposite_a[1:5],opposite_b[1:5]
  option_ids = [ca,cb,*shared_negative[:2]]
  option_rng.shuffle(option_ids)
  assert len(set(option_ids)) == 4
  assert not set(option_ids) & set(liked_a+liked_b)
  assert set(liked_a) <= positive[ua] & negative[ub]
  assert set(liked_b) <= positive[ub] & negative[ua]
  assert sum(mid in positive[ua] for mid in option_ids) == 1
  assert sum(mid in positive[ub] for mid in option_ids) == 1
  assert sum(mid in negative[ua] for mid in option_ids) == 3
  assert sum(mid in negative[ub] for mid in option_ids) == 3
  choices = [{"label":chr(65+i),"title":movies[mid]} for i,mid in enumerate(option_ids)]
  ta,tb = chr(65+option_ids.index(ca)),chr(65+option_ids.index(cb))
  assert ta != tb
  pid = f"{strategy}-{n:03d}"
  pa,pb = prompt([movies[m] for m in liked_a],choices),prompt([movies[m] for m in liked_b],choices)
  # Deliberately no source profile identifiers or per-profile rating values.
  pairs.append({"pair_id":pid,"selection":strategy,"liked_a":[movies[m] for m in liked_a],"liked_b":[movies[m] for m in liked_b],"choices":choices,"target_a":ta,"target_b":tb,"prompt_a":pa,"prompt_b":pb})
  examples.extend([{"id":pid+"-a","pair_id":pid,"selection":strategy,"view":"a","prompt":pa,"target":ta},{"id":pid+"-b","pair_id":pid,"selection":strategy,"view":"b","prompt":pb,"target":tb}])
 return pairs,examples
