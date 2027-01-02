import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { parseFragment } from "parse5";
import { renderMarkdown, renderRecord } from "../src/preview.mjs";
import { formatRecordRange, formatSelection } from "../src/record.mjs";
import { parseSubmission } from "../src/submission.mjs";

function find(node, tag) {
  if (node.tagName === tag) return [node];
  return (node.childNodes ?? []).flatMap((child) => find(child, tag));
}
const text = (node) => node.value ?? node.childNodes.map(text).join("");
const read = (path) => readFileSync(path, "utf8");
const edit = (source, selection, style) => {
  const start = source.indexOf(selection);
  assert.notEqual(start, -1);
  return formatRecordRange(source, start, start + selection.length, style);
};

test("IFEval 的第 1219 题在证据卡与 Markdown 预览中都保留四格和两种计数", async () => {
  const example = parseSubmission(
    read("docs/ifeval-excerpts/README.md"),
  ).调查记录;
  for (const source of [example, example.replaceAll("\\|", "|")]) {
    for (const render of [renderRecord, renderMarkdown]) {
      const rows = find(parseFragment(await render(source)), "tr");
      const row = rows.find((r) => text(r).includes("1219"));
      assert.deepEqual(find(row, "td").map(text), [
        "1219",
        "sneaker 至少 10 次",
        "17",
        "3",
      ]);
      assert.deepEqual(find(row, "span").map(text), ["17", "3"]);
    }
  }
});

test("工具栏为表格转义颜色分隔符，不修改围栏内的表格示例", async () => {
  const table = "名称 | 结果\n---|---\n计数 | 17";
  const styled = await edit(table, "17", "蓝");
  assert.equal(styled, "[[蓝\\|17]]");
  assert.equal(await edit(table.replace("17", styled), styled, "清除"), "17");
  await assert.rejects(edit(table, "计数 | 17", "蓝"), /单元格/);
  const code = table.replace("17", "[[蓝|17]]");
  assert.equal(await edit(code, "[[蓝|17]]", "清除"), "17");
  assert.equal(
    await renderRecord("~~~\n" + code + "\n~~~"),
    "<pre><code>" + code + "\n</code></pre>\n",
  );
});

test("格式操作不改动代码、链接地址及跨边界选区", async () => {
  for (const [source, selected] of [
    ["~~~py\ncount = 3\n~~~", "count = 3"],
    ["````\n```\ncount\n````", "count"],
    ["    count = 3", "count"],
    ["文字中 `count = 3` 不变", "count"],
    ["文字中 `count = 3` 不变", "中 `count"],
    ["``one\nsecond``", "second"],
    ["[标签](https://example.org/a(1))", "example.org"],
    ["[标签](evidence/results.csv)", "results"],
    ["[标签][ref]\n\n[ref]: https://example.org", "example.org"],
    ["[标签](javascript:alert(0))", "alert"],
  ])
    await assert.rejects(edit(source, selected, "蓝"), /代码和链接地址/);
  assert.equal(
    await edit("[标签](https://example.org)", "标签", "加粗"),
    "**标签**",
  );
  assert.equal(
    await edit("~~~\ncount = 3\n~~~\n正文", "正文", "蓝"),
    "[[蓝|正文]]",
  );
});

test("保留比较运算符与空格，清除样式可以还原原文", async () => {
  const source = "只有 x==1 且 y==2 才通过。==重点==";
  const html = await renderRecord(source);
  assert.match(
    html,
    /x==1 且 y==2 才通过。<mark class="ink-yellow">重点<\/mark>/,
  );
  assert.equal(await edit("alpha beta gamma", " beta ", "高亮"), " ==beta== ");
  for (const style of ["高亮", "加粗", "蓝", "橙", "绿", "紫"]) {
    const styled = formatSelection(" beta ", style);
    const fragment = parseFragment(
      await renderRecord("alpha" + styled + "gamma"),
    );
    assert.equal(text(fragment).trim(), "alpha beta gamma");
    assert.equal(formatSelection(styled, "清除"), " beta ");
  }
  await assert.rejects(edit("alpha", "pha", "高亮"), /完整的单词/);
});

test("保留调查记录中的二级标题及后文，不吞入独立的结构化区块", async () => {
  const example = read("docs/ifeval-excerpts/README.md").split(
    "## 证据摘抄",
  )[0];
  const section = "## 反例和限制\n\n只核查了第一版，第二版不适用。";
  for (const heading of ["证据摘抄", "互动配图", "证据附件"]) {
    const record = parseSubmission(
      example + section + "\n\n## " + heading + "\n\n其他内容",
    ).调查记录;
    assert.ok(record.endsWith(section));
    assert.match(
      await renderRecord(record),
      /<h3>反例和限制<\/h3>\s*<p>只核查了第一版，第二版不适用。/,
    );
  }
});

test("EVID-000116 仅为唯一登记的同路径附件生成阅读入口，外部锚点不丢失", async () => {
  const [entry] = JSON.parse(read("data/evidence/community-pr149.json"));
  const record = parseSubmission(
    read("submissions/peract-push-buttons/README.md"),
  ).调查记录;
  const html = await renderRecord(record, entry);
  const links = find(parseFragment(html), "a");
  const link = links.find((a) => text(a) === "附件脚本");
  assert.deepEqual(
    Object.fromEntries(link.attrs.map((a) => [a.name, a.value])),
    {
      href: "#attachments",
      "data-record-file": entry.attachments[0].url,
      "data-evidence": "EVID-000116",
    },
  );
  const ref = "[附件脚本](./evidence/check_button_order.py)";
  for (const attachments of [
    [],
    [...entry.attachments, ...entry.attachments],
    [{ url: "https://example.org/check_button_order.py" }],
  ])
    assert.equal(
      await renderRecord(ref, { ...entry, attachments }),
      "<p>附件脚本</p>\n",
    );
  assert.equal(await renderRecord(ref), "<p>附件脚本</p>\n");
  const escaped = {
    ...entry,
    attachments: [{ url: new URL("other.py", entry.materials).href }],
  };
  assert.equal(
    await renderRecord("[跨目录](evidence/../other.py)", escaped),
    "<p>跨目录</p>\n",
  );
  const anchored = await renderRecord(ref.replace(".py)", ".py#L4)"), entry);
  assert.ok(anchored.includes('href="' + entry.attachments[0].url + '#L4"'));
  assert.doesNotMatch(anchored, /data-record-file/);
});

test("调查记录禁用原始 HTML、远程图片、非 HTTPS 和含凭据的外链", async () => {
  const html = await renderRecord(
    [
      '<script>literal</script><img src="https://example.org/pic.jpg">',
      "![远程图](https://example.org/pic.jpg)",
      "[不安全](http://example.org) [数据](data:text/plain,foo)",
      "[带凭据](https://login@example.org) [无协议](//example.org)",
      "[外链](https://example.org/a)",
    ].join("\n"),
  );
  const fragment = parseFragment(html);
  assert.equal(
    find(fragment, "img").length + find(fragment, "script").length,
    0,
  );
  const links = find(fragment, "a");
  assert.ok(
    links.every((a) =>
      a.attrs
        .find((attr) => attr.name === "href")
        .value.startsWith("https://example.org/"),
    ),
  );
  assert.match(html, /rel="noopener noreferrer" target="_blank">外链/);
});
