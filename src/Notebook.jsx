import React, { useState, useRef, useEffect } from "react";
import {
  associate,
  blankTrace,
  blankStep,
  fileLimit,
  forAgent,
  isSource,
  issue,
  limits,
  maxSteps,
  methods,
  parseTrace,
  readCode,
  shareCode,
  sourceFor,
  traceText,
} from "./trace.mjs";
import "./notebook.css";

const pages = ["定位问题", "记录过程", "预览与分享"];
const prefix = "pb:trace:v1:";
const lastKey = prefix + "last";

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function Replay({ trace }) {
  const t = trace;
  return (
    <div className="replay-sheet">
      <h2>{t.question || "尚未填写核查问题"}</h2>
      <p>{t.paper}</p>
      <div className="references">
        {isSource(t.source.trim()) ? (
          <a href={t.source.trim()} target="_blank" rel="noreferrer">
            {t.source} ↗
          </a>
        ) : (
          <span>{t.source}</span>
        )}
        <span>{t.where}</span>
        {t.caseId && <span>关联记录　{t.caseId}</span>}
      </div>
      {t.claim && (
        <div>
          <h3>原说法</h3>
          <p>{t.claim}</p>
        </div>
      )}
      <ol className="record-list">
        {t.steps.map((s, i) => (
          <li key={i}>
            <h3>
              第 {i + 1} 步　<span>{s.method}</span>
            </h3>
            <p>{s.action || "尚未记录操作"}</p>
            <p>
              <b>观察　</b>
              {s.result || "尚未记录结果"}
            </p>
          </li>
        ))}
      </ol>
      <h3>局限与其他解释</h3>
      <p>{t.boundary || "尚未填写"}</p>
    </div>
  );
}

function Context({
  base,
  repo,
  catalog,
  trace,
  sourceQuestion,
  readOnly,
  last,
}) {
  const entry = catalog[trace.caseId];
  if (entry)
    return (
      <aside className="note-context">
        <div className="margin-note">
          <span className="category">{entry.topic}</span>
          <h2>{entry.name}</h2>
          <p lang="en">{entry.paper}</p>
          <div className="context-links">
            <a href={entry.link} target="_blank" rel="noreferrer">
              论文原文 ↗
            </a>
            <a
              href={base + "cases/" + trace.caseId + "/#sources"}
              target="_blank"
              rel="noopener"
            >
              查看证据 ↗
            </a>
          </div>
        </div>
        {!readOnly && sourceQuestion?.[1] && (
          <div className="context-links">
            <a href={sourceQuestion[1]} target="_blank" rel="noreferrer">
              在 GitHub 认领 ↗
            </a>
            <a
              href={
                repo +
                "/issues?q=" +
                encodeURIComponent("is:issue " + trace.caseId)
              }
              target="_blank"
              rel="noreferrer"
            >
              查认领记录 ↗
            </a>
          </div>
        )}
        <a className="another" href={base + "workbench/"}>
          核查其他论文 →
        </a>
      </aside>
    );
  return (
    <aside className="note-context">
      {last && (
        <a href={last.href} className="last-note">
          继续核查 · {last.name} →
        </a>
      )}
      <div className="margin-note">
        <img width="126" height="85" src={base + "coast/notes.webp"} alt="" />
        <h2>从一个问题开始</h2>
        <p>可以核对表中的一个数，也可以复查一段代码。先查查有没有人做过。</p>
        <div className="context-links">
          <a href={base + "cases/"}>查已有记录 →</a>
          <a href={base + "queue/"}>选个任务 →</a>
        </div>
      </div>
    </aside>
  );
}

