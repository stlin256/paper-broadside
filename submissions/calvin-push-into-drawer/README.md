# CALVIN：`Tasks.push_object_into` 以整数 `robot_uid` 检索二元组接触集合，致 `push_into_drawer` 末帧机械臂脱手约束恒为 `True`

## 论文、代码版本与原文位置

Oier Mees, Lukas Hermann, Erick Rosete-Beas, Wolfram Burgard, *CALVIN: A Benchmark for Language-Conditioned Policy Learning for Long-Horizon Robot Manipulation Tasks*。

- 期刊版：*IEEE Robotics and Automation Letters (RA-L)*, Vol. 7, No. 3, pp. 7327–7334, July 2022，DOI：[10.1109/LRA.2022.3180108](https://doi.org/10.1109/LRA.2022.3180108)。
- 预印本：[arXiv:2112.03227v4](https://arxiv.org/abs/2112.03227v4)（2022-07-13），第 3 页 §III-A.2（自动任务完成检测）、第 4 页 §III-B.2（基于环境状态的程序化语言标注）、第 5 页 §III-C.2 与 Fig. 6（34 项任务成功判据及 LH-MTLC 1,000 条 5 步链评测协议）。
- 官方主仓库：[mees/calvin](https://github.com/mees/calvin/tree/fa03f01f19c65920e18cf37398a9ce859274af76)（`main` 提交 `fa03f01f19c65920e18cf37398a9ce859274af76`），其子模块 `calvin_env` 固定于提交 `1431a46bd36bde5903fb6345e68b5ccc30def666`。
- 官方环境仓库：[mees/calvin_env](https://github.com/mees/calvin_env/tree/797142c588c21e76717268b7b430958dbd13bf48)（`main` 提交 `797142c588c21e76717268b7b430958dbd13bf48`）。核对确认 `calvin_env/envs/tasks.py` 在子模块固定提交 `1431a46b` 与 `main` 最新提交 `797142c5` 上文件内容完全相同（Git blob SHA `c2d5d66c7665e6790ea500645d1c1de3af2876c7`），且 `push_object_into` 自[首次提交 `2312e993`](https://github.com/mees/calvin_env/blob/2312e99354913675a35cba284b2eae0eb729502c/calvin_env/envs/tasks.py#L198-L224)（2021-11-02）起未作修改。

## 观察到的代码缺陷

在官方任务配置 [`new_playtable_tasks.yaml#L51`](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/conf/callbacks/rollout/tasks/new_playtable_tasks.yaml#L51) 中，34 项任务之一的 `push_into_drawer`（验证指令 [`new_playtable_validation.yaml#L39`](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/conf/annotations/new_playtable_validation.yaml#L39)：`"slide the block that it falls into the drawer"`）绑定为：

```yaml
push_into_drawer: [push_object_into, ['block_red', 'block_blue', 'block_pink'], 'table', 'base_link', 'table', 'drawer_link']
```

其对应判定函数为 [`calvin_env/envs/tasks.py#L201-L226`](https://github.com/mees/calvin_env/blob/797142c588c21e76717268b7b430958dbd13bf48/calvin_env/envs/tasks.py#L201-L226)：

```python
    @staticmethod
    def push_object_into(obj_name, src_body, src_link, dest_body, dest_link, start_info=None, end_info=None):
        """
        obj_name is either a list of object names or a string
        Returns True if the object / any of the objects changes contact from src_body to dest_body.
        The robot may neither touch the object at start nor end.
        """
        ...
        robot_uid = start_info["robot_info"]["uid"]

        src_uid = start_info["scene_info"]["fixed_objects"][src_body]["uid"]
        src_link_id = start_info["scene_info"]["fixed_objects"][src_body]["links"][src_link]
        dest_uid = end_info["scene_info"]["fixed_objects"][dest_body]["uid"]
        dest_link_id = end_info["scene_info"]["fixed_objects"][dest_body]["links"][dest_link]

        start_contacts = set((c[2], c[4]) for c in start_info["scene_info"]["movable_objects"][obj_name]["contacts"])
        end_contacts = set((c[2], c[4]) for c in end_info["scene_info"]["movable_objects"][obj_name]["contacts"])
        return (
            robot_uid not in start_contacts | end_contacts
            and len(start_contacts) == 1
            and (src_uid, src_link_id) in start_contacts
            and (dest_uid, dest_link_id) in end_contacts
        )
```

该实现存在明确的 Python 类型错配：

1. `robot_uid` 来自 [`robot.py#L209`](https://github.com/mees/calvin_env/blob/797142c588c21e76717268b7b430958dbd13bf48/calvin_env/robot/robot.py#L209) 的 `self.robot_uid`，是 PyBullet `loadURDF` 返回的整数（`int`）。
2. `contacts` 来自 [`movable_object.py#L85`](https://github.com/mees/calvin_env/blob/797142c588c21e76717268b7b430958dbd13bf48/calvin_env/scene/objects/movable_object.py#L85) 的 `p.getContactPoints(bodyA=self.uid, ...)`，因此第 219–220 行构造的 `start_contacts` 与 `end_contacts` 均为二元组 `(bodyUniqueIdB, linkIndexB)` 的集合（`set[tuple[int, int]]`）。
3. 第 222 行 `robot_uid not in start_contacts | end_contacts` 在二元组集合中检索整数，**在所有可能输入下恒为 `True`**，使文档注释第 205 行声明的 *"The robot may neither touch the object at start nor end."* 失效。

同一文件内相邻函数均正确提取了 `c[2]` 再与 `robot_uid` 比较，可佐证此处属编码疏漏而非有意放宽：

- [`Tasks.push_object`（L103–L104）](https://github.com/mees/calvin_env/blob/797142c588c21e76717268b7b430958dbd13bf48/calvin_env/envs/tasks.py#L101-L105)：构造 `(c[2], c[4])` 时显式以 `if c[2] != robot_uid` 过滤机械臂接触。
- [`Tasks.place_object`（L167、L172–L173）](https://github.com/mees/calvin_env/blob/797142c588c21e76717268b7b430958dbd13bf48/calvin_env/envs/tasks.py#L158-L198)：构造 `robot_contacts_end = set(c[2] for c in ...)` 并显式检查 `if obj_uid in robot_contacts_end: return False`，要求夹爪在末帧脱手。

### 起始帧被偶然兜底，末帧完全无防护

- **起始帧**：第 223–224 行同时要求 `len(start_contacts) == 1 and (src_uid, src_link_id) in start_contacts`。因 `src_uid`（桌面）不等于 `robot_uid`，若机械臂在起始帧触碰方块，`start_contacts` 至少包含 2 个元素，会被 `len(start_contacts) == 1` 拦截，从而掩盖了第 222 行的恒真缺陷。
- **末帧**：除恒为 `True` 的第 222 行外，仅检查 `(dest_uid, dest_link_id) in end_contacts`（第 225 行），既未检查机械臂脱手，也未限制 `len(end_contacts) == 1`。因此在单步评测（[`evaluate_policy_singlestep.py#L53-L57`](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy_singlestep.py#L53-L57)）与长时程评测（[`evaluate_policy.py#L172-L176`](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/evaluate_policy.py#L172-L176)）中，只要任一仿真步方块接触到 `drawer_link` 的任意几何体，即立即判成功并提前结束当前子任务：
  1. 机械臂仍抓持或按压方块接触抽屉底/壁（未松手）即可判成功，与 [`multistep_sequences.py#L227-L258`](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/multistep_sequences.py#L227-L258) 中 `push_into_drawer` 预设的后置状态 `{"<block>": "drawer", "grasped": 0}` 不一致。
  2. 机械臂抓起方块在**抽屉外部**悬空碰触 `drawer_link` 前面板/把手（方块从未进入抽屉内部），同样立即判成功。

## 真实 PyBullet 场景复现

在本地（PyBullet 3.2.7）加载官方 `mees/calvin_env`（提交 `797142c5`）的场景 D 资源（`panda_longer_finger.urdf`、`calvin_table_D.urdf`、`block_red_middle.urdf`，`globalScaling=0.8`，抽屉拉开至标准初始状态 `base__drawer=0.22`），直接调用未修改的 `Tasks.push_object_into` 并对比修复表达式 `robot_uid not in {b for b, _ in start_contacts | end_contacts}`。复现脚本见 [`evidence/verify_push_object_into.py`](evidence/verify_push_object_into.py)，完整输出见 [`evidence/verification_output.txt`](evidence/verification_output.txt)。

本测试中 PyBullet 分配的实体与连杆编号为：`robot_uid = 0`（`int`）、`table_uid = 1`（`base_link = -1`，`drawer_link = 3`，抽屉 AABB 的 $y \in [-0.4852, -0.1551]$）、`block_uid = 2`。

| 对照场景 | `start_contacts` | `end_contacts` | `robot_uid` 实际接触 | 漏洞表达式 `robot_uid not in sc \| ec` | 官方 `push_object_into` | 修复后判定 |
|---|---|---|---|---|---|---|
| A. 正常落入抽屉内且机械臂远离 | `{(1, -1)}` | `{(1, 3)}` | 否 | `True` | **`True`** | **`True`** |
| B. 机械臂夹爪抓持方块压在抽屉底面 | `{(1, -1)}` | `{(0, 12), (1, 3), (0, 10)}` | **是（末帧双指尖）** | **`True`** | **`True`** | **`False`** |
| C. 机械臂夹持方块于抽屉外侧（$y=-0.5016$）碰触前把手 | `{(1, -1)}` | `{(1, 3), (0, 10)}` | **是（末帧指尖）** | **`True`** | **`True`** | **`False`** |
| D. 起始帧机械臂触碰桌面方块、末帧洁净入屉 | `{(0, 12), (1, -1), (0, 10)}` | `{(1, 3)}` | **是（起始帧双指尖）** | **`True`** | **`False`**（仅被 `len(sc)==1` 拦截） | **`False`** |

## 官方 1,000 条 LH-MTLC 评测链覆盖范围

使用 [`evidence/count_lh_mtlc_chains.py`](evidence/count_lh_mtlc_chains.py) 调用官方 [`multistep_sequences.get_sequences(1000)`](https://github.com/mees/calvin/blob/fa03f01f19c65920e18cf37398a9ce859274af76/calvin_models/calvin_agent/evaluation/multistep_sequences.py#L351-L375)（固定 `seed=0`，192 个初始状态），并在 NumPy 1.24.4（Python 3.10）与 NumPy 2.6.0（Python 3.14）上双版本复算，结果完全一致：

- 含 `push_into_drawer` 的 5 步评测链：**138 / 1,000**（13.8%）。
- 按链内第 1–5 步分布：第 1 步 15 条、第 2 步 26 条、第 3 步 34 条、第 4 步 38 条、第 5 步 25 条。
- 位于第 1–4 步且**存在后续子任务**的链：**113 / 138**；其中 37 条在后续步包含 `lift_*_block_drawer`（从抽屉取出方块），12 条紧接的下一步即为 `close_drawer`（关闭抽屉）。

若策略在执行 `push_into_drawer` 时因夹持或推抵触碰抽屉而提前触发成功并切入下一步，机械臂仍处于接触/夹持方块状态（或方块尚未稳妥落入抽屉），会直接影响后续子任务的真实初始物理状态。

## 复现命令

```bash
# 1. 零依赖纯逻辑复现（按 PyBullet getContactPoints 返回结构）
python3 evidence/verify_push_object_into.py --synthetic

# 2. 真实 PyBullet 场景 D 复现（需克隆官方 mees/calvin_env，提交 797142c5 或 1431a46b）
git clone --depth 1 https://github.com/mees/calvin_env.git /tmp/calvin_env
python3 evidence/verify_push_object_into.py --calvin-env /tmp/calvin_env

# 3. 复算官方 1,000 条 LH-MTLC 链中 push_into_drawer 分布（需克隆 mees/calvin）
git clone --depth 1 https://github.com/mees/calvin.git /tmp/calvin
python3 evidence/count_lh_mtlc_chains.py --calvin-repo /tmp/calvin
```

## 证据边界、替代解释与未验证项

1. **论文文字 vs. 代码规范**：论文 Fig. 6（第 5 页）对 `Push into drawer` 的文字描述为 *"The object has to be pushed into the drawer. It has to touch the table surface in the first frame."*，未在论文正文中明文写出末帧禁止接触夹爪（与同表 `Stack blocks` 明确写明末帧不得接触夹爪不同）。但官方 `tasks.py` 第 205 行文档注释、第 222 行尝试编写的判断语句，以及 `multistep_sequences.py` 的 `grasped: 0` 后置条件均表明末帧脱手属于原设计意图，且第 222 行在语法与类型层面确为恒真缺陷。
2. **未重跑已发表策略分数**：本次未下载完整 CALVIN 离线数据集，也未重跑原论文 Fig. 8 的 MCIL 基线或后续榜上 VLA 策略的 1,000 链 rollout，因此无法量化该漏洞在具体模型排行榜分数上的数值偏移。若某策略原本即通过轻推让方块脱离夹爪后落入抽屉，该漏洞不会引入额外假阳性；仅在策略仍接触/抓持方块触及 `drawer_link`（含外侧把手/壁面）时才会提前判成功或改变后续子任务的衔接状态。
3. **离线数据自动标注**：论文 §III-B.2（第 4 页）说明数据集语言片段通过环境状态程序化标注；`Tasks.get_task_info` 复用同一套 `Tasks` 判定器，但本次未核查完整公开数据集中有多少条 `push_into_drawer` 标注片段在末帧存在机械臂接触。
4. **查重情况**：已检索 `stlin256/paper-broadside` 现有 `data/cases/`、`submissions/` 及全部已合入/未合入 PR，未发现针对 CALVIN 的已有记录；另检索 `mees/calvin` 与 `mees/calvin_env` 的 GitHub Issues，未见针对 `push_object_into` 类型错配的已有报告（注：`mees/calvin#113` 讨论的是 `rotate` 与 `push` 任务更新后与旧数据集标签不一致，未涉及 `push_object_into`）。

## 附件清单与许可

| 文件 | 来源 | 用途 | 许可与公开范围 |
|---|---|---|---|
| [`evidence/verify_push_object_into.py`](evidence/verify_push_object_into.py) | 本次原创编写 | 复现 `Tasks.push_object_into` 类型错配（支持无依赖逻辑核验与真实 PyBullet 场景 D 核验） | 原创代码，按 [MITNC-1.0（No Claude）](../../LICENSE) 授权，可公开 |
| [`evidence/count_lh_mtlc_chains.py`](evidence/count_lh_mtlc_chains.py) | 本次原创编写 | 调用官方 `multistep_sequences.get_sequences(1000)` 统计 `push_into_drawer` 频次与步序分布 | 原创代码，按 [MITNC-1.0（No Claude）](../../LICENSE) 授权，可公开 |
| [`evidence/verification_output.txt`](evidence/verification_output.txt) | 上述两脚本在本地实际运行输出（已检查不含个人路径或敏感信息） | 留存真实 PyBullet 3.2.7 与 NumPy 2.6.0 运行核验记录 | 原创数据记录，按 [CC BY 4.0](../../DATA-LICENSE.md) 授权，可公开 |

第三方材料（论文与 `mees/calvin`、`mees/calvin_env` 源码）仅以固定版本链接和极短代码摘录引用，沿用各自原许可（`mees/calvin` 与 `mees/calvin_env` 为 MIT 许可）。

## AI 参与及独立性声明

本次选题、公开文献与源码核查、PyBullet 仿真复现脚本编写、LH-MTLC 1,000 链复算与投稿草稿起草由 Google DeepMind 的 Gemini 模型（经 Antigravity CLI）辅助完成，并由操作者在公开前亲自核对确认。本文所引代码与数据均来自原作者公开仓库，未进行独立模型训练或第三方团队复现；贡献者与 CALVIN 作者及机构无已知利益关系。
