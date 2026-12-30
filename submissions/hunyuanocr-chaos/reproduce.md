# 复算环境与附件

- [当前版压缩包](https://media.githubusercontent.com/media/Tencent-Hunyuan/HunyuanOCR/1ef4179e53cf860f7e6fd8276a292e5d05b3e927/benchmarks/CHAOS-Bench/CHAOS-Bench.zip) 另存为 current.zip。[首发压缩包](https://raw.githubusercontent.com/Tencent-Hunyuan/HunyuanOCR/85e8e15f8852a43abf5746b8447882f19d0f3d04/benchmarks/CHAOS-Bench/CHAOS-Bench.zip) 另存为 original.zip。脚本会校验 SHA-256。
- Python 3.12.14、[Tesseract 5.5.0](https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.0)、Leptonica 1.84.1。[英语语言包](https://github.com/tesseract-ocr/tessdata_fast/blob/4.1.0/eng.traineddata) SHA-256 为 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`。安装后应可直接执行 `tesseract stdin stdout -l eng`。每个进程限制一个 OpenMP 线程，保留默认页面切分与词典。不使用 GPU。
- 在本目录执行以下命令。首行从 PNG 重新识别，第二行可选，需 Pillow（本次为 13.0.0）。

```sh
python3 evidence/check.py current.zip --jobs 4
python3 evidence/versions.py original.zip current.zip
```

本次先以相同的命令和参数逐页运行 Tesseract，再用 check.py 的 --cached 选项读取本地识别文本，避免重复推理。脚本默认不读缓存。输出包含按页序拼接各页二进制 SHA-256 后计算的总摘要，可用于比对环境差异。两份压缩包比较解码后的 RGB，忽略透明度和元数据，不能确认论文内部输入。

[计分脚本](evidence/check.py) · [汇总输出](evidence/results.txt) · [版本对照脚本](evidence/versions.py) · [版本对照输出](evidence/versions.txt)

仅附原创脚本、说明及汇总统计，按仓库许可提供。图像、逐页文本、标注和模型均不再分发。OpenAI Codex（GPT-6）完成来源核对、独立基线运行、脚本编写、计分和中文拟稿。提交人的阅读范围、利益关系及授权声明见[正文](README.md)末尾。
