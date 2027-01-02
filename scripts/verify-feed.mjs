import assert from "node:assert/strict";
import { SaxesParser } from "saxes";

// Validate the published XML independently of the feed serializer.
export function verifyFeed(xml, data, site) {
  const text =
    xml instanceof Uint8Array
      ? new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(xml)
      : xml;
  assert.equal(typeof text, "string", "RSS 内容应为字符串或字节流");
  assert(text.isWellFormed(), "RSS 包含未配对的代理码元");
  const updates = data.evidence.filter(
    (e) => e.response || e.position === "反证",
  );
  const expected = [...data.events, ...updates]
    .sort((a, b) => b.date.localeCompare(a.date) || b.id.localeCompare(a.id))
    .slice(0, 50);

  const parser = new SaxesParser();
  const channel = {};
  const items = [];
  let hasXmlDecl = false;
  let root, parent, field;
  parser.on("xmldecl", ({ version, encoding }) => {
    assert.equal(version, "1.0");
    assert.equal(encoding?.toUpperCase(), "UTF-8");
    hasXmlDecl = true;
  });
  parser.on("doctype", () => assert.fail("RSS 不应包含 DOCTYPE"));
  parser.on("cdata", () => assert.fail("RSS 不应包含 CDATA"));
  parser.on("processinginstruction", () => assert.fail("RSS 不应包含处理指令"));
  parser.on("opentag", ({ name, attributes }) => {
    assert(!field, "RSS 文本字段中不应嵌套元素");
    if (!root) {
      assert.equal(name, "rss");
      assert.deepEqual(Object.entries(attributes), [["version", "2.0"]]);
      root = true;
    } else if (!parent) {
      assert.equal(name, "channel");
      assert.equal(
        Object.keys(attributes).length,
        0,
        "RSS channel 不应包含属性",
      );
      assert(!channel.link, "RSS 只能包含一个频道");
      parent = channel;
    } else if (parent === channel && name === "item") {
      assert.equal(Object.keys(attributes).length, 0, "RSS item 不应包含属性");
      parent = {};
      items.push(parent);
    } else {
      const allowed =
        parent === channel
          ? ["title", "link", "description"]
          : ["title", "link", "description", "guid", "pubDate"];
      assert(allowed.includes(name), name);
      assert.equal(
        Object.keys(attributes).length,
        0,
        "RSS 字段不应包含属性 " + name,
      );
      assert(!Object.hasOwn(parent, name), "重复 RSS 字段 " + name);
      field = name;
      parent[field] = "";
    }
  });
  parser.on("text", (chunk) => {
    if (field) parent[field] += chunk;
    else assert(/^[\t\n\r ]*$/.test(chunk), "RSS 文本不在字段内");
  });
  parser.on("closetag", ({ name }) => {
    if (field) {
      assert(parent[field].trim(), "空 RSS 字段 " + name);
      field = undefined;
    } else if (name === "item") parent = channel;
    else if (name === "channel") {
      assert(channel.title && channel.description && channel.link);
      parent = undefined;
    }
  });
  parser.write(text).close();
  assert(hasXmlDecl, "RSS 缺少 XML 声明");

  assert.equal(channel.link, new URL("progress/", site).href);
  assert.equal(items.length, expected.length);
  assert.equal(new Set(items.map((item) => item.guid)).size, items.length);
  return items.map((item, i) => {
    const { caseId, id, date } = expected[i];
    assert(item.title && item.description, id);
    assert.equal(
      item.link,
      new URL("cases/" + caseId + "/#" + id, site).href,
      id,
    );
    assert.equal(item.guid, item.link, id);
    assert.equal(item.pubDate, new Date(date + "T00:00:00Z").toUTCString(), id);
    return item.link;
  });
}
