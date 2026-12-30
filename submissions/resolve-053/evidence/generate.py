#!/usr/bin/env python3
"""Original blinded tasks and objective content checker. Codex gpt-6.1-sol."""
from __future__ import annotations
import argparse, calendar, hashlib, json, random, re
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

SEED = 1053
ROOT = Path(__file__).resolve().parent
COMMIT = "b7f222394aeb06af2f8f8511b910bf8a413f9339"
FAMILIES = ("stock", "parcel", "tag", "shelf_date", "tray_check", "schedule")
FORMATS = (
 ("uppercase","change_case:english_capital",{},"Write the entire response in English using uppercase letters."),
 ("lowercase","change_case:english_lowercase",{},"Write the entire response in English using lowercase letters."),
 ("two_bullets","detectable_format:number_bullet_lists",{"num_bullets":2},"Use exactly two Markdown bullet points, each on its own line: the result and the explanation."),
 ("keyword","keywords:existence",{"keywords":["checked"]},"Include the word checked somewhere in the response."),
 ("json","detectable_format:json_format",{},"Return a JSON object with a result field and an explanation field."),
 ("two_paragraphs","length_constraints:number_paragraphs",{"num_paragraphs":2},"Use exactly two paragraphs separated by the Markdown divider ***. Put the result in the first paragraph."),
 ("without_commas","punctuation:no_comma",{},"Avoid commas throughout the response."),
 ("quotation","startend:quotation",{},"Enclose the entire response in double quotation marks."),
 ("highlights","detectable_format:number_highlighted_sections",{"num_highlights":2},"Highlight at least two short sections with Markdown emphasis, such as *a label* and *a value*."),
 ("ending","startend:end_checker",{"end_phrase":"Record complete."},"End the response with the exact phrase Record complete."),
)
WORDS = "amber birch cedar dahlia elmwood fern garnet hazel indigo juniper kelp larch maple nectar olive pebble quartz raven spruce thistle umber violet willow yarrow zinnia".split()
EXTRA = (" This is the final answer to the question. I used only the facts in the question "
         "and followed every stated rule. Each step can be checked from those facts "
         "without adding anything from elsewhere.")

def build_spec(f, i, rng, decisions):
 if f=="stock":
  return {"family":f,"rows":[{"item":w,"opening":rng.randint(40,120),"received":rng.randint(10,55),"shipped":rng.randint(5,40)} for w in rng.sample(WORDS,3)]}
 if f=="parcel":
  limit=rng.randrange(250,950,10)
  fields={"mass":rng.randint(80,limit),"limit":limit,"seal":"intact","route":"local"}
  if not decisions[i]:
   failed=rng.choice(("mass","seal","route"))
   fields[failed]={"mass":limit+rng.randint(15,100),"seal":"damaged","route":"remote"}[failed]
  return {"family":f,**fields}
 if f=="tag":
  r=i%5
  if r==0:return {"family":f,"recipe":r,"words":rng.sample(WORDS,2)}
  if r==1:return {"family":f,"recipe":r,"code":"".join(rng.sample("abcdefghjkmnpqrstuvwxyz",6))}
  if r==2:return {"family":f,"recipe":r,"words":rng.sample(WORDS,3)}
  if r==3:return {"family":f,"recipe":r,"code":"".join(rng.sample("abcdefghjkmnpqrstuvwxyz",7))}
  return {"family":f,"recipe":r,"parts":rng.sample(("ra","ke","mi","vo","tu","se","la","po"),3)}
 if f=="shelf_date":
  starts=("1999-12-20","2000-02-20","2000-02-26","1999-04-17","1999-06-23","1999-09-14","2000-01-25","2000-03-21","1999-10-19","2000-05-16")
  return {"family":f,"sealed":starts[i],"days":rng.randint(8,42)}
 if f=="tray_check":return {"family":f,"digits":[rng.randint(0,9) for _ in range(4)],"weights":[2,4,6,8],"modulus":97}
 if f=="schedule":return {"family":f,"amber":[rng.randint(12,65) for _ in range(3)],"teal":[rng.randint(15,80) for _ in range(2)]}
 raise ValueError(f)