export default function Notebook({ catalog, base, repo }) {
  const [trace, setTrace] = useState(blankTrace);
  const [draft, setDraft] = useState("");
  const [question, setQuestion] = useState(null);
  const [page, setPage] = useState(0);
  const [incoming, setIncoming] = useState(null);
  const [last, setLast] = useState(null);
  const [message, setMessage] = useState("");
  const [warning, setWarning] = useState("");
  const [backup, setBackup] = useState("");
  const [problem, setProblem] = useState(null);
  const [stored, setStored] = useState("");
  const picker = useRef(null),
    book = useRef(null),
    initial = useRef(null);
  const current = incoming || trace;
  const local =
    typeof location !== "undefined" &&
    ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  const record = catalog[trace.caseId];

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const id = params.get("case"),
      n = Number(params.get("task"));
    const entry = Object.hasOwn(catalog, id) ? catalog[id] : null;
    const selected = entry?.questions[n - 1];
    const t = blankTrace();
    if (entry) {
      Object.assign(t, {
        caseId: id,
        paper: entry.paper,
        source: entry.source,
        question: selected?.[0] || "",
      });
      setQuestion(selected);
      if (n && !selected)
        setMessage("这项任务已变更。请先核对关联记录，再填写问题。");
      if (selected && !selected[1])
        setMessage("原问题已经解答，可以继续独立复核。");
    } else if (id) setMessage("没有找到这个编号，可以从论文标题开始。");
    else if (params.get("paper")) {
      t.paper = params.get("paper").slice(0, limits.paper);
      t.source = sourceFor(t.paper);
    }
    const key =
      prefix +
      JSON.stringify([t.caseId, selected?.[0] || "", t.caseId ? "" : t.paper]);
    initial.current = t;
    setDraft(key);
    setTrace(t);
    try {
      const prior = sessionStorage.getItem(lastKey);
      if (prior && prior !== key && !entry && prior.startsWith(prefix)) {
        const old = parseTrace(sessionStorage.getItem(prior));
        const saved = catalog[old.caseId];
        if (saved) {
          const source = JSON.parse(prior.slice(prefix.length))[1];
          const index = saved.questions.findIndex(([q]) => q === source) + 1;
          if (index || !source)
            setLast({
              name: saved.name,
              href:
                base +
                "workbench/?case=" +
                old.caseId +
                (index ? "&task=" + index : ""),
            });
        }
      }
      const saved = sessionStorage.getItem(key);
      if (saved) {
        const old = associate(parseTrace(saved), catalog);
        if (old.caseId === t.caseId) {
          setTrace(old);
          setStored("已恢复此标签页的记录");
        }
      }
    } catch {
      setStored("浏览器无法暂存，请在离开前下载记录。");
    }
    const receive = () => {
      if (location.hash.startsWith("#trace=")) {
        try {
          setIncoming(associate(readCode(location.hash.slice(7)), catalog));
          setWarning("");
          setMessage("");
          setProblem(null);
          setBackup("");
        } catch (e) {
          setIncoming(null);
          setWarning(e.message);
        }
      } else {
        setIncoming(null);
        setWarning("");
      }
    };
    receive();
    window.addEventListener("hashchange", receive);
    return () => window.removeEventListener("hashchange", receive);
  }, []);

  function change(next) {
    setTrace(next);
    setMessage("");
    setWarning("");
    setBackup("");
    setProblem(null);
    try {
      sessionStorage.setItem(draft, JSON.stringify(next));
      if (next.caseId) sessionStorage.setItem(lastKey, draft);
      setStored("已暂存于此标签页");
    } catch {
      setStored("浏览器无法暂存，请在离开前下载记录。");
    }
  }
  function amend(key, value) {
    change({ ...trace, [key]: value });
  }
  function adjust(i, key, value) {
    amend(
      "steps",
      trace.steps.map((s, j) => (i === j ? { ...s, [key]: value } : s)),
    );
  }
  function focus(key) {
    requestAnimationFrame(() => {
      const el = key ? document.getElementById("note-" + key) : book.current;
      el?.focus({ preventScroll: true });
      el?.scrollIntoView({ block: key ? "center" : "start" });
    });
  }
  function visit(next) {
    setMessage("");
    setBackup("");
    setProblem(null);
    for (let i = 0; i < next; i++) {
      const error = issue(trace, i);
      if (error) {
        setPage(i);
        setProblem(error);
        focus(error.key);
        return;
      }
    }
    setPage(next);
    focus();
  }
  async function copy(text, success) {
    setBackup("");
    try {
      await navigator.clipboard.writeText(text);
      setMessage(success);
    } catch {
      setMessage("浏览器未能复制，请选取下方文字。");
      setBackup(text);
    }
  }
  function save(asJson = true) {
    const name = current.caseId || "Paper-Broadside";
    download(
      name + (asJson ? "-核查记录.json" : "-核查记录.txt"),
      asJson ? JSON.stringify(current, null, 2) : traceText(current),
      asJson ? "application/json" : "text/plain;charset=utf-8",
    );
  }
  function share() {
    try {
      const url = new URL(location.pathname, location.origin);
      url.hash = "trace=" + shareCode(current);
      copy(
        url.href,
        local
          ? "已复制本机链接。跨设备请分享 JSON 文件。"
          : "已复制含完整记录的链接。",
      );
    } catch (e) {
      setMessage(e.message);
    }
  }
  async function load(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      if (file.size > fileLimit)
        throw Error("记录超过 512 KB，请选择工作台导出的 JSON。");
      const t = associate(parseTrace(await file.text()), catalog);
      if (location.hash.startsWith("#trace="))
        history.replaceState(
          history.state,
          "",
          location.pathname + location.search,
        );
      setWarning("");
      setIncoming(t);
      setMessage("");
      setBackup("");
      setProblem(null);
      focus();
    } catch (err) {
      setWarning(err.message);
    }
  }
  function closeImport() {
    if (location.hash.startsWith("#trace="))
      history.replaceState(
        history.state,
        "",
        location.pathname + location.search,
      );
    setIncoming(null);
    setWarning("");
    setMessage("");
    setBackup("");
    focus();
  }
  function editImport() {
    const next = incoming;
    const url = new URL(base + "workbench/", location.origin);
    if (next.caseId && catalog[next.caseId])
      url.searchParams.set("case", next.caseId);
    const entry = catalog[next.caseId];
    const fresh = entry
      ? {
          ...blankTrace(),
          caseId: next.caseId,
          paper: entry.paper,
          source: entry.source,
        }
      : blankTrace();
    const key = prefix + JSON.stringify([fresh.caseId, "", ""]);
    const pristine = JSON.stringify(initial.current) === JSON.stringify(trace);
    try {
      const existing =
        key === draft
          ? pristine
            ? null
            : JSON.stringify(trace)
          : sessionStorage.getItem(key);
      if (
        existing &&
        existing !== JSON.stringify(next) &&
        !window.confirm("这里已有一份暂存记录。确定用导入的内容替换吗？")
      )
        return;
      sessionStorage.setItem(key, JSON.stringify(next));
      if (next.caseId) sessionStorage.setItem(lastKey, key);
      setStored("已暂存于此标签页");
    } catch {
      setStored("浏览器无法暂存，请在离开前下载记录。");
    }
    setQuestion(null);
    setLast(null);
    initial.current = fresh;
    setDraft(key);
    setTrace(next);
    setPage(0);
    history.replaceState(history.state, "", url.pathname + url.search);
    closeImport();
  }
  function clear() {
    if (!window.confirm("清空这份工作记录？已下载的文件会保留。")) return;
    try {
      sessionStorage.removeItem(draft);
      if (sessionStorage.getItem(lastKey) === draft)
        sessionStorage.removeItem(lastKey);
    } catch {
      setMessage("无法清除暂存，请检查浏览器设置。");
      return;
    }
    setStored("");
    setTrace(initial.current);
    visit(0);
  }
  function transfer() {
    try {
      const id = crypto.randomUUID();
      sessionStorage.setItem("pb:handoff:" + id, JSON.stringify(trace));
      location.assign(base + "contribute/?from=" + id);
    } catch {
      setMessage("无法带入投稿表，请下载文字后再填写。");
    }
  }
  const field = (key, label, hint, lines = 1, i = -1) => {
    const Step = lines === 1 ? "input" : "textarea";
    const id = key + (i >= 0 ? i : "");
    const invalid = problem?.key === id;
    return (
      <div className="note-field">
        <label htmlFor={"note-" + id}>{label}</label>
        <Step
          id={"note-" + id}
          rows={lines > 1 ? lines : undefined}
          maxLength={limits[key]}
          placeholder={hint}
          value={i >= 0 ? trace.steps[i][key] : trace[key]}
          aria-invalid={invalid || undefined}
          aria-describedby={invalid ? "note-problem" : undefined}
          onChange={(e) => {
            const value = e.target.value;
            if (i >= 0) adjust(i, key, value);
            else if (key === "paper" && trace.source === sourceFor(trace.paper))
              change({ ...trace, paper: value, source: sourceFor(value) });
            else amend(key, value);
          }}
          onBlur={
            key === "paper"
              ? (e) => {
                  if (!trace.source && sourceFor(e.target.value))
                    amend("source", sourceFor(e.target.value));
                }
              : undefined
          }
        />
        {invalid && (
          <p className="issue" id="note-problem" role="alert">
            {problem.message}
          </p>
        )}
      </div>
    );
  };
  return (
    <div className="notebook">
      <header className="book-head">
        <div>
          <h1>核查工作台</h1>
          <p>
            {incoming
              ? "正在查看导入的记录。继续核查后才能编辑。"
              : "记录来源、做法和结果。关闭标签页前请下载保存。"}
          </p>
        </div>
        <div className="book-tools">
          <input
            hidden
            ref={picker}
            type="file"
            accept=".json,application/json"
            aria-label="选择核查记录"
            onChange={load}
          />
          <button
            type="button"
            disabled={!draft}
            onClick={() => picker.current.click()}
          >
            导入记录
          </button>
          <button type="button" disabled={!draft} onClick={() => save()}>
            下载 JSON
          </button>
        </div>
      </header>
      {warning && (
        <p role="alert" className="desk-message">
          {warning}
        </p>
      )}
      <div className="notebook-grid" inert={!draft}>
        <Context
          {...{ base, repo, catalog, last }}
          trace={current}
          sourceQuestion={question}
          readOnly={!!incoming}
        />
        <section
          className="note-book"
          ref={book}
          tabIndex={-1}
          aria-label="核查记录"
        >
          {!incoming && (
            <nav aria-label="核查步骤">
              {pages.map((name, i) => (
                <button
                  key={name}
                  type="button"
                  aria-current={page === i ? "step" : undefined}
                  onClick={() => visit(i)}
                >
                  <b>{i + 1}</b>
                  {name}
                </button>
              ))}
            </nav>
          )}
          {incoming || page === 2 ? (
            <div>
              <Replay trace={current} />
              <div className="record-tools">
                <button type="button" onClick={() => save(false)}>
                  下载文字
                </button>
                <button
                  type="button"
                  onClick={() => copy(traceText(current), "已复制核查记录。")}
                >
                  复制全文
                </button>
                <button type="button" onClick={share}>
                  复制分享链接
                </button>
              </div>
              <p className="note-help">
                链接包含全部正文，请先移除私人信息。
                {local && "本机链接仅限本机访问，跨设备请发送 JSON。"}
              </p>
            </div>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                visit(page + 1);
              }}
              autoComplete="off"
            >
              {page === 0 ? (
                <div>
                  {!record &&
                    field("paper", "论文标题、DOI 或链接", "输入要核查的论文")}
                  {field(
                    "question",
                    "要核查什么？",
                    "写下一个可以用原文或数据回答的问题",
                    2,
                  )}
                  {field("source", "公开来源", "https://")}
                  {field(
                    "where",
                    "具体位置",
                    "论文版本和表号、页码，或代码版本和行号",
                  )}
                  {field("claim", "原说法（选填）", "保留原文的适用条件", 2)}
                </div>
              ) : (
                <div>
                  <h2>{trace.question}</h2>
                  <p className="note-help">
                    {trace.where}　
                    <a href={trace.source} target="_blank" rel="noreferrer">
                      对照来源 ↗
                    </a>
                  </p>
                  {trace.steps.map((s, i) => (
                    <fieldset key={i}>
                      <legend>第 {i + 1} 步</legend>
                      <div className="method">
                        <label>
                          核查方式
                          <select
                            value={s.method}
                            onChange={(e) =>
                              adjust(i, "method", e.target.value)
                            }
                          >
                            {methods.map((x) => (
                              <option key={x}>{x}</option>
                            ))}
                          </select>
                        </label>
                        {trace.steps.length > 1 && (
                          <button
                            type="button"
                            onClick={() => {
                              if (
                                (s.action || s.result) &&
                                !window.confirm(
                                  "删除第 " + (i + 1) + " 步及其记录？",
                                )
                              )
                                return;
                              amend(
                                "steps",
                                trace.steps.filter((_, j) => j !== i),
                              );
                            }}
                          >
                            删除这一步
                          </button>
                        )}
                      </div>
                      {field(
                        "action",
                        "做了什么？",
                        s.method === "AI 辅助"
                          ? "记录模型、输入条件和交给它的任务"
                          : "写出输入、操作和复查条件",
                        2,
                        i,
                      )}
                      {field(
                        "result",
                        "观察到什么？",
                        s.method === "AI 辅助"
                          ? "记下可复查的输出，标明哪些已由人核实"
                          : "写下实测值、复算结果或找不到的材料",
                        2,
                        i,
                      )}
                    </fieldset>
                  ))}
                  {trace.steps.length < maxSteps && (
                    <button
                      type="button"
                      className="add-step"
                      onClick={() => {
                        amend("steps", [...trace.steps, blankStep()]);
                        focus("action" + trace.steps.length);
                      }}
                    >
                      ＋ 再记一步
                    </button>
                  )}
                  {field(
                    "boundary",
                    "局限与其他解释",
                    "还有什么无法确认？改变哪些条件可能得到不同结果？",
                    2,
                  )}
                </div>
              )}
              <details className="agent-line">
                <summary>用 AI 辅助核查</summary>
                <p>只复制问题与公开来源，交给你常用的 AI。请独立核实输出。</p>
                <pre>{forAgent(trace)}</pre>
                <button
                  type="button"
                  onClick={() => copy(forAgent(trace), "已复制核查指令。")}
                >
                  复制核查指令
                </button>
              </details>
              <div className="note-steps">
                {page > 0 ? (
                  <button
                    type="button"
                    className="back"
                    onClick={() => visit(0)}
                  >
                    ← 上一步
                  </button>
                ) : (
                  <span />
                )}
                <button type="submit">下一步，{pages[page + 1]} →</button>
              </div>
            </form>
          )}
          {message && (
            <p role="status" className="desk-message">
              {message}
            </p>
          )}
          {backup && (
            <textarea
              aria-label="手动复制正文"
              rows="4"
              onFocus={(e) => e.target.select()}
              readOnly
              value={backup}
            />
          )}
          {incoming ? (
            <div className="note-steps">
              <button type="button" className="back" onClick={closeImport}>
                返回工作台
              </button>
              <button type="button" onClick={editImport}>
                继续核查 →
              </button>
            </div>
          ) : (
            page === 2 && (
              <div className="note-steps">
                <button type="button" className="back" onClick={() => visit(1)}>
                  ← 修改记录
                </button>
                <button type="button" onClick={transfer}>
                  整理成投稿 →
                </button>
              </div>
            )
          )}
          {!incoming && (
            <div className="note-status">
              <span role="status">{stored || "记录仅在此标签页暂存"}</span>
              <button type="button" onClick={clear}>
                清空记录
              </button>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
