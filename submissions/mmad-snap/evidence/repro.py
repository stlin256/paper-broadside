from difflib import get_close_matches, SequenceMatcher
for opts in [["Yes.","No."],["No.","Yes."]]:
    for r in ["banana","No","The object is a nail."]:
        print(opts, r, get_close_matches(r,opts,n=1,cutoff=0.0), [round(SequenceMatcher(None,r,o).ratio(),3) for o in opts])