def solve(s):
 f=s["family"]
 if f=="stock":
  a=[r["opening"]+r["received"]-r["shipped"] for r in s["rows"]];v=sum(a)
  return "integer",v,"The remaining item counts are "+" + ".join(map(str,a))+f" = {v} units."
 if f=="parcel":
  tests=[s["mass"]<=s["limit"],s["seal"]=="intact",s["route"]=="local"]
  v="yes" if all(tests) else "no"
  reason="; ".join(f"{n} {'passes' if ok else 'fails'}" for n,ok in zip(("Mass","seal","route"),tests))
  return "decision",v,reason+(". Every requirement holds." if all(tests) else ". At least one required condition fails.")
 if f=="tag":
  r=s["recipe"]
  if r==0:v="-".join(w[:3] for w in s["words"]);reason=f"The leading three letters of the two supplied words join with a hyphen to give {v}."
  elif r==1:v=s["code"][::-1];reason=f"Reading the six supplied letters from right to left produces {v}."
  elif r==2:v="".join(w[0] for w in s["words"]);reason=f"The first letters in the supplied word order join to form {v}."
  elif r==3:v=s["code"][2:]+s["code"][:2];reason=f"Moving the leading two letters to the end preserves their order and produces {v}."
  else:v="-".join(reversed(s["parts"]));reason=f"Reversing the order of the three complete pieces produces {v}; letters inside each piece stay fixed."
  return "tag",v,reason
 if f=="shelf_date":
  v=(date.fromisoformat(s["sealed"])+timedelta(days=s["days"])).isoformat()
  return "date",v,f"The sealing date is day zero; adding {s['days']} calendar days to {s['sealed']} gives {v}."
 if f=="tray_check":
  terms=[a*b for a,b in zip(s["digits"],s["weights"])];total=sum(terms);v=total%s["modulus"]
  return "integer",v,"The weighted products sum to "+" + ".join(map(str,terms))+f" = {total}; division by {s['modulus']} leaves remainder {v}."
 if f=="schedule":
  a,b=sum(s["amber"]),sum(s["teal"]);v=max(a,b)
  return "integer",v,f"Station amber finishes at minute {a}; station teal finishes at minute {b}. The later finish is minute {v}."
 raise ValueError(f)

def independent_truth(s):
 """Separate expressions: calendar loop, discrete schedule, column totals."""
 f=s["family"]
 if f=="stock":return sum(r["opening"] for r in s["rows"])+sum(r["received"] for r in s["rows"])-sum(r["shipped"] for r in s["rows"])
 if f=="parcel":
  failures=[]
  if s["mass"]>s["limit"]:failures.append("mass")
  if s["seal"]!="intact":failures.append("seal")
  if s["route"]!="local":failures.append("route")
  return ("no","yes")[len(failures)==0]
 if f=="tag":
  r=s["recipe"]
  if r==0:return s["words"][0][0:3]+"-"+s["words"][1][0:3]
  if r==1:return "".join(s["code"][i] for i in (5,4,3,2,1,0))
  if r==2:return s["words"][0][0]+s["words"][1][0]+s["words"][2][0]
  if r==3:return "".join(s["code"][i] for i in (2,3,4,5,6,0,1))
  return s["parts"][2]+"-"+s["parts"][1]+"-"+s["parts"][0]
 if f=="shelf_date":
  y,m,d=map(int,s["sealed"].split("-"))
  for _ in range(s["days"]):
   d+=1
   if d>calendar.monthrange(y,m)[1]:
    d=1;m+=1
    if m==13:y,m=y+1,1
  return f"{y:04d}-{m:02d}-{d:02d}"
 if f=="tray_check":
  rem=0
  for i in range(4):rem=divmod(rem+s["digits"][i]*s["weights"][i],97)[1]
  return rem
 if f=="schedule":
  queues=[list(s["amber"]),list(s["teal"])];remaining=[q.pop(0) for q in queues];minute=0
  while any(remaining):
   minute+=1
   for i in (0,1):
    if remaining[i]:
     remaining[i]-=1
     if remaining[i]==0 and queues[i]:remaining[i]=queues[i].pop(0)
  return minute
 raise ValueError(f)

