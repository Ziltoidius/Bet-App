import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  Beaker,
  History,
  SlidersHorizontal,
  ChevronDown,
  ChevronRight,
  Play,
  Pause,
  SkipBack,
  SkipForward,
  RotateCcw,
  Plus,
  Undo2,
  Clock3,
  Flag,
  Goal,
  RectangleVertical,
  ScanEye,
  Download,
  Info,
  ChartNoAxesColumn,
  Radio,
  ShieldCheck,
} from "lucide-react";
import "./style.css";
import { Session, request } from "./session";

const modes = ["Synthetic", "Historical", "Modified replay"];
const stats = {
  total_shots: "Total shots",
  shots_on_target: "Shots on target",
  shots_inside_box: "Shots inside box",
  corners: "Corners",
  yellow_cards: "Yellow cards",
  red_cards: "Red cards",
  fouls: "Fouls",
};
const labels = [
  "Goal over 01",
  "Goal over 03",
  "Trailing favorite",
  "Corners V1",
  "Corners V3",
  "Yellow cards V3",
];
const events = {
  goal: "Goal",
  shot: "Shot off target",
  target: "Shot on target",
  corner: "Corner",
  yellow: "Yellow card",
  red: "Red card",
  foul: "Foul",
};
const words = (s) =>
  s && s === s.toUpperCase() ? s.toLowerCase().replaceAll("_", " ") : s;
const score = (f) => [f.score.home ?? "–", f.score.away ?? "–"].join(" : ");
const status = (s) =>
  ({
    MATCHED: "Matched",
    SKIPPED: "Skipped",
    NEAR: "Near",
    REJECTED: "Rejected",
    BLOCKED: "Blocked",
  })[s] || s;
