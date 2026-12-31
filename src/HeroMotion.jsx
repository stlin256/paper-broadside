import React, { useEffect, useMemo, useRef, useState } from "react";
import { lessons, outcome } from "./labStories.mjs";
import { trials, pct, sum, recomputed } from "./revisions.mjs";
import "./hero-motion.css";
const movements = new Map();
function prepare(id, base) {
  const key = base + id;
  if (!movements.has(key)) {
    movements.set(
      key,
      Promise.all([
        import("@remotion/player"),
        import("./CheckScene.jsx"),
        import("./checkMotion.mjs").then(({ loadScene }) =>
          loadScene(id, (src) => base + src),
        ),
      ])
        .then(([{ Player }, { CheckScene }, art]) => ({
          Player,
          CheckScene,
          art,
        }))
        .catch((e) => {
          movements.delete(key);
          throw e;
        }),
    );
  }
  return movements.get(key);
}
function Scene({ id, base, value, animate, alt }) {
  const player = useRef(null);
  const [scene, setScene] = useState(null);
  const [ended, setEnded] = useState(false);
  // The static drawing is the same final pose as the scene. Keep it visible
  // until a scene has loaded and retain it if the player fails to load.
  const artSource = "checks/" + id + "-cover.webp";
  const useCounter = id === "average" || id === "position" || id === "mean";
  const changed =
    useCounter && value !== { average: 0, position: 160, mean: 479 }[id];
  useEffect(() => {
    if (!animate && !changed) return;
    let live = true;
    prepare(id, base)
      .then((s) => {
        if (live) setScene(s);
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [id, base, animate, changed]);
  const input = useMemo(
    () => ({ art: scene?.art, id, value, responsive: true }),
    [scene, id, value],
  );
  useEffect(() => {
    const p = player.current;
    if (!p) return;
    const done = () => setEnded(true);
    p.addEventListener("ended", done);
    if (animate) {
      setEnded(false);
      p.seekTo(0);
      p.play();
    } else {
      p.pause();
      p.seekTo(110);
      setEnded(true);
    }
    return () => p.removeEventListener("ended", done);
  }, [scene, animate]);
  const { Player, CheckScene } = scene || {};
  const show = scene && ((animate && !ended) || useCounter);
  return (
    <div
      className="plate"
      data-motion={scene && animate && !ended ? "playing" : "still"}
    >
      <img
        src={base + artSource}
        alt={alt}
        width="720"
        height="480"
        fetchPriority="high"
        style={{ opacity: show ? 0 : 1 }}
      />
      {scene && (
        <div
          className="paint"
          aria-hidden="true"
          inert={true}
          style={{ visibility: show ? "visible" : "hidden" }}
        >
          <Player
            ref={player}
            component={CheckScene}
            inputProps={input}
            durationInFrames={111}
            compositionWidth={1200}
            compositionHeight={800}
            fps={30}
            controls={false}
            clickToPlay={false}
            doubleClickToFullscreen={false}
            spaceKeyToPlayOrPause={false}
            numberOfSharedAudioTags={0}
            moveToBeginningWhenEnded={false}
            style={{ width: "100%", height: "100%", background: "transparent" }}
          />
        </div>
      )}
    </div>
  );
}
function Sheet({ base, item, value, animate, restart }) {
  const { id, alt } = item;
  const slide = (
    <Scene
      id={id}
      key={id + restart}
      base={base}
      value={value}
      alt={alt}
      animate={animate}
    />
  );
  return (
    <div className={"workbench board-" + id} key={id}>
      <div className="leaf">
        <svg
          className="page"
          viewBox="0 0 520 292"
          width="520"
          height="292"
          preserveAspectRatio="none"
          fill="#fffdf6"
          stroke="#b9b09b"
          strokeWidth="1.4"
          aria-hidden="true"
        >
          <path d="M6 3 Q103 3 165 5T299 4L512 2Q518 94 514 183L518 248L477 287 404 286 397 284 388 287 309 286 303 288 290 286 221 288 217 285 210 288 159 286 146 288 6 286Q2 194 5 125L3 42Z" />
          <path
            fill="#f1e8d2"
            d="M518 248Q503 254 475 248Q480 267 477 287 Q500 267 518 248Z"
          />
        </svg>
        <div className="tape" aria-hidden="true" />
        {id === "starvla" ? (
          <div className="trial-viz" id="printed-mean">
            <div className="sheet-caption">
              <b>四项任务的成功率</b>
              <span>表 3</span>
            </div>
            <ol className="trial-list">
              {trials.map(([image, name, desc, rate], i) => (
                <li key={image} style={{ "--i": i }}>
                  <img
                    src={base + "checks/" + image + ".webp"}
                    width="100"
                    height="90"
                    alt={desc}
                  />
                  <span>{name}</span>
                  <strong>{pct(rate)}</strong>
                </li>
              ))}
            </ol>
            <div className="sum-line" aria-live="polite">
              {value ? (
                <div className="calculated">
                  <span>合计 {pct(sum)} ÷ 4</span>
                  <b>= {pct(recomputed)}</b>
                </div>
              ) : (
                <div className="model-name">测试模型　π₀-FAST</div>
              )}
            </div>
          </div>
        ) : id === "order" ? (
          <div className="order-visual">
            <strong>对照其中一对题</strong>
            <div className="match-pair">
              <span>固定猜法</span>
              <b>A</b>
              <b>B</b>
            </div>
            <div className="match-pair">
              <span>{value ? "对调后" : "答案顺序"}</span>
              <b>{value ? "B" : "A"}</b>
              <b>{value ? "A" : "B"}</b>
            </div>
            <small>
              {value
                ? "调过顺序的 " + value + " 对，全部猜错"
                : "每对都是 A、B，固定猜法全对"}
            </small>
          </div>
        ) : (
          <div className="activity">
            {slide}
            {id === "position" && (
              <span className="chart-label">横距 120 · 高差 {value} 像素</span>
            )}
            {id === "average" && (
              <span className="chart-label">
                第一轮 1 / 1　第二轮 {value} / 4
              </span>
            )}
            {id === "mean" && (
              <span className="chart-label">其余七项合计 235.8</span>
            )}
            {id === "vote" && (
              <div
                className="vote-grid"
                role="img"
                aria-label={value + " 人答是，" + (10 - value) + " 人答否"}
              >
                {Array.from({ length: 10 }, (_, i) => (
                  <i
                    key={i}
                    className={i < value ? "yes" : ""}
                    aria-hidden="true"
                  >
                    {i < value ? "是" : "否"}
                  </i>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
      {id === "starvla" && <div className="magnifier">{slide}</div>}
      {id === "order" && (
        <img
          className="magnifier"
          src={base + "checks/pencil.webp"}
          alt=""
          width="140"
          height="140"
        />
      )}
    </div>
  );
}
function Arrow({ back = false }) {
  return (
    <svg
      width="20"
      height="20"
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.25"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={back ? "m14 6-6 6 6 6" : "m10 6 6 6-6 6"} />
    </svg>
  );
}

const dwell = 12500;
function remember(changes) {
  try {
    history.replaceState(
      {
        ...history.state,
        experiment: { ...history.state?.experiment, ...changes },
      },
      "",
    );
  } catch {}
}
export default function HeroMotion({ base, links }) {
  const steps = lessons.filter((x) => links[x.id]);
  const [index, setIndex] = useState(0);
  const [values, setValues] = useState({});
  const [autorun, setAutorun] = useState(false);
  const [visible, setVisible] = useState(false);
  const [inside, setInside] = useState(false);
  const [searching, setSearching] = useState(false);
  const [quiet, setQuiet] = useState(true);
  const [still, setStill] = useState(false);
  const [restart, setRestart] = useState(0);
  const [picking, setPicking] = useState(false);
  const chooser = useRef(null);
  const menu = useRef(null);
  useEffect(() => {
    if (!picking) return;
    const dismiss = (e) => {
      if (!menu.current?.contains(e.target)) setPicking(false);
    };
    // WebKit does not always focus buttons tapped on a touch screen.
    const escape = (e) => {
      if (e.key === "Escape") {
        setPicking(false);
        chooser.current?.focus({ preventScroll: true });
      }
    };
    document.addEventListener("keydown", escape);
    for (const name of ["pointerdown", "focusin"])
      document.addEventListener(name, dismiss);
    return () => {
      document.removeEventListener("keydown", escape);
      for (const name of ["pointerdown", "focusin"])
        document.removeEventListener(name, dismiss);
    };
  }, [picking]);
  const host = useRef(null),
    origin = useRef(null),
    progress = useRef(null);
  const item = steps[index] || steps[0];
  const { id, choices } = item;
  const amount = values[id] ?? item.initial ?? choices[0][0];
  const href =
    id === "starvla" ? links[id] : links[id] + "?v=" + amount + "#check";
  const canCycle = autorun && visible && !inside && !searching && !picking;
  const canMove = visible && !quiet && !still && !searching;
  useEffect(() => {
    const media = matchMedia("(prefers-reduced-motion: reduce)");
    const state = history.state?.experiment;
    const stored =
      Number.isInteger(state?.index) && steps[state.index] ? state.index : 0;
    const clean = {};
    for (const l of steps)
      if (l.choices.some(([n]) => n === state?.values?.[l.id]))
        clean[l.id] = state.values[l.id];
    setValues(clean);
    setIndex(stored);
    const prefers = () => media.matches || !!navigator.connection?.saveData;
    setQuiet(prefers());
    setAutorun(!prefers() && !state?.paused);
    setStill(!!state?.paused);
    function reduce() {
      setQuiet(prefers());
      setAutorun(false);
      setStill(true);
    }
    media.addEventListener("change", reduce);
    let nearby = true;
    function visibility() {
      setVisible(nearby && !document.hidden);
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        nearby = entry.isIntersecting && entry.intersectionRatio >= 0.25;
        visibility();
      },
      { threshold: [0, 0.25, 0.65] },
    );
    observer.observe(host.current);
    document.addEventListener("visibilitychange", visibility);
    const check = () =>
      setSearching(!!document.activeElement?.closest("#lookup"));
    check();
    document.addEventListener("focusin", check);
    const defer = () => requestAnimationFrame(check);
    document.addEventListener("focusout", defer);
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", visibility);
      media.removeEventListener("change", reduce);
      document.removeEventListener("focusin", check);
      document.removeEventListener("focusout", defer);
    };
  }, []);
  useEffect(() => {
    if (!canCycle) return;
    const t = performance.now();
    let raf = 0;
    function tick(now) {
      const k = Math.min(1, (now - t) / dwell);
      progress.current?.style.setProperty("--elapsed", String(k));
      if (k < 1) raf = requestAnimationFrame(tick);
      else setIndex((i) => (i + 1) % steps.length);
    }
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      progress.current?.style.setProperty("--elapsed", "0");
    };
  }, [index, canCycle, steps.length, restart]);
  function hold(next = index, v = values) {
    setAutorun(false);
    remember({ index: next, values: v, paused: true });
  }
  function go(n) {
    const next = (n + steps.length) % steps.length;
    if (picking) {
      setPicking(false);
      chooser.current?.focus({ preventScroll: true });
    }
    setIndex(next);
    setStill(false);
    setRestart((x) => x + 1);
    hold(next);
  }
  function pick(value) {
    const next = { ...values, [id]: value };
    setValues(next);
    hold(index, next);
    setStill(true);
  }
  function toggle() {
    if (autorun) {
      hold();
      setStill(true);
    } else {
      setAutorun(true);
      setStill(false);
      setInside(false);
      setRestart((x) => x + 1);
      remember({ index, paused: false });
    }
  }
  const pairs = outcome(id, amount);
  return (
    <section
      id="hands"
      className="theater"
      ref={host}
      data-slide={id}
      data-running={autorun}
      data-advancing={canCycle}
      aria-roledescription="轮播"
      aria-label="动手核查论文"
      onMouseEnter={() => {
        if (matchMedia("(hover:hover)").matches) setInside(true);
      }}
      onMouseLeave={() => setInside(false)}
      onFocusCapture={(e) => {
        if (
          e.target.matches(":focus-visible") &&
          !e.currentTarget.contains(e.relatedTarget)
        )
          hold();
      }}
      onKeyDown={(e) => {
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
          e.preventDefault();
          go(index + (e.key === "ArrowRight" ? 1 : -1));
        }
      }}
      onTouchStart={(e) => {
        origin.current =
          e.touches.length === 1 && !e.target.closest("button,a")
            ? e.touches[0]
            : null;
      }}
      onTouchCancel={() => {
        origin.current = null;
      }}
      onTouchEnd={(e) => {
        const a = origin.current;
        origin.current = null;
        if (!a) return;
        const dx = e.changedTouches[0].clientX - a.clientX;
        if (
          Math.abs(dx) > 54 &&
          Math.abs(dx) > 1.6 * Math.abs(e.changedTouches[0].clientY - a.clientY)
        )
          go(index + (dx < 0 ? 1 : -1));
      }}
    >
      <div className="chapter-bar">
        <div className="lab-title">
          <img
            src={base + "icons/microscope.webp"}
            alt=""
            width="34"
            height="34"
          />
          <span>动手核查</span>
        </div>
        <div className="reel" ref={progress}>
          <button
            className="rotation"
            type="button"
            aria-label={autorun ? "暂停轮播" : "播放轮播"}
            title={autorun ? "暂停轮播" : "播放轮播"}
            onClick={toggle}
          >
            <svg
              viewBox="0 0 16 16"
              fill="currentColor"
              width="14"
              height="14"
              aria-hidden="true"
            >
              {autorun ? (
                <path d="M3 2h3.5v12H3zM9.5 2H13v12H9.5z" />
              ) : (
                <path d="M3 1.8 14 8 3 14.2Z" />
              )}
            </svg>
          </button>
          <button
            type="button"
            id="previous"
            aria-label="上一题"
            onClick={() => go(index - 1)}
          >
            <Arrow back />
          </button>
          <div className="chooser" ref={menu}>
            <button
              type="button"
              className="which"
              id="which"
              ref={chooser}
              onClick={() => setPicking(!picking)}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                  e.preventDefault();
                  setPicking(true);
                  requestAnimationFrame(() =>
                    menu.current
                      ?.querySelector("button[aria-pressed=true]")
                      ?.focus(),
                  );
                }
              }}
              aria-expanded={picking}
              aria-controls="all-lessons"
              aria-label={index + 1 + " / " + steps.length + "，选择题目"}
            >
              {index + 1} / {steps.length}
              <i aria-hidden="true" className="chev" />
            </button>
            <div
              className="filmstrip"
              id="all-lessons"
              hidden={!picking}
              role="group"
              aria-label="选择核查问题"
              onKeyDown={(e) => {
                if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key))
                  return;
                e.preventDefault();
                const list = Array.from(
                  e.currentTarget.querySelectorAll("button"),
                );
                const next =
                  list.indexOf(e.target) + (e.key === "ArrowDown" ? 1 : -1);
                list[
                  e.key === "Home"
                    ? 0
                    : e.key === "End"
                      ? list.length - 1
                      : (next + list.length) % list.length
                ].focus();
              }}
            >
              {steps.map((t, i) => (
                <button
                  type="button"
                  key={t.id}
                  onClick={() => go(i)}
                  aria-pressed={i === index}
                >
                  <span>{i + 1}</span>
                  {t.title}
                </button>
              ))}
            </div>
          </div>
          <button
            type="button"
            id="next"
            aria-label="下一题"
            onClick={() => go(index + 1)}
          >
            <Arrow />
          </button>
        </div>
      </div>

      <div
        className="scene"
        role="group"
        aria-roledescription="幻灯片"
        aria-label={index + 1 + " / " + steps.length + " · " + item.project}
        aria-live={autorun ? "off" : "polite"}
      >
        <div className="story-label">
          <em>{item.project}</em>
        </div>
        <h2>{item.title}</h2>
        <p className="premise">{item.setup}</p>
        <Sheet
          base={base}
          item={item}
          value={amount}
          animate={canMove}
          restart={restart}
        />
        {id !== "starvla" && (
          <div
            className="make-choice"
            role="group"
            aria-label={item.topic + "的取值"}
          >
            {choices.map(([n, label]) => (
              <button
                key={n}
                type="button"
                aria-pressed={n === amount}
                data-preset={n}
                onClick={() => pick(n)}
              >
                {label}
              </button>
            ))}
          </div>
        )}
        <output
          key={id + "-" + amount}
          className="scene-result"
          aria-atomic="true"
        >
          {pairs.map(([k, v], i) => (
            <React.Fragment key={k}>
              {i !== 0 &&
                (id === "starvla" ? (
                  <svg
                    width="56"
                    height="28"
                    viewBox="0 0 60 30"
                    aria-hidden="true"
                    fill="none"
                    stroke="currentColor"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth="2.8"
                  >
                    <path d="M2 21Q27 6 54 16M43 4L56 16 41 22" />
                  </svg>
                ) : (
                  <i aria-hidden="true" />
                ))}
              <span>
                {k}
                <b>{v}</b>
              </span>
            </React.Fragment>
          ))}
        </output>
        <div className="explain-action">
          {id === "starvla" && (
            <button
              type="button"
              className="recalculate"
              aria-pressed={amount === 1}
              aria-controls="printed-mean"
              onClick={() => pick(1 - amount)}
            >
              <svg
                viewBox="0 0 20 20"
                width="17"
                height="17"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.6"
                aria-hidden="true"
              >
                <rect x="3" y="1.5" width="14" height="17" rx="2" />
                <path d="M6 6H14M6 10H8M9 10H11M12 10H14M6 14H8M9 14H11M12 14H14" />
              </svg>
              {amount ? "收起算式" : "看怎么算"}
            </button>
          )}
          <a data-detail href={href} onClick={() => hold()}>
            {id === "starvla" ? "对照原文" : "查看过程"}{" "}
            <span aria-hidden="true">→</span>
          </a>
        </div>
      </div>
    </section>
  );
}
