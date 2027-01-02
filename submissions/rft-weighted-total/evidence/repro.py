# Table 2 (Qwen2.5-7B, train w/ U) vs Table 5 test counts, PMLR 306 xi26b.
cases = [
    ("TextCraft", 57, 95.2, 43, 52.3, 80.9),
    ("AlfWorld", 55, 97.7, 145, 97.2, 92.0),
    ("BabyAI", 52, 95.6, 38, 74.5, 88.8),
    ("control AlfWorld train-w/Uhard", 55, 97.5, 145, 94.6, 95.4),
]
for name, ne, easy, nh, hard, total in cases:
    weighted = (ne * easy + nh * hard) / (ne + nh)
    print(f"{name}: weighted={weighted:.2f} table_all={total:.1f} diff={total-weighted:+.2f}")
