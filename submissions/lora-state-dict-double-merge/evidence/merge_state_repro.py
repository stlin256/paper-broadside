import numpy as np

# Independent arithmetic check of the exact equations in microsoft/LoRA's
# loralib.layers.Linear for fan_in_fan_out=False and scaling=1.
W0 = np.array([[1., 0.], [0., 1.]])
A = np.array([[1., 2.]])          # r x in_features
B = np.array([[3.], [4.]])        # out_features x r
x = np.array([1., 1.])

def unmerged_forward(W, A, B, x):
    return W @ x + B @ A @ x

delta = B @ A
before = unmerged_forward(W0, A, B, x)

# Normal control: a full state saved before eval contains W0, A and B.
normal_reload = unmerged_forward(W0.copy(), A, B, x)

# eval() mutates weight to W0 + BA and marks the module merged. A normal
# torch state_dict contains the mutated weight, while `merged` is not a tensor.
merged_weight = W0 + delta
after_eval = merged_weight @ x

# A fresh layer starts with merged=False. Loading that full state into train
# mode loads merged_weight, A and B, so the unmerged forward adds BA again.
reloaded_after_eval = unmerged_forward(merged_weight, A, B, x)

# README's recommended safe path: load the original base W0, then LoRA-only A/B.
safe_lora_only_reload = unmerged_forward(W0.copy(), A, B, x)

print('delta=')
print(delta)
print('normal_unmerged=', before.tolist())
print('normal_full_state_reload=', normal_reload.tolist())
print('after_eval=', after_eval.tolist())
print('full_state_saved_after_eval_then_train_reload=', reloaded_after_eval.tolist())
print('safe_lora_only_reload=', safe_lora_only_reload.tolist())
print('expected_double_merge=', (W0 @ x + 2 * delta @ x).tolist())
assert np.allclose(before, normal_reload)
assert np.allclose(before, after_eval)
assert np.allclose(before, safe_lora_only_reload)
assert np.allclose(reloaded_after_eval, W0 @ x + 2 * delta @ x)
assert not np.allclose(reloaded_after_eval, before)
print('PASS: the documented pre-eval control and LoRA-only path preserve output; post-eval full-state reload doubles BA.')