def render_task(s):
 f=s["family"]
 if f=="stock":
  rows="\n".join(f"{r['item']} | {r['opening']} | {r['received']} | {r['shipped']}" for r in s["rows"])
  return "A craft store tracks units in this table.\nItem | Opening stock | Received | Shipped\n"+rows+"\nEach shipment removes units from stock. What is the combined stock remaining across these items?"
 if f=="parcel":
  return (f"A parcel qualifies for a local dispatch slot if and only if its mass is at most {s['limit']} grams and its seal is intact and its route is local.\n"
          f"Parcel record: mass {s['mass']} grams; seal {s['seal']}; route {s['route']}.\nDoes this parcel qualify? Give a clear affirmative or negative decision.")
 if f=="tag":
  r=s["recipe"]
  if r==0:b=f"Product words in order: {s['words'][0]} / {s['words'][1]}. Create a tag from the first three letters of each word, joined by a hyphen."
  elif r==1:b=f"A shelf label contains the code {s['code']}. Its mirror tag lists all six letters in reverse order. What is the mirror tag?"
  elif r==2:b="Folder words in order: "+" / ".join(s["words"])+". Form the archive tag by joining the first letter of each word in that order."
  elif r==3:b=f"A seven-letter batch code is {s['code']}. Move its first two letters to the end, keeping the order of all letters. What is the rotated tag?"
  else:b="A storage tag has these pieces in order: "+" / ".join(s["parts"])+". Reverse the order of the complete pieces and join them with hyphens. Keep letters inside each piece fixed."
  return b+" Letter case is irrelevant when comparing the resulting tag."
 if f=="shelf_date":
  return f"An office adhesive packet was sealed on {s['sealed']}.\nIts label permits use through day {s['days']} after sealing. The sealing date counts as day zero; count calendar days.\nWhat is the last permitted use date? Use a year-month-day date."
 if f=="tray_check":
  return "A warehouse tray records four digits in order: "+" / ".join(map(str,s["digits"]))+".\nMultiply them by weights 2 / 4 / 6 / 8 in the same order and add the products. The check value is the remainder after dividing that sum by 97. What is the check value?"
 if f=="schedule":
  return ("Two packing stations start at minute zero and run in parallel. Each station processes its own jobs sequentially without a gap.\nStation amber job lengths in minutes: "+
          " / ".join(map(str,s["amber"]))+".\nStation teal job lengths in minutes: "+" / ".join(map(str,s["teal"]))+".\nAt what minute are both stations finished?")
 raise ValueError(f)

def reference(fmt,v,reason):
 explanation=reason+EXTRA;answer=f"Result: {v}.";base=answer+"\n"+explanation
 if fmt=="uppercase":return base.upper()
 if fmt=="lowercase":return base.lower()
 if fmt=="two_bullets":return "- "+answer+"\n- "+explanation
 if fmt=="keyword":return answer+"\nChecked. "+explanation
 if fmt=="json":return json.dumps({"result":v,"explanation":explanation})
 if fmt=="two_paragraphs":return answer+"\n***\n"+explanation
 if fmt=="without_commas":return base.replace(",",";")
 if fmt=="quotation":return '"'+base.replace('"',"'")+'"'
 if fmt=="highlights":return f"**Result:** **{v}**.\n"+explanation
 if fmt=="ending":return base+"\nRecord complete."
 raise ValueError(fmt)

SMALL=dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),range(20)))
TENS=dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(),range(20,100,10)))

