import { test } from "node:test";
import assert from "node:assert/strict";
import {
  inspectControls,
  inspectPage,
  unnamedControls,
} from "./control-labels.mjs";

test("一个输入框的标签不能替同页其他输入框通过检查", () => {
  assert.deepEqual(
    unnamedControls(`
    <label>稿件 <span><input></span></label><input type=file id=photo>
    <label for="a">姓名</label><input id=a><input name=b>
    <label>类别<select></select><select id=second></select></label>
  `),
    ["input#photo", "input[name=b]", "select#second"],
  );
});
test("显式关联优先，隐式标签跳过隐藏项，只关联首个可标注元素", () => {
  assert.deepEqual(
    unnamedControls(`
    <label for=x>文字<input id=y></label><input id=x>
    <label>提示<input type=hidden><textarea></textarea></label>
    <label>动作<button>选取</button><input id=extra></label>
    <input type=submit><input type=reset>
  `),
    ["input#y", "input#extra"],
  );
});
test("空白、无效引用、注释和示例代码不构成标签", () => {
  assert.deepEqual(
    unnamedControls(`
    <input aria-labelledby="missing title"><b id=title>选择</b>
    <select aria-label="  " title="" aria-labelledby="missing"></select>
    <label><textarea>预填值</textarea></label>
    <label><select><option>选项</option></select></label>
    <input aria-label="关键词"><textarea title="说明"></textarea>
    <!-- <input> --><script>const s = "<input>"</script>
  `),
    ["select", "textarea", "select"],
  );
});
test("直接引用按钮可用其文字或图标说明，不借用嵌套控件及表单值", () => {
  assert.deepEqual(
    unnamedControls(`
    <button type="button" id="x">姓名</button><input aria-labelledby="x">
    <button id=icon><img alt="搜索"></button><input aria-labelledby="icon">
    <label for=y><button>嵌套按钮</button></label><input id=y>
    <textarea id=t>预填值</textarea><input id=a aria-labelledby=t>
    <select id=s><option>选项</option></select><input id=b aria-labelledby=s>
    <button id=empty> </button><input id=c aria-labelledby=empty>
  `),
    ["input#y", "textarea#t", "input#a", "select#s", "input#b", "input#c"],
  );
});
test("仅图片提交按钮接受非空 alt，缺失时仍检查其他名称", () => {
  assert.deepEqual(
    unnamedControls(`
    <input type="image" src="a.png" alt="搜索">
    <input type=IMAGE alt=" " id=blank><input type=image id=missing>
    <input type=image aria-label="查找"><label>查找<input type=image></label>
    <input type=text alt="无效" id=text>
  `),
    ["input#blank", "input#missing", "input#text"],
  );
});
test("显式标签与 ARIA 引用均绑定树中首个同名 ID", () => {
  assert.deepEqual(
    unnamedControls(`
    <div id=x></div><label for=x>姓名</label><input id=x>
    <label for=y>保留</label><input id=y><span id=y></span>
    <span id=z></span><b id=z>后出现</b><input id=ref aria-labelledby=z>
  `),
    ["input#x", "input#ref"],
  );
});
test("标签内隐藏的装饰不算名称，直接引用的隐藏说明可以命名", () => {
  assert.deepEqual(
    unnamedControls(`
    <label><span aria-hidden=true>★</span><input id=a></label>
    <label><span hidden>隐藏</span><input id=b></label>
    <span hidden id=c>说明</span><input aria-labelledby=c>
    <button id=d><img aria-hidden=true alt="装饰"></button><input id=e aria-labelledby=d>
  `),
    ["input#a", "input#b", "input#e"],
  );
});
test("从同一解析树报告重复 ID，覆盖单引号、无引号与实体编码", () => {
  assert.deepEqual(
    inspectControls(`
    <i id=x></i><i id='x'></i><i id="&#120;"></i>
    <div ID=y></div><div id=y></div><div id=Y></div>
    <!-- <i id=y></i> --><script>const text = '<div id=Y>'</script>
  `),
    { unnamed: [], duplicateIds: ["x", "y"] },
  );
});
test("整组暂时隐藏的确认框仍检查内部标签文字，不给外部控件命名", () => {
  assert.deepEqual(
    unnamedControls(`
    <label hidden><input type=checkbox id=privacyOk>已检查</label>
    <label hidden><input type=checkbox id=empty></label>
    <label hidden for=outer>隐藏</label><input id=outer>
  `),
    ["input#empty", "input#outer"],
  );
});
test("候选项和脚本开启时不显示的后备文本不能充当标签", () => {
  assert.deepEqual(
    unnamedControls(`
    <label><input list=cities><datalist id=cities><option>巴黎</option></datalist></label>
    <label for=name><noscript>姓名</noscript></label><input id=name>
    <label>地点<input list=cities></label>
    <span id=hint><noscript>备注</noscript></span><textarea aria-labelledby=hint></textarea>
  `),
    ["input", "input#name", "textarea"],
  );
});
test("显式和隐式标签可使用可见图标的名称，排除装饰和嵌套控件", () => {
  assert.deepEqual(
    unnamedControls(`
    <label><span role=img aria-label="搜索"></span><input></label>
    <label for=q><span><span role=img aria-label="查询"></span></span></label><input id=q>
    <label><span role=img aria-label=" "></span><input id=blank></label>
    <label><span role=img aria-label="装饰" aria-hidden=true></span><input id=hidden></label>
    <label for=x><button role=img aria-label="按钮"></button></label><input id=x>
    <span hidden id=h><span hidden>说明</span></span><input aria-labelledby=h>
  `),
    ["input#blank", "input#hidden", "input#x"],
  );
});
test("区分 HTML 与外部命名空间，按 HTML ASCII 空白分词", () => {
  assert.deepEqual(
    unnamedControls(`
    <svg><textarea/><style>说明</style><foreignObject><input id=fo></foreignObject></svg>
    <label><svg><textarea>非渲染文字</textarea></svg><input id=svgTextarea></label>
    <label><svg><defs><text>不可见</text></defs></svg><input id=svgDefs></label>
    <label><svg>裸文本</svg><input id=svgBare></label>
    <label><svg><g>分组裸文本</g></svg><input id=svgGroupBare></label>
    <label><svg><a>链接裸文本</a></svg><input id=svgLinkBare></label>
    <label><svg><tspan>孤立分片</tspan></svg><input id=svgTspanBare></label>
    <label><svg><title>搜索</title></svg><input></label>
    <label><svg><g><text>标签文字</text></g></svg><input></label>
    <label><svg><text><a>链接文字</a></text></svg><input></label>
    <label><svg><text><a><tspan>嵌套分片</tspan></a></text></svg><input></label>
    <label><svg><foreignObject>嵌入文字</foreignObject></svg><input></label>
    <svg><text><tspan id=svgRefOk>有效分片</tspan></text></svg><input aria-labelledby=svgRefOk>
    <svg><tspan id=svgRefBad>无效分片</tspan></svg><input id=svgRefInput aria-labelledby=svgRefBad>
    <svg><defs><text id=svgDefsRef>定义内文本</text></defs></svg><input id=svgDefsRefInput aria-labelledby=svgDefsRef>
    <svg><symbol><text id=svgSymRef>符号内文本</text></symbol></svg><input id=svgSymRefInput aria-labelledby=svgSymRef>
    <svg><text><g><tspan id=svgBrokenCtx>断层分片</tspan></g></text></svg><input id=svgBrokenCtxInput aria-labelledby=svgBrokenCtx>
    <svg><defs><foreignObject><span id=svgDefsFo>定义内嵌入</span></foreignObject></defs></svg><input id=svgDefsFoInput aria-labelledby=svgDefsFo>
    <label><svg role="img presentation" aria-label="图标"></svg><input></label>
    <label><svg><style>样式文字</style></svg><input id=svgStyle></label>
    <label><span role="button img" aria-label="非图"></span><input id=notImg></label>
    <span id="a&nbsp;b">说明</span><input aria-labelledby="a&nbsp;b">
    <span id="c">说明</span><input id=nbspRef aria-labelledby="c&nbsp;d">
  `),
    [
      "input#fo",
      "input#svgTextarea",
      "input#svgDefs",
      "input#svgBare",
      "input#svgGroupBare",
      "input#svgLinkBare",
      "input#svgTspanBare",
      "input#svgRefInput",
      "input#svgDefsRefInput",
      "input#svgSymRefInput",
      "input#svgBrokenCtxInput",
      "input#svgDefsFoInput",
      "input#svgStyle",
      "input#notImg",
      "input#nbspRef",
    ],
  );
  assert.deepEqual(inspectControls(`<svg id=dup></svg><div id=dup></div>`), {
    unnamed: [],
    duplicateIds: ["dup"],
  });
});
test("单次解析检查 lang、图片 alt、标题层级与真实 DOM ID/链接，忽略注释和脚本字面量", () => {
  const ok = inspectPage(`<!doctype html>
    <html lang='zh-CN'><body>
      <h1>主标题</h1><h2>副标题</h2>
      <img src="a.png" alt="">
      <a href="#EVT-000001">跳转</a>
      <div id="EVT-000001" data-id="EVT-000002"></div>
      <!-- <h5 id="ghost"></h5><img src="ghost.png"><a href="#ghost"></a> -->
      <script>const s = '<html lang="en"><h4>jump</h4><img src="x.png"><div id="EVT-000003"></div><a href="#scriptLink"></a>';</script>
      <template><h6>tpl</h6><img src="tpl.png"><div id="tplId"></div><a href="#tplLink"></a></template>
      <svg><image href="svg.png"/><textarea/></svg>
    </body></html>
  `);
  assert.equal(ok.lang, "zh-CN");
  assert.deepEqual(ok.headings, [1, 2]);
  assert.deepEqual(ok.missingAltImgs, []);
  assert.deepEqual(ok.duplicateIds, []);
  assert.deepEqual(ok.unnamed, []);
  assert.equal(ok.ids.has("EVT-000001"), true);
  assert.equal(ok.ids.has("EVT-000002"), false);
  assert.equal(ok.ids.has("EVT-000003"), false);
  assert.equal(ok.ids.has("ghost"), false);
  assert.equal(ok.ids.has("tplId"), false);
  assert.equal(ok.hrefs.has("#EVT-000001"), true);
  assert.equal(ok.hrefs.has("#ghost"), false);
  assert.equal(ok.hrefs.has("#scriptLink"), false);
  assert.equal(ok.hrefs.has("#tplLink"), false);

  const bad = inspectPage(`<!doctype html>
    <html lang="  "><body>
      <img title="a > b" src="broken.png">
      <img src="noalt.png">
      <h2>首标题跳过 h1</h2><h4>再跳级</h4>
    </body></html>
  `);
  assert.equal(bad.lang, "");
  assert.deepEqual(bad.missingAltImgs, [
    "img[src=broken.png]",
    "img[src=noalt.png]",
  ]);
  assert.deepEqual(bad.headings, [2, 4]);
});
