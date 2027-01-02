import hljs from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import c from "highlight.js/lib/languages/c";
import cpp from "highlight.js/lib/languages/cpp";
import diff from "highlight.js/lib/languages/diff";
import ini from "highlight.js/lib/languages/ini";
import java from "highlight.js/lib/languages/java";
import javascript from "highlight.js/lib/languages/javascript";
import json from "highlight.js/lib/languages/json";
import latex from "highlight.js/lib/languages/latex";
import python from "highlight.js/lib/languages/python";
import r from "highlight.js/lib/languages/r";
import sql from "highlight.js/lib/languages/sql";
import typescript from "highlight.js/lib/languages/typescript";
import xml from "highlight.js/lib/languages/xml";
import yaml from "highlight.js/lib/languages/yaml";

const languages = {
  bash,
  c,
  cpp,
  diff,
  ini,
  java,
  javascript,
  json,
  latex,
  python,
  r,
  sql,
  typescript,
  xml,
  yaml,
};
for (const [name, grammar] of Object.entries(languages))
  hljs.registerLanguage(name, grammar);
hljs.registerAliases("jsonl", { languageName: "json" });
hljs.registerAliases("ipynb", { languageName: "json" });
hljs.registerAliases("shell", { languageName: "bash" });

export function languageName(language) {
  return hljs.getLanguage(language)?.name;
}

// Both markdown-it and the source view fall back to escaped text on an empty result.
export function highlight(text, language) {
  if (!language || !languageName(language) || text.length > 128 * 1024)
    return "";
  try {
    return hljs.highlight(text, { language, ignoreIllegals: true }).value;
  } catch {
    return "";
  }
}
