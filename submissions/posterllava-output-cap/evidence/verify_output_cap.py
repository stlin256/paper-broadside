"""复核 PosterLLaVA 公开推理脚本的输出上限能否容纳 QB-Poster 测试集的参考答案。

离线模式（仅标准库）：python3 verify_output_cap.py
    读取同目录 token_counts.csv，重算超限张数。
完整模式（需 sentencepiece，不需 GPU）：
    python3 verify_output_cap.py --repo PosterLLaVA --ann annotations.json --tok tokenizer.model
    用仓库的 process_json 生成参考答案，用公开分词器截到上限，
    再执行从 llava/serve/cli_multi.py 原样取出的解析语句。没有运行模型。
"""
import argparse, ast, contextlib, csv, importlib.util, io, json, os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__))
CAP = 1024


def summary(rows):
    n = [b for _, b, _ in rows]
    over = [r for r in rows if r[2] > CAP]
    print(f'测试海报 {len(rows)} 张，元素 {sum(n)} 个，平均每个元素 {sum(r[2] for r in rows)/sum(n):.1f} 词元')
    print(f'参考答案超过 {CAP} 词元：{len(over)} 张，占 {100*len(over)/len(rows):.1f}%，含元素 {100*sum(r[1] for r in over)/sum(n):.1f}%')
    for lo, hi in ((1, 24), (25, 25), (26, 99)):
        g = [r for r in rows if lo <= r[1] <= hi]
        print(f'  元素数 {lo}-{hi}：{len(g)} 张，超限 {sum(r[2] > CAP for r in g)} 张')
    m = max(rows, key=lambda r: r[1])
    print(f'元素最多的海报 id={m[0]}：{m[1]} 个元素，{m[2]} 词元')
    print(f'最长参考答案 {max(r[2] for r in rows)} 词元，上限改为 2048 时超限 {sum(r[2] > 2048 for r in rows)} 张')


def full(a):
    import sentencepiece
    tok = sentencepiece.SentencePieceProcessor(model_file=a.tok)
    # get_prompt.py 只为绘图导入 matplotlib，这里用空模块代替
    for m in ('matplotlib', 'matplotlib.pyplot'):
        sys.modules[m] = types.ModuleType(m)
    sys.modules['matplotlib'].pyplot = sys.modules['matplotlib.pyplot']
    q = importlib.util.spec_from_file_location('gp', os.path.join(a.repo, 'data/qbposter/get_prompt.py'))
    gp = importlib.util.module_from_spec(q); q.loader.exec_module(gp)
    answers = lambda d: gp.process_json(a.ann, os.path.join(a.repo, 'data/prompt_template.txt'), '', '', d)
    # 取出 main() 循环里从定位 "[{" 到写入 ret 的原始语句
    tree = ast.parse(open(os.path.join(a.repo, 'llava/serve/cli_multi.py'), encoding='utf-8').read())
    main = next(x for x in tree.body if getattr(x, 'name', '') == 'main')
    loop = next(x for x in main.body if isinstance(x, ast.For))
    k = next(i for i, x in enumerate(loop.body) if isinstance(x, ast.For) and 'outputs' in ast.unparse(x.iter))
    part = loop.body[k:]
    print(f'执行 cli_multi.py 第 {part[0].lineno}-{part[-1].end_lineno} 行')
    f = ast.parse('def run(items):\n ret={}\n for entry,outputs in items:\n  ret.setdefault(entry["id"],[])\n  pass\n return ret')
    f.body[0].body[1].body[1:] = part
    ns = {'json': json}; exec(compile(ast.fix_missing_locations(f), 'cli_multi', 'exec'), ns)
    text = lambda d: d['conversations'][1]['value']
    train, val = answers(4)
    print('训练', len(train), '测试', len(val))
    def parse(data, cap):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            r = ns['run']([(d, tok.decode(tok.encode(text(d))[:cap]).strip()) for d in data])
        empty = [d['id'] for d in data if not r[d['id']]]
        same = sum(r[d['id']] == [json.loads(text(d).split(': ', 1)[1])] for d in data)
        return empty, same, buf.getvalue().count('error parsing JSON')
    for cap in (950, 1024, 1100, 2048):
        e, same, msg = parse(val, cap)
        print(f'4 位小数，上限 {cap}：结果为空 {len(e)}，与参考答案一致 {same}，解析报错 {msg}')
    for dec in (3, 2):
        e, same, msg = parse(answers(dec)[1], CAP)
        print(f'{dec} 位小数，上限 {CAP}：结果为空 {len(e)}，与参考答案一致 {same}')
    big = max(val, key=lambda d: text(d).count('"label"'))
    cut = tok.decode(tok.encode(text(big))[:CAP])
    print(f'id={big["id"]} 截断后写完 {cut.count("]}")} 个元素，末尾：{cut[-48:]}')
    print('训练集参考答案超限', sum(len(tok.encode(text(d))) > CAP for d in train), '/', len(train))
    rows = [(d['id'], text(d).count('"label"'), len(tok.encode(text(d)))) for d in val]
    if a.write:
        with open(a.write, 'w', newline='') as h:
            w = csv.writer(h); w.writerow(['poster_id', 'elements', 'answer_tokens']); w.writerows(rows)
    return rows


p = argparse.ArgumentParser(); p.add_argument('--repo'); p.add_argument('--ann'); p.add_argument('--tok'); p.add_argument('--write')
a = p.parse_args()
if a.repo and a.ann and a.tok:
    print('== 完整模式 =='); summary(full(a))
else:
    print('== 离线模式 ==')
    with open(os.path.join(HERE, 'token_counts.csv')) as h:
        summary([(r['poster_id'], int(r['elements']), int(r['answer_tokens'])) for r in csv.DictReader(h)])
