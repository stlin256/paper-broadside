"""Recheck GraphOracle arXiv v2 Table 17: GraphOracle+ vs GraphOracle."""
base = [.498,.323,.684, .499,.366,.748, .475,.325,.752,
        .268,.175,.448, .232,.167,.378, .299,.187,.531,
        .192,.135,.380]
plus = [.573,.371,.787, .574,.421,.860, .546,.374,.865,
        .308,.201,.515, .267,.192,.435, .344,.215,.611,
        .221,.155,.437]
tasks = ["Protein->BP","Protein->MF","Protein->CC","Drug->Disease",
         "Protein->Drug","Disease->Protein","Drug-not->Disease"]
metrics = ["MRR","H@1","H@10"]
max_diff = 0.0
for i, (b, p) in enumerate(zip(base, plus)):
    scaled = round(b * 1.15 + 1e-12, 3)
    diff = abs(b * 1.15 - p)
    max_diff = max(max_diff, diff)
    print(tasks[i//3], metrics[i%3], f"base={b:.3f}",
          f"x1.15={b*1.15:.5f}", f"rounded={scaled:.3f}",
          f"table_plus={p:.3f}", f"match={scaled==p}")
print(f"pairs={len(base)} rounded_matches={sum(round(b*1.15+1e-12,3)==p for b,p in zip(base,plus))}")
print(f"max_abs_diff_before_rounding={max_diff:.5f}")
# Normal control: a non-1.15 factor does not reproduce the row.
print("control_x1.10_matches=", sum(round(b*1.10+1e-12,3)==p for b,p in zip(base,plus)))
