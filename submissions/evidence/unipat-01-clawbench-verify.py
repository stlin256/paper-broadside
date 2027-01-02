#!/usr/bin/env python3
"""Reproducible arithmetic verification for ClawBench Table 2 (GPT-5.4, N=153).

Primary source: EMNLP 2026 Findings (https://aclanthology.org/2026.findings-emnlp.447/)
Summary archive: https://bigbenchera.linklyai.page/#p01
"""

N = 153
AGREE_RATE = 0.8497
HUMAN_PASS_RATE = 0.0850
JUDGE_PASS_RATE = 0.0654

agree = round(AGREE_RATE * N)
disagree = N - agree
human_pass = round(HUMAN_PASS_RATE * N)
judge_pass = round(JUDGE_PASS_RATE * N)

# Contingency table constraints:
# TP + TN = agree (130), FP + FN = disagree (23)
# TP + FN = human_pass (13), TP + FP = judge_pass (10)
# Adding the last two gives 2*TP + (FP + FN) = human_pass + judge_pass
tp_double = human_pass + judge_pass - disagree
assert tp_double % 2 == 0
tp = tp_double // 2
fp = judge_pass - tp
fn = human_pass - tp
tn = agree - tp

p_o = agree / N
p_e = (human_pass / N) * (judge_pass / N) + ((N - human_pass) / N) * ((N - judge_pass) / N)
kappa = (p_o - p_e) / (1.0 - p_e)
all_fail_agreement = (N - human_pass) / N

assert (agree, disagree, human_pass, judge_pass) == (130, 23, 13, 10)
assert (tp, fp, fn, tn) == (0, 10, 13, 130)
assert round(kappa, 4) == -0.0798
assert round(all_fail_agreement * 100, 2) == 91.50

print(f"N={N}, agree={agree} ({agree/N:.4%}), disagree={disagree}")
print(f"human_pass={human_pass} ({human_pass/N:.4%}), judge_pass={judge_pass} ({judge_pass/N:.4%})")
print(f"Unique solution: TP={tp}, FP={fp}, FN={fn}, TN={tn}, F1=0.00%, Cohen's kappa={kappa:.4f}")
print(f"Always-fail baseline agreement: {N - human_pass}/{N} = {all_fail_agreement:.2%}")
