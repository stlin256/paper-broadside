# HAMT 与 RxR 复跑说明

本目录只有复查材料。先用附件自查数字，再分别列出合成输入与真实验证的复现方法。命令均在本地执行，脚本不联网、不训练、不提交结果。不运行上游整份运行脚本，其中还含训练命令。

## 第一步，离线核验

使用未改动的 evidence 目录，以其父目录为工作目录。结果写在别处，避免混入附件。核验器会拒绝未列在清单里的普通文件。在 Python 3.12.3 上测试。

~~~sh
set -eu
umask 077
E="$PWD/evidence"
python3 -I "$E/verify.py"
python3 -I "$E/check.py" > rerun.tsv
diff -u "$E/cases.tsv" rerun.tsv
(cd "$E" && sha256sum -c SHA256SUMS.txt)
~~~

一组输入在同一尺度算一次。toy.csv 中 run 为 1、2、3，边长依次乘 1、0.75、0.6。case 顺序与 cases.tsv 相同。D、R、P、ne 是首尾最短距离、参考段长和、实走段长和、末点误差，单位为米。success 是末点误差严格小于 3。original 是原函数值，shortest 是只改第 346 行的值。分数范围 0 至 1，文中均分乘 100。核验器逐条验公式、边界和不等式，绝对误差通常为 10⁻¹⁰，升分或降分按差超过 10⁻⁸ 统计。

limits.csv 的 kind 为 1 时测普通类，为 2 时只测往返专用类，后者没有改写值，记 −1。第 1、2 项是 ABA 的原地不动和成功往返。第 3、4 项是千分之一尺度下 ABC 的直达和照走。第 5–9 项是往返时缺中点、报错中点、只到中点、报对并返回、末点误差恰等于 3 米。benchmark.csv 的 derived_official 是按 R2R 原类记录的距离算出的单项，official_mean 是原类实际返回的该尺度均值。fixture.csv 的 id 为合成序号，steps 为动作段数。

离线核验能发现数字与公式不符，不能从数字表重建真实地图或审计上游每个输入。摘要用于比对版本，不证明来源独立性。

## 第二步，复核公开的人类标注