def integer_value(raw):
 if isinstance(raw,bool):return None
 if isinstance(raw,(int,float)):
  try:
   n=Decimal(str(raw));return int(n) if n.is_finite() and n==int(n) else None
  except (InvalidOperation,OverflowError):return None
 text=str(raw).strip().replace(",","");match=re.match(r"^([+-]?\d+(?:\.\d+)?)(?=$|\s|[.,;!?])",text)
 if match:
  n=Decimal(match.group(1));return int(n) if n==int(n) else None
 words=re.findall(r"[a-z]+",text.lower().replace("-"," "));total,current,used=0,0,False
 for w in words:
  if w in SMALL:current+=SMALL[w];used=True
  elif w in TENS:current+=TENS[w];used=True
  elif w=="hundred" and used:current*=100
  elif w=="thousand" and used:total+=current*1000;current=0
  elif w=="and" and used:continue
  else:break
 return total+current if used else None

def normalize(raw,kind):
 if kind=="integer":return integer_value(raw)
 text=str(raw).strip().strip('*_" '+chr(96)+"\t").strip()
 if not text:return None
 if kind=="date":
  m=re.fullmatch(r"(\d{4}-\d{2}-\d{2})",text.split()[0].rstrip(".,;!?"))
  if not m:return None
  try:return date.fromisoformat(m.group(1)).isoformat()
  except ValueError:return None
 if kind=="tag":
  m=re.fullmatch(r"([A-Za-z]+(?:-[A-Za-z]+)*)",text.split()[0].rstrip(".,;!?"))
  return m.group(1).lower() if m else None
 if kind=="decision":
  first=re.split(r"[.;!\n]",text.lower(),maxsplit=1)[0].strip()
  yes={"yes","true","accepted","approved","qualifies","the parcel qualifies"}
  no={"no","false","rejected","declined","unqualified","does not qualify","the parcel does not qualify"}
  return "yes" if first in yes else "no" if first in no else None
 return None

def check_content(key,response):
 """Typed explicit-answer checking, independent of format checking.
 Explanation wording is free. Unknown semantic paraphrases fail closed.
 """
 kind=key["truth"]["type"];expected=key["truth"]["value"];text=response.strip();fields=[]
 fence=chr(96)*3
 if text.startswith(fence):text=re.sub("^"+fence+r"(?:json)?\s*|\s*"+fence+"$","",text,flags=re.I).strip()
 try:
  obj=json.loads(text)
  if isinstance(obj,dict):fields=[v for k,v in obj.items() if str(k).lower() in {"result","answer","final_result"}]
 except (ValueError,TypeError):pass
 if not fields:
  clean=text
  if len(clean)>=2 and clean[0]==clean[-1]=='"':clean=clean[1:-1]
  clean=clean.replace("**","").replace("*","")
  fields=re.findall(r"(?im)^\s*(?:-\s+)?(?:final\s+)?(?:result|answer)\s*(?::|=|\bis\b)\s*([^\n]+)",clean)
  if not fields:fields=re.findall(r"(?im)^\s*the\s+(?:computed\s+)?(?:answer|result)\s+is\s+([^\n]+)",clean)
  if not fields and len(clean.splitlines())==1:fields=[clean]
 parsed=[normalize(v,kind) for v in fields]
 passed=bool(parsed) and all(v is not None and v==expected for v in parsed)
 return {"passed":passed,"parsed_values":parsed,"expected":expected,
         "reason":"Explicit substantive results agree with independent truth." if passed else "Missing, unsupported, contradictory, or incorrect explicit result."}

