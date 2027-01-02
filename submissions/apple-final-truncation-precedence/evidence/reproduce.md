# 复核命令

本附件不包含上游源文件。先将两个固定版本保存到临时目录，按 `source-lock.json` 校验 SHA-256，再执行见证脚本。

```sh
REPRO_ROOT=$(mktemp -d)
mkdir -p "$REPRO_ROOT"/apple-defect "$REPRO_ROOT"/apple-fix
curl -L --fail --silent --show-error \
  https://raw.githubusercontent.com/TimSchneider42/apple/50657e5ba4071bc2d8e8671740ac1661c83f9cc3/python/algorithm/base_algorithm.py \
  -o "$REPRO_ROOT"/apple-defect/base_algorithm.py
curl -L --fail --silent --show-error \
  https://raw.githubusercontent.com/TimSchneider42/apple/37e5d70abb3759e8bd9eba7381a733f89c5b4c97/python/algorithm/base_algorithm.py \
  -o "$REPRO_ROOT"/apple-fix/base_algorithm.py
sha256sum "$REPRO_ROOT"/apple-defect/base_algorithm.py "$REPRO_ROOT"/apple-fix/base_algorithm.py
PYTHONDONTWRITEBYTECODE=1 python3 -S evidence/witness.py \
  --upstream "$REPRO_ROOT"/apple-defect/base_algorithm.py \
  --fixed-upstream "$REPRO_ROOT"/apple-fix/base_algorithm.py \
  --output evidence/witness-output.json
```

预期哈希、提交、论文版本和页码见 [source-lock.json](source-lock.json) 与 [paper-page-checks.txt](paper-page-checks.txt)。