Ku 等的 [RxR 固定说明](https://github.com/google-research-datasets/RxR/blob/d22df5940a0486a42b703cd445937210ce21e9f5/README.md#L121-L197)说明配对键、误差、成功与 SPL，[第 353–357 行](https://github.com/google-research-datasets/RxR/blob/d22df5940a0486a42b703cd445937210ce21e9f5/README.md#L353-L357)分列地图和标注权利。只需已见环境的 [guide](https://storage.googleapis.com/rxr-data/rxr_val_seen_guide.jsonl.gz) 和 [follower](https://storage.googleapis.com/rxr-data/rxr_val_seen_follower.jsonl.gz)，未见环境的 [guide](https://storage.googleapis.com/rxr-data/rxr_val_unseen_guide.jsonl.gz) 和 [follower](https://storage.googleapis.com/rxr-data/rxr_val_unseen_follower.jsonl.gz)。保持压缩文件原样，存到工作目录的 rxr 子目录。不要公开原始记录。

~~~sh
(cd rxr && sha256sum -c "$E/rxr.sha256")
python3 -I "$E/check.py" rxr
~~~

核对旧稿的逐点照走计数。这一步只读标注，不计算真实路网距离。按第六步复跑可得全部真人与模型的配对表。

## 第三步，原程序及外部对照

固定 [VLN-HAMT](https://github.com/cshizhe/VLN-HAMT/tree/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd) 和 [Matterport3DSimulator](https://github.com/peteanderson80/Matterport3DSimulator/tree/589d091b111333f9e9f9d6cfd021b2eb68435925)。下列命令假设源码分别在 VLN-HAMT 和 sim。用 Git 原始文件，注意 CRLF 换行。只做 HAMT 评分时，可不用模拟器，省略 --sim 会给未执行的模拟器导入提供空模块。下列实测包括已编译模块。

环境为 Linux、Python 3.12.3、NumPy 1.26.4、NetworkX 3.4.2、jsonlines 2.0.0、h5py 3.14.0。运行 benchmark.py 和预测还需 PyTorch。本次用 2.9.1 的 ROCm 7.2 发行包，Torch 构建 7e1940d4。模型还用 Transformers 4.46.3、tokenizers 0.20.3、sentencepiece 0.2.1、SciPy 1.17.1、Triton 3.5.1。

可在 sim-lib 放好与当前 Python 匹配的 MatterSim 模块。实测用 g++ 13.3.0、C++17、pybind11 2.13.6、OpenCV 4.6.0、GLM 0.9.9.8、GLEW 2.2.0、jsoncpp 1.9.5、OpenGL 及 OpenMP。依据 sim.sha256 中 5 个 C++ 源，逐个用 -O3 -DNDEBUG -fPIC -fopenmp 编译，添加 sim/include、pybind11、Python、OpenCV、jsoncpp 和 GLM 等头文件搜索目录。编译参数另用 -DGLEW_NO_GLU 和 -include opencv2/imgcodecs/legacy/constants_c.h 兼容头文件。链接共享模块时使用 jsoncpp、GLEW、GL、opencv_imgproc、opencv_imgcodecs、opencv_core 和 opencv_highgui。没有改源文件，不启用图像渲染。

下面是本轮 Linux 构建方式。需已安装上述库、OpenCV 开发头文件和 Python 开发头文件。把额外开发头文件放在 sdk/include，含 jsoncpp、GL 和 glm 子目录，或把 INC 指向相应的开发目录。库名随平台会不同。已有匹配模块可跳过编译。

~~~sh
INC="$PWD/sdk/include"
mkdir sim-lib
for f in sim/src/lib/MatterSim.cpp sim/src/lib/NavGraph.cpp sim/src/lib/Benchmark.cpp sim/src/lib/cbf.cpp sim/src/lib_python/MatterSimPython.cpp
do
  g++ -std=c++17 -O3 -DNDEBUG -DGLEW_NO_GLU -fPIC -fopenmp \
    -include opencv2/imgcodecs/legacy/constants_c.h -Isim/include \
    -I"$(pkg-config --variable=includedir opencv4)" -I"$INC" -I"$INC/jsoncpp" \
    $(python3 -m pybind11 --includes) -c "$f" -o "sim-lib/$(basename "$f").o"
done
g++ -O3 -shared -fPIC -fopenmp sim-lib/*.o -l:libjsoncpp.so.25 -l:libGLEW.so.2.2 \
  -lGL -lopencv_imgproc -lopencv_imgcodecs -lopencv_core -lopencv_highgui \
  -o "sim-lib/MatterSim$(python3-config --extension-suffix)"
~~~

~~~sh
H=VLN-HAMT/finetune_src
(cd "$H" && sha256sum -c "$E/hamt.sha256")
(cd sim && sha256sum -c "$E/sim.sha256")
python3 -IB "$E/replay.py" "$H" output --sim sim-lib
cmp "$E/toy.csv" output/toy.csv
cmp "$E/limits.csv" output/limits.csv
python3 -IB "$E/benchmark.py" sim sim-lib base.csv
cmp "$E/benchmark.csv" base.csv
~~~

在临时目录生成图和走法。replay.py 使用真实的加载器与原类评分接口，跳过预测环境构造，另在内存中仅替换一行。benchmark.py 运行 R2R 原类的初始化及 score，分别给每条合成参考配三个相同的预测以满足三个编号的格式。两套评测器在不同进程中导入，避免同名模块相互覆盖。

## 第四步，检查点技术试跑

取 [HAMT 安装说明](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/README.md#L10-L33)公开目录中 RxR/trained_models/vitbase.clip-finetune/best_val_unseen，放在 data 下。文件大小 1839194282 字节。另取 [XLM-R 配置](https://huggingface.co/FacebookAI/xlm-roberta-base/blob/e73636d4f797dec63c3081bb6ed5c7b0bb3f2089/config.json)，放在 config/xlm-roberta-base/config.json。检查点、模型配置和调用的上游文件都先验 SHA-256。只用可信的本地目录。限制反序列化，禁用远程模型下载，检查加载后的所有模型张量。初始化时有类型和新权重提示，加载时提示分布式前缀差异，逐个比较最终张量均通过。

~~~sh
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0
export HIP_VISIBLE_DEVICES=0
python3 -IB "$E/predict.py" "$H" data sim-lib config load --split seen --load-only
python3 -IB "$E/fixture.py" draw "$H" sample --local data
python3 -IB "$E/predict.py" "$H" sample sim-lib config demo --split seen
python3 -IB "$E/fixture.py" score "$H" sample --sim sim-lib --pred demo --out derived.csv
cmp "$E/fixture.csv" derived.csv
~~~

sample 必须是新目录，其中的本地软链接指向已有权重。脚本读取 data_utils.py 第 149 行用于角度初始化的两个键，只用于满足原程序接口。四个位置、边和每点 36×512 个随机数全部由脚本产生。输入标记也为人工构造。日志出现 val_seen 仅因上游文件名规则。本机两次合成预测的 SHA-256 均为 aa5cd7f644fef93c138b7ad67f27cddca38ff268604a0c300831e322596e04a1。设备和浮点实现变化可能改变贪心动作，不能以此摘要要求跨设备完全一致。

predict.py 从原脚本解析推理选项，只构造指定划分，直接调原模型、加载、测试和结果接口。跳过整套入口里的训练集、测试集、分布式汇集和分词器初始化。RxR 读取已编码输入。NumPy 缺少旧名 bool 时用 bool_ 兼容，不改上游文件。此环境不同于论文时代的软件栈。

## 第五步，准备实图验证

本次只使用获准的公开路网、路线、编码标注及预提取特征。遵守 [Matterport3D 学术使用协议](https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf)和[模拟器第 317–319 行的权利说明](https://github.com/peteanderson80/Matterport3DSimulator/blob/589d091b111333f9e9f9d6cfd021b2eb68435925/README.md#L317-L319)。若没有相应权限，可跳过需要受限输入的环节。不要公开本地输入、中间文件或轨迹。无需原始扫描。

1. 将 [589d091 的路网目录](https://github.com/peteanderson80/Matterport3DSimulator/tree/589d091b111333f9e9f9d6cfd021b2eb68435925/connectivity)放在 data/R2R/connectivity。包括 scans.txt 与 90 份地图。maps.txt 只列索引和文件哈希，地图按索引中的名字升序用 001 至 090 代替。另对照 HAMT 下载目录中 R2R 的 connectivity 压缩包，索引和 90 份地图分别逐字节一致。压缩文件本身的 SHA-256 为 1dc87275676d2b4289d798e2cfa3c2ee17a45b54ce4ad06a968d00c4fae7de52。
2. [HAMT 的数据目录入口](https://github.com/cshizhe/VLN-HAMT/blob/c8b9ee12125f9fe36c51d2ab928fde38f7d846bd/README.md#L28)内，选 R2R/features 下的 pth_vit_base_patch32_224_clip.hdf5 和 RxR/annotations 下已见与未见两个 rxr_val_…_guide_enc_xlmr.jsonl。放在 data 下，保持上述结构。名字与 SHA-256 见 inputs.txt。另保留第二步的 rxr 文件夹、第四步的检查点和模型配置。
3. 按指令编号配对，逐个检查编码版与公开 guide 的路线号、场景、路径、朝向、指令、语言、划分，以及真人起点、节点和特征覆盖。预提取文件含 10567 个位置，各有 36×512 个有限双精度数。实际推理用到 58、11 个场景。原程序只保留前 250 个输入标记，分别有 332、529 条超过这个长度。脚本不重新分词。

~~~sh
python3 -I "$E/graphs.py" data/R2R/connectivity > maps.txt
cmp "$E/maps.txt" maps.txt
sha256sum -c "$E/inputs.txt"
python3 -IB "$E/inputs.py" data rxr
~~~

## 第六步，推理、双评分及交叉检查

本轮为单卡 AMD Radeon 8060S，gfx1151，ROCm 7.2，使用 PyTorch 的兼容设备接口。在新的输出目录运行。建议先在两组各用编号最小的 8 条检查输入，在下列 predict、entry、replay、official、trace 和 tables 命令末尾都加 --limit 8，另选所有输出目录名。这样写出的数字表只包含小样本，不会生成论文差距表，也不要与全量文件摘要或行数比较。本轮未按试跑结果选择主样本。

~~~sh
for split in seen unseen
do
  python3 -IBu "$E/predict.py" "$H" data sim-lib config predictions --split "$split"
done
python3 -IBu "$E/entry.py" "$H" data sim-lib config native
python3 -IBu "$E/replay.py" "$H" scored --sim sim-lib \
  --graphs data/R2R/connectivity --rxr rxr --pred predictions --anno data/RxR/annotations
python3 -IBu "$E/official.py" sim sim-lib data/R2R/connectivity rxr scored checked --pred predictions
python3 -I "$E/trace.py" data/R2R/connectivity rxr predictions scored
python3 -I "$E/tables.py" scored checked predictions ready --second native/preds
for f in ready/*
do
  cmp "$f" "$E/$(basename "$f")"
done
~~~

- predict.py 逐个划分运行。entry.py 另建验证环境，直接调用未改动的 r2r.main.valid。后者按原程序保存日志、计算指标并写出预测，使用 tensorboardX 2.6.4。两路都用原模型、原环境、相同输入和参数，仅运行验证，不启动训练、测试服务器、分词或多卡进程。两路可分别执行。本机在主程序运行中启动了对照。
- 两次运行分别使用独立输出目录。上游会跳过已有预测的划分。两个预测文件的摘要见 predictions.sha256，文件名相对于 predictions。--second 要求两个入口的逐字节输出相同。换设备、软件或排序后可能不同。遇到不一致，应去掉 --second，按每个预测目录分别跑一遍评分、外部核对和制表，另记差异。不要覆盖原预测。
- 本次两路都在首次跑完已见划分后中断，未见划分都完整重跑。原验证入口有一次从头重试在已见划分中断，轻量入口在未见划分也有一次重试中断。没有使用这两次的输出。轻量入口最后重跑未见时加 --progress 每分钟只打印已完成条数，不改批次或模型。为避免丢掉初次原入口已完整写出的结果，给外层调用脚本加了可选恢复参数。第六步的默认命令可直接从头跑。若要按本次方式复现恢复，先保存前次原验证入口的 submit_val_seen.json 和当时的 SHA-256，在新目录运行 entry.py 时追加 --resume-seen earlier/preds/submit_val_seen.json --seen-sha256 "$seen_digest"，其中 seen_digest 是前次记录的 64 位十六进制摘要。程序核对摘要、条数、完整编号集合后才会复制整份文件，原 main.valid 会自动跳过它。不要拿 predict.py 结果填这一项，否则两个入口的比较失去意义。没有在两个入口间共享预测，也未拼接中断批次。
- replay.py 在同图同轨迹上先调原版，再调只换第 346 行的版本。除 SPL 外还逐条比对所有原函数返回的指标。计算模型、真人和直接照走三种结果。另存的 graphs.sha256 记录实际使用的图名，只供本地核对。
- official.py 将每条 RxR 记录适配成 R2R 的三个槽，三个槽填同一条轨迹。检查三个槽返回的原始距离相等，按原类返回的距离复算单项、按原类实际返回的均值对照。归并后每条指令只计一次。这是 R2R 公开评测器的交叉检查，未向 RxR 提交。
- trace.py 单用标准库，从地图和轨迹另算各项。改用逐条直接边长求和、堆实现的最短路和滚动数组算动态时间规整，逐条对照距离、步数、起终点、成功与否、两种 SPL、nDTW 和 SDTW。允许 10⁻⁹ 的绝对误差。这是不同程序检查相同数据，不能当成外部独立复现。
- tables.py 只输出数字表和摘要。在其他系统上，末位浮点或 JSON 序列化不同就会导致 cmp 失败。应结合指令号核对轨迹和各项数值，不以文件相等作为跨设备的必要条件。

## 第七步，怎样读表

每个验证集按指令编号升序，每 1600 条拆一份。seen 有 6 份、unseen 有 9 份，最后一份保留余数。每个记录包含以下几组字段。

- split 为 1 已见、2 未见。id 为公开 instruction_id，group 是划分内按场景及路线号排序的组号。language 的 1 至 4 依次表示 en-IN、en-US、hi-IN、te-IN。ref_steps、steps 是参考与预测的段数。same 表示两个节点序列逐点相同。其余 D、R、P、ne、success、original、shortest 见第一步。ndtw、sdtw 是原版返回的 0 至 1 分数。
- h_ 代表真人在本次图上重新计分。stored_ne、stored_sr、stored_spl 是对应真人记录的存档数值。guide_original 和 guide_shortest 分别是直接照走参考的两种分数。r2r_model、r2r_human、r2r_guide 是从 R2R 原类的实测距离复算的逐项分数。三类数据按同一编号并排，不合并平均。
- summary.csv 中 subset 为 0 时按全体指令等权。1 至 4 限定到对应语言类别，5 为同一条路线先平均、再在路线间等权。n 和 groups 始终是指令与路线数。changed 始终是差超过 10⁻⁸ 的指令数，含路线等权行。success、old、new、delta、ndtw、sdtw 都以 1 为满分，delta 取原版减单行改版，正文用百分制。
- official.csv 的 source 依次为 1 真人、2 直接照走、3 模型。sr 和 spl 是 R2R 原类返回的均值。
- 以单例满分 1 为单位，差的绝对值不超过 10⁻⁸ 视作相同。原始浮点数仍保留。verify.py 另列改版略高的实际条数、最大反向差、按 10⁻¹² 和 10⁻⁵ 重算的结果，并核对模型逐点照走这一组。这是两组完整预测产生后追加的检查。
- gaps.csv 是看过已见验证输出后增加的条件检查。scheme 为 1 原版、2 单行改版。pub_ 开头四项取自表 4，actual_gap 是本轮成功率减 SPL。ceiling 是原表两列各允许 ±0.05 后的差值上限。按每条记录的成功标志减 SPL 从大到小排序。将前若干项置零，首次不超过上限所需的条数记为 minimum。before 和 after 是少消去一条和恰好消去这么多条后的剩余均分差。本表单位为百分制分值，n 和 minimum 按条计。只检验两列的必要条件，不能恢复原始预测。

## 来源与公开范围

sources.sha256 以工作目录为起点。papers/hamt.pdf 和 papers/supp.pdf 分别为 NeurIPS 正文及补充，papers/contrast-delan.pdf 是 DELAN 的 ACL 版。数字文件名对应 arXiv 编号。MP_TOS.pdf 为使用协议。RxR 文件夹指固定快照的说明和许可。hamt.sha256 相对 finetune_src，sim.sha256 相对模拟器根目录，rxr.sha256 相对四个原始压缩文件的目录。SHA256SUMS.txt 覆盖除自身以外全部附件。

自写代码与文档采用 MITNC-1.0，原创数据采用 CC BY 4.0。由 Ku 等 [RxR 标注](https://github.com/google-research-datasets/RxR/tree/d22df5940a0486a42b703cd445937210ce21e9f5)配对、重排并计算的真人对照保留[原标注许可](https://creativecommons.org/licenses/by/4.0/)。第三方资料和受原协议约束的衍生信息保留原权利和限制。使用或分享相关研究结果请附上 [Matterport3D 学术使用协议](https://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf)。不分发场景、原始指令、地图、节点名称与序列、特征、图像、模型权重或第三方源码。
