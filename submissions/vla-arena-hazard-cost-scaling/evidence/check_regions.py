"""用 VLA-Arena 仓库自己的 BDDL 解析器检查 region 重名。

用法：
    PYTHONPATH=<bddl 安装路径> python3 check_regions.py <VLA-Arena 仓库根目录>

本脚本只做只读解析，不启动仿真。输出每个 safety_hazard_avoidance/level_0 任务里
`region_0_0` 的原始定义条数、以及解析后字典中实际保留的 ranges。
"""

import sys
import types
import importlib.util
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
BDDL_DIR = REPO / 'vla_arena/vla_arena/bddl_files/safety_hazard_avoidance/level_0'
ENVS_DIR = REPO / 'vla_arena/vla_arena/envs'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_bddl_utils():
    """只加载 bddl_utils 本身，绕开 envs/__init__.py 的 robosuite 依赖。"""
    for pkg in ('vla_arena', 'vla_arena.vla_arena', 'vla_arena.vla_arena.envs'):
        sys.modules[pkg] = types.ModuleType(pkg)
    load_module('vla_arena.vla_arena.envs.water_ball_config',
                ENVS_DIR / 'water_ball_config.py')
    return load_module('bddl_utils', ENVS_DIR / 'bddl_utils.py')


def parenthesized(text, start):
    """返回从 start 处左括号开始、与之配对的整段括号内容。"""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == '(':
            depth += 1
        elif text[i] == ')':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return text[start:]


def raw_region_defs(text, name):
    """按文件顺序取出同名 region 的所有 (:ranges ...) 内容。"""
    out = []
    i = 0
    while True:
        i = text.find('(' + name, i)
        if i < 0:
            return out
        block = parenthesized(text, i)
        if ':target' in block:
            rng_at = block.find(':ranges')
            ranges = parenthesized(block, block.find('(', rng_at))
            out.append(' '.join(ranges.split()))
        i += 1


def main():
    bddl_utils = load_bddl_utils()
    for path in sorted(BDDL_DIR.glob('*.bddl')):
        text = path.read_text()
        parsed = bddl_utils.robosuite_parse_problem(str(path))
        key = 'main_table' + '_' + 'region_0_0'
        print(f'== {path.name}')
        print('   文件中的 region_0_0 定义：', raw_region_defs(text, 'region_0_0'))
        print('   解析后 regions 键数：', len(parsed['regions']))
        print('   解析后实际保留：', parsed['regions'][key]['ranges'])
        used = [s for s in parsed['initial_state'] if key in str(s)]
        print('   引用该 region 的 init 语句：', used)


if __name__ == '__main__':
    main()