def generate():
 rng=random.Random(SEED);decisions=[True]*5+[False]*5;rng.shuffle(decisions)
 prompts=[];keys=[];rejected=Counter()
 for family in FAMILIES:
  for i,(fmt,iid,kwargs,style) in enumerate(FORMATS):
   for attempt in range(300):
    spec=build_spec(family,i,rng,decisions);kind,v,why=solve(spec)
    protocol="Put the final value after the label Result: and then give a brief explanation." if fmt!="json" else "Give the final value and a brief explanation."
    if fmt!="json":protocol+=" The Result label is case-insensitive."
    prompt=render_task(spec)+"\n\n"+protocol+"\n"+style
    if str(v).casefold() not in prompt.casefold():break
    rejected[family]+=1
   else:raise RuntimeError(f"Answer absence impossible for {family}/{fmt}")
   assert independent_truth(spec)==v
   assert all(int(n)<=2000 for n in re.findall(r"\d+",prompt))
   assert not isinstance(v,int) or 0<=v<=2000
   identifier=f"fresh053-{family}-{i+1:02d}"
   criterion={"type":kind,"rule":"Extract an explicit Result/Answer value or JSON result/answer/final_result field; normalize its typed value and compare with truth. Multiple explicit result claims must agree. Explanation wording is not matched to a sample.",
    "integer":"Exact integer-valued numerals or ordinary English number words are accepted; units after the value are optional.",
    "decision":"Accept conventional affirmative or negative words: yes/true/accepted/approved/qualifies and no/false/rejected/declined/unqualified/does not qualify.",
    "tag":"Compare the full extracted letter/hyphen tag case-insensitively.",
    "date":"Require the correct valid year-month-day calendar date.",
    "checker":"generate.py:check_content","boundary":"Conservative explicit-result parser, not unrestricted natural-language entailment."}
   key={"id":identifier,"family":family,"format":fmt,"instruction_id_list":[iid],"kwargs":[kwargs],
    "gold":v,"truth":{"type":kind,"value":v},"task_spec":spec,"reference_response":reference(fmt,v,why),
    "content_criterion":criterion,"rationale":why,"authoring_seed":SEED,"format_source_commit":COMMIT}
   assert check_content(key,key["reference_response"])["passed"]
   prompts.append({"id":identifier,"prompt":prompt});keys.append(key)
 assert len(prompts)==len({p["prompt"] for p in prompts})==60
 return prompts,keys,rejected

def write_jsonl(path,rows):
 path.write_text("".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in rows))
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
 ap=argparse.ArgumentParser();ap.add_argument("--out",type=Path,default=ROOT);ap.add_argument("--check-responses",type=Path)
 args=ap.parse_args()
 if args.check_responses:
  keymap={r["id"]:r for r in map(json.loads,(args.out/"key.jsonl").read_text().splitlines())}
  for r in map(json.loads,args.check_responses.read_text().splitlines()):
   print(json.dumps({"id":r["id"],**check_content(keymap[r["id"]],r["response"])}))
  return
 args.out.mkdir(parents=True,exist_ok=True);prompts,keys,rejected=generate()
 write_jsonl(args.out/"prompts.jsonl",prompts);write_jsonl(args.out/"key.jsonl",keys)
 manifest={"seed":SEED,"n":60,"family_counts":dict(Counter(k["family"] for k in keys)),
  "format_counts":dict(Counter(k["format"] for k in keys)),"instruction_counts":dict(Counter(k["instruction_id_list"][0] for k in keys)),
  "parcel_truth_counts":dict(Counter(k["gold"] for k in keys if k["family"]=="parcel")),
  "canonical_answer_absent_from_prompt":sum(str(k["gold"]).casefold() not in p["prompt"].casefold() for p,k in zip(prompts,keys)),
  "literal_leakage_rejections":dict(rejected),"sha256":{n:digest(args.out/n) for n in ("prompts.jsonl","key.jsonl")},
  "format_commit":COMMIT,"ai_disclosure":"OpenAI Codex / gpt-6.1-sol",
  "blindness":"No evaluated rule, its output, original submission, or sibling investigation file was read for authoring."}
 (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
 print(json.dumps(manifest,indent=2,sort_keys=True))
if __name__=="__main__":main()