function Crest({ away }) {
  return (
    <svg className="crest" viewBox="0 0 72 82" aria-hidden="true">
      <path fill="#fff9de" d="M36 2 68 13V40Q68 66 36 80 4 66 4 40V13Z" />
      <path
        fill={away ? "#983945" : "#145650"}
        d="M36 6 64 16V40Q64 63 36 76 8 63 8 40V16Z"
      />
      {away ? (
        <>
          <path
            fill="#ffd28e"
            d="M11 20 36 10 61 20V28L36 18 11 28ZM11 33 36 23 61 33V40L36 30 11 40Z"
          />
          <path
            fill="#fff4d6"
            d="m36 37 4 10 11 1-9 7 3 11-9-6-9 6 3-11-9-7 11-1Z"
          />
        </>
      ) : (
        <>
          <path
            fill="#91e8bc"
            d="M14 19 21 16V60L14 50ZM51 16 58 19V50L51 60ZM32 12H40V69L36 72 32 69Z"
          />
          <path
            stroke="#fff9de"
            strokeWidth="3"
            fill="#145650"
            d="m13 44 13-14 10 10 10-10 13 14-23 16Z"
          />
        </>
      )}
    </svg>
  );
}
function Picker({ label, value, onChange, options }) {
  return (
    <label className="picker">
      <span>{label}</span>
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {Object.entries(options).map(([k, v]) => (
          <option key={k} value={k}>
            {v}
          </option>
        ))}
      </select>
      <ChevronDown size={15} />
    </label>
  );
}
function buildLog(frames) {
  const list = [];
  frames.forEach((f, i) => {
    const prev = frames[i - 1];
    if (
      ["candidate", "armed", "confirmed", "expired", "invalidated"].includes(
        f.action,
      )
    )
      list.push({
        i,
        title: "Opportunity " + f.action,
        detail: words(f.reason),
      });
    if (prev)
      for (const side of ["home", "away"]) {
        for (const [key, name] of Object.entries({
          goals: "Goal",
          corners: "Corner",
          yellow_cards: "Yellow card",
          red_cards: "Red card",
          shots_on_target: "Shot on target",
        })) {
          const val = (row) =>
            key === "goals" ? row.score[side] : row.stats[side][key];
          if (val(prev) != null && val(f) > val(prev))
            list.push({ i, title: name, detail: side });
        }
      }
  });
  return list.reverse();
}
function Monitor({ frame, original }) {
  const [open, setOpen] = useState(null);
  const rules = Object.entries(frame.rules);
  const count = rules.filter(([, v]) => v.status === "MATCHED").length;
  return (
    <section className="panel monitor">
      <div className="heading">
        <h2>
          <Activity />
          Strategy monitor
        </h2>
        <small>
          {count} / {rules.length} matched
        </small>
      </div>
      {rules.map(([id, v], i) => {
        const Icon = [Goal, Goal, ScanEye, Flag, Flag, RectangleVertical][i];
        const before = original?.rules[id].status;
        return (
          <div key={id} className="rule">
            <button
              className="rulebtn"
              onClick={() => setOpen(open === i ? null : i)}
              aria-expanded={open === i}
            >
              <span className={"symbol s" + i}>
                <Icon size={18} />
              </span>
              <span className="rulename">
                {labels[i]}
                <small>{words(v.reason)}</small>
              </span>
              <span className={"tag " + v.status}>{status(v.status)}</span>
              <ChevronRight size={16} className={open === i ? "turned" : ""} />
            </button>
            {before && before !== v.status && (
              <p className="difference">Original · {status(before)}</p>
            )}
            {open === i && (
              <div className="evidence">
                <b>{id}</b>
                <p>{words(v.reason)}</p>
                {v.evidence &&
                  Object.entries(v.evidence).map(([k, x]) => (
                    <div key={k}>
                      {words(k)}
                      <strong>{x ?? "Unknown"}</strong>
                    </div>
                  ))}
              </div>
            )}
          </div>
        );
      })}
      <div className="policy">
        <span>
          <Radio size={18} />
          Goal opportunity
        </span>
        <strong>{frame.action === "skip" ? "Inactive" : frame.action}</strong>
        <small>{words(frame.reason)}</small>
      </div>
    </section>
  );
}
function FixturePicker({ history, id, choose }) {
  const [query, search] = useState("");
  const [open, show] = useState(false);
  const matches = Object.entries(history)
    .filter(([, v]) => v.toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a, b) => a[1].localeCompare(b[1]));
  function select(k) {
    choose(k);
    show(false);
    search("");
  }
  return (
    <div
      className="picker lookup"
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) {
          show(false);
          search("");
        }
      }}
    >
      <span>Fixture</span>
      <input
        aria-label="Find fixture"
        value={open ? query : history[id] || ""}
        placeholder="Search team or fixture ID"
        onFocus={() => show(true)}
        onClick={() => show(true)}
        onChange={(e) => search(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Escape") show(false);
          if (e.key === "Enter" && matches.length) select(matches[0][0]);
        }}
      />
      <ChevronDown size={15} />
      {open && (
        <div className="options">
          {!matches.length && <p>No matching fixtures</p>}
          {matches.map(([k, name]) => (
            <button key={k} onClick={() => select(k)}>
              {name}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
function App({ username, logout }) {
  const [catalog, setCatalog] = useState({ synthetic: {}, history: {} });
  const [mode, setMode] = useState(0),
    [id, setId] = useState("pressure"),
    [favorite, setFavorite] = useState("home");
  const [result, setResult] = useState(null),
    [original, setOriginal] = useState(null),
    [index, seek] = useState(64);
  const [playing, play] = useState(false),
    [speed, setSpeed] = useState("1"),
    [tab, setTab] = useState(0);
  const [side, setSide] = useState("home"),
    [event, setEvent] = useState("goal"),
    [edits, setEdits] = useState([]);
  const [error, setError] = useState(""),
    [loading, setLoading] = useState(false),
    [showInfo, info] = useState(false);
  const download = useRef(null);
  useEffect(() => {
    request("catalog")
      .then(setCatalog)
      .catch(() => setError("Could not load match list."));
  }, []);
  useEffect(() => {
    if (!id) return;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    play(false);
    request("run", {
      signal: controller.signal,
      body: { id, favorite, edits },
    })
      .then((d) => {
        if (d.error) throw Error(d.error);
        if (!controller.signal.aborted) {
          setResult(d);
          if (!edits.length) setOriginal(d);
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [id, favorite, edits]);
  const frames = result?.frames || [],
    last = frames.length - 1,
    pos = Math.min(index, last),
    frame = frames[pos];
  useEffect(() => {
    if (!playing) return;
    if (pos >= last) {
      play(false);
      return;
    }
    const t = setTimeout(() => seek(pos + 1), 1000 / Number(speed));
    return () => clearTimeout(t);
  }, [playing, pos, speed, last]);
  const jump = (i) => {
    play(false);
    seek(Math.max(0, Math.min(i, last)));
  };
  const change = (m, k) => {
    play(false);
    setMode(m);
    setId(k);
    setFavorite(m ? (mode && k === id ? favorite : "unknown") : "home");
    setEdits([]);
    seek(m ? (mode && k === id ? index : 0) : k === "cards" ? 59 : 64);
    setTab(0);
  };
  const history = Object.fromEntries(
    Object.entries(catalog.history).map(([k, v]) => [k, v + " · " + k]),
  );
  const log = buildLog(frames.slice(0, pos + 1));
  const before =
    edits.length && original?.id === id ? original.frames[pos] : null;
  function save() {
    const link = download.current;
    const url = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify(
            { mode: modes[mode], favorite, edits, ...result },
            null,
            2,
          ),
        ],
        { type: "application/json" },
      ),
    );
    link.href = url;
    link.download = "simulation-" + id + ".json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <>
      <header>
        <div className="wrap nav">
          <div className="brand">
            <span className="logo">
              <Activity size={23} strokeWidth={3} />
            </span>
            Touchline
          </div>
          <span className="crumb">/</span>
          <span className="navlabel">Simulation lab</span>
          <div className="local">
            <i />
            Local only
          </div>
          <button className="signout" title={username} onClick={logout}>
            Sign out
          </button>
          <button
            className="icon"
            title="Simulator information"
            onClick={() => info(!showInfo)}
          >
            <Info size={19} />
          </button>
        </div>
      </header>
      <main className="wrap">
        {showInfo && (
          <div className="note">
            Playback advances one stored observation per tick. All changes are
            temporary. Goal decisions use capture time. Cards use the 3.8
            fallback. Corner replay uses saved estimates and quotes; synthetic
            prices are illustrative. No notifications are sent.
          </div>
        )}
        <div className="title">
          <h1>Match simulator</h1>
          <button
            className="outline"
            onClick={save}
            disabled={!frame || loading || !!error}
          >
            <Download size={16} />
            Export trace
          </button>
          <a hidden ref={download} />
        </div>
        <div className="toolbar">
          <div className="tabs">
            {modes.map((m, i) => {
              const Icon = [Beaker, History, SlidersHorizontal][i];
              return (
                <button
                  key={m}
                  className={i === mode ? "active" : ""}
                  onClick={() =>
                    change(
                      i,
                      i ? (mode ? id : Object.keys(history)[0]) : "pressure",
                    )
                  }
                >
                  <Icon size={15} />
                  {m}
                </button>
              );
            })}
          </div>
          {mode ? (
            <FixturePicker
              history={history}
              id={id}
              choose={(k) => change(mode, k)}
            />
          ) : (
            <Picker
              label="Scenario"
              value={id}
              options={catalog.synthetic}
              onChange={(k) => change(mode, k)}
            />
          )}
          <Picker
            label="Favorite"
            value={favorite}
            options={{ home: "Home", away: "Away", unknown: "Unknown" }}
            onChange={(v) => {
              if (
                edits.length &&
                !window.confirm(
                  "Changing the favorite clears your edits. Continue?",
                )
              )
                return;
              setEdits([]);
              setFavorite(v);
            }}
          />
        </div>
        {!id ? (
          <div className="note">
            No local archive. Run the simulator export described in
            frontend/README.md, then restart.
          </div>
        ) : error ? (
          <div className="note">
            {error}{" "}
            <button onClick={() => change(mode, id)}>Reset changes</button>
          </div>
        ) : !frame ? (
          <p>Preparing replay…</p>
        ) : (
          <div className={"layout " + (loading ? "loading" : "")}>
            <div className="column">
              <section className="panel match">
                <div className="pitch">
                  <div className="pitchline" />
                  <div className="matchtop">
                    <span>
                      <i />
                      {mode === 0
                        ? "Synthetic match"
                        : mode === 1
                          ? "Historical match"
                          : "Modified match"}
                    </span>
                    <span>{mode ? "#" + id : catalog.synthetic[id]}</span>
                  </div>
                  <div className="teams">
                    <div>
                      <Crest />
                      <h3>{result.teams[0]}</h3>
                      <small>Home</small>
                    </div>
                    <div className="score">
                      <div>{score(frame)}</div>
                      <span>{frame.minute ?? "–"}′</span>
                      <small>
                        {{
                          "1H": "First half",
                          "2H": "Second half",
                          HT: "Half time",
                          FT: "Full time",
                        }[frame.period] || frame.period}
                      </small>
                    </div>
                    <div>
                      <Crest away />
                      <h3>{result.teams[1]}</h3>
                      <small>Away</small>
                    </div>
                  </div>
                </div>
                <div className="controls">
                  <div className="timeline">
                    <b>{frames[0].minute ?? "–"}′</b>
                    <input
                      type="range"
                      aria-label="Observation"
                      min="0"
                      max={last}
                      value={pos}
                      style={{ "--progress": (100 * pos) / (last || 1) + "%" }}
                      onChange={(e) => jump(+e.target.value)}
                    />
                    <b>{frames[last].minute ?? "–"}′</b>
                  </div>
                  <div className="playbar">
                    <button title="Reset playback" onClick={() => jump(0)}>
                      <RotateCcw size={17} />
                    </button>
                    <div>
                      <button
                        title="Previous observation"
                        onClick={() => jump(pos - 1)}
                        disabled={!pos}
                      >
                        <SkipBack size={18} />
                      </button>
                      <button
                        className="play"
                        title={playing ? "Pause" : "Play"}
                        onClick={() => {
                          if (pos === last) seek(0);
                          play(!playing);
                        }}
                      >
                        {playing ? (
                          <Pause size={18} fill="currentColor" />
                        ) : (
                          <Play size={18} fill="currentColor" />
                        )}
                      </button>
                      <button
                        title="Next observation"
                        onClick={() => jump(pos + 1)}
                        disabled={pos === last}
                      >
                        <SkipForward size={18} />
                      </button>
                    </div>
                    <select
                      aria-label="Playback speed"
                      value={speed}
                      onChange={(e) => setSpeed(e.target.value)}
                    >
                      {["0.5", "1", "2", "5", "10"].map((v) => (
                        <option key={v} value={v}>
                          {v}×
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </section>
              {mode !== 1 && (
                <section className="panel editor">
                  <div className="heading">
                    <h2>
                      <Plus />
                      Add event <small>{frame.minute}′</small>
                    </h2>
                    <button
                      disabled={!edits.length}
                      onClick={() => setEdits(edits.slice(0, -1))}
                    >
                      <Undo2 size={15} />
                      Undo
                    </button>
                  </div>
                  <div className="editrow">
                    <Picker
                      label="Team"
                      value={side}
                      onChange={setSide}
                      options={{ home: result.teams[0], away: result.teams[1] }}
                    />
                    <Picker
                      label="Event"
                      value={event}
                      onChange={setEvent}
                      options={events}
                    />
                    <button
                      className="primary"
                      disabled={loading || edits.length >= 100}
                      onClick={() =>
                        setEdits([...edits, { index: pos, side, kind: event }])
                      }
                    >
                      <Plus size={16} />
                      Apply
                    </button>
                  </div>
                  {!!edits.length && (
                    <div className="editlog">
                      <span>
                        {edits.length} {edits.length === 1 ? "edit" : "edits"} ·
                        Original score {score(before)}
                      </span>
                      <button onClick={() => setEdits([])}>Clear all</button>
                    </div>
                  )}
                </section>
              )}
              <section className="panel lower">
                <div className="subtabs">
                  {["Match stats", "Event log"].map((v, i) => (
                    <button
                      key={v}
                      className={tab === i ? "selected" : ""}
                      onClick={() => setTab(i)}
                    >
                      {i ? (
                        <Clock3 size={16} />
                      ) : (
                        <ChartNoAxesColumn size={16} />
                      )}
                      {v}
                      {i === 1 && <small>{log.length}</small>}
                    </button>
                  ))}
                </div>
                {tab === 0 ? (
                  <div className="stats">
                    {Object.entries(stats).map(([k, v]) => {
                      const a = frame.stats.home[k],
                        b = frame.stats.away[k],
                        max = Math.max(1, a, b);
                      return (
                        <div key={k}>
                          <b>{a ?? "–"}</b>
                          <div>
                            <i style={{ width: (100 * a) / max + "%" }} />
                          </div>
                          <span>{v}</span>
                          <div>
                            <i style={{ width: (100 * b) / max + "%" }} />
                          </div>
                          <b>{b ?? "–"}</b>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="log">
                    {!log.length && <p>No events yet.</p>}
                    {log.map((l, i) => (
                      <button key={i} onClick={() => jump(l.i)}>
                        <b>{frames[l.i].minute}′</b>
                        {l.title}
                        <small>{words(l.detail)}</small>
                        <ChevronRight size={14} />
                      </button>
                    ))}
                  </div>
                )}
              </section>
            </div>
            <aside>
              <Monitor frame={frame} original={before} />
              <div className="safe">
                <ShieldCheck size={17} />
                Isolated replay · No alerts sent
              </div>
            </aside>
          </div>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(
  <Session>
    {(username, logout) => <App username={username} logout={logout} />}
  </Session>,
);
