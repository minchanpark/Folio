import { useState, useRef, useEffect, useCallback } from "react";
import { createRoot } from "react-dom/client";
import {
  Search,
  ChevronDown,
  ChevronRight,
  Bookmark,
  NotebookPen,
  PanelLeft,
  FolderOpen,
  Folder,
  Plus,
  FileText,
  X,
  ArrowUpRight,
  Sparkles,
  Network,
  PanelRightClose,
  Columns2,
  Trash2,
  LoaderCircle,
  UploadCloud,
  Keyboard,
  ArrowRight,
  Check,
  Paperclip,
} from "lucide-react";
import "@fontsource-variable/inter";
import "@fontsource-variable/source-serif-4";
import "pretendard/dist/web/variable/pretendardvariable.css";
import "./base.css";
import {
  ConceptThread,
  useConnections,
  useMarks,
  LinksPanel,
  Bridge,
  DiscoveryPanel,
} from "./Connections";
import type { Discovery } from "./concepts";
import Reader from "./Reader";
import Chat from "./Chat";
import { courseName, useDesk, type Doc, type Point } from "./store";

type Mode =
  | "search"
  | "notes"
  | "bookmarks"
  | "compare"
  | "shortcuts"
  | "upload"
  | "discovery"
  | null;
type Hit = Point & { text: string };
const same = (a: Point, b: Point) => a.doc === b.doc && a.page === b.page;
const add = (list: string[], ...keys: string[]) =>
  Array.from(new Set([...list, ...keys]));
const PdfIcon = () => (
  <FileText className="pdfIcon" size={16} strokeWidth={1.8} />
);
function App() {
  const { tabs, current, positions, marks, notes, folded, patch } = useDesk();
  const [docs, setDocs] = useState<Doc[]>([]),
    [error, setError] = useState(""),
    [ready, setReady] = useState(false);
  const [side, setSide] = useState(innerWidth >= 1080),
    [chat, setChat] = useState(innerWidth > 750);
  const [panel, setPanel] = useState<"links" | "ai">("links");
  const [choice, choose] = useState<string>();
  const [discovery, setDiscovery] = useState<{
    result: Discovery;
    duplicate: boolean;
  }>();
  const [pair, setPair] = useState<Point | null>(null),
    [focus, setFocus] = useState(false);
  const [sel, setSel] = useState<{
    text: string;
    action: "ask" | "explain";
    nonce: number;
  } | null>(null);
  const [modal, setModal] = useState<Mode>(null),
    [term, setTerm] = useState(""),
    [hits, setHits] = useState<Hit[]>([]);
  const [toast, setToast] = useState(""),
    [loading, setLoading] = useState(""),
    [drag, setDrag] = useState(false);
  const [width, setWidth] = useState(innerWidth);
  const upload = useRef<HTMLInputElement>(null);
  const alertTimer = useRef<number>(0);
  const noteInput = useRef<HTMLTextAreaElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const notify = (msg: string) => {
    setToast(msg);
    clearTimeout(alertTimer.current);
    alertTimer.current = window.setTimeout(() => setToast(""), 3000);
  };
  const load = useCallback(async () => {
    const res = await fetch("/api/library");
    if (!res.ok) throw Error();
    const d: Doc[] = await res.json();
    const s = useDesk.getState();
    const valid = s.tabs.filter((id) => d.some((f) => f.id === id));
    const initial = valid.length ? valid : d.slice(0, 1).map((f) => f.id);
    patch({
      tabs: initial,
      current: initial.includes(s.current) ? s.current : (initial[0] ?? ""),
    });
    setError("");
    setReady(true);
    setDocs(d);
    return d;
  }, [patch]);
  useEffect(() => {
    load().catch(() =>
      setError("자료를 열 수 없습니다. 로컬 서버를 확인해 주세요."),
    );
  }, [load]);
  useEffect(() => {
    const resize = () => {
      if (innerWidth < 1080 && width >= 1080) setSide(false);
      if (innerWidth <= 750 && width > 750) setChat(false);
      setWidth(innerWidth);
    };
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, [width]);
  useEffect(() => {
    setTerm("");
    setHits([]);
    if (!modal) return;
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") setModal(null);
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [modal]);
  useEffect(() => {
    if (modal !== "search" || !term.trim()) {
      setHits([]);
      return;
    }
    const ab = new AbortController();
    const t = setTimeout(
      () =>
        fetch("/api/find?q=" + encodeURIComponent(term.trim()), {
          signal: ab.signal,
        })
          .then((r) => r.json())
          .then(setHits)
          .catch(() => {}),
      150,
    );
    return () => {
      clearTimeout(t);
      ab.abort();
    };
  }, [term, modal]);
  const lookup = (id: string) => docs.find((d) => d.id === id);
  const point = (id: string): Point => ({
    doc: id,
    page: Math.max(1, Math.min(lookup(id)?.count ?? 1, positions[id] || 1)),
  });
  const main = lookup(current);
  const left = main ? point(current) : null;
  const actual = pair && focus ? pair : left;
  const secondary = pair && focus ? left : pair;
  const leftLinks = useConnections(left, docs);
  const rightLinks = useConnections(pair, docs);
  const activeLinks = pair && focus ? rightLinks : leftLinks;
  const common = leftLinks.concepts.filter((c) =>
    rightLinks.concepts.some((r) => r.id === c.id),
  );
  const selected =
    activeLinks.concepts.find((c) => c.id === choice) ??
    activeLinks.concepts.find((c) => common.some((k) => k.id === c.id)) ??
    activeLinks.concepts[0];
  const shared = common.find((c) => c.id === selected?.id) ?? common[0];
  const highlights = shared?.id ?? selected?.id;
  const leftMarks = useMarks(leftLinks.concepts, docs, highlights);
  const rightMarks = useMarks(rightLinks.concepts, docs, highlights);
  const showConcept = (id: string) => {
    choose(id);
    setPanel("links");
    setChat(true);
    if (width < 1080) setSide(false);
  };
  const go = (p: Point) => {
    if (!lookup(p.doc)) {
      notify("원본 파일을 찾을 수 없습니다.");
      return;
    }
    if (pair && p.doc === pair.doc && p.doc !== current) {
      setPair(p);
      setFocus(true);
    } else {
      if (p.doc !== current) setPair(null);
      patch({
        current: p.doc,
        tabs: add(tabs, p.doc),
        positions: { ...positions, [p.doc]: p.page },
      });
      setFocus(false);
    }
    setModal(null);
    setSel(null);
    if (width < 1080) setSide(false);
    if (width <= 750) setChat(false);
  };
  const stopCompare = () => {
    setPair(null);
    setFocus(false);
    setSel(null);
    if (width >= 1220) setSide(true);
  };
  const compare = (a: Point, b: Point) => {
    if (!lookup(a.doc) || !lookup(b.doc)) return;
    patch({
      tabs: add(tabs, a.doc, b.doc),
      current: a.doc,
      positions: {
        ...positions,
        [a.doc]: a.page,
        ...(b.doc !== a.doc ? { [b.doc]: b.page } : {}),
      },
    });
    setPair(b);
    setFocus(false);
    setSel(null);
    setModal(null);
    setSide(false);
    if (width < 1200) setChat(false);
  };
  const showPair = (a: Point, b: Point, id?: string) => {
    choose(id);
    setPanel("links");
    compare({ doc: a.doc, page: a.page }, { doc: b.doc, page: b.page });
  };
  const toggleMark = (p: Point) => {
    const exists = marks.some((x) => same(x, p));
    patch({ marks: exists ? marks.filter((x) => !same(x, p)) : [p, ...marks] });
    notify(exists ? "북마크에서 삭제했습니다." : "북마크에 저장했습니다.");
  };
  const save = (p: Point, text: string) => {
    if (!text.trim()) return;
    patch({
      notes: [{ ...p, id: crypto.randomUUID(), text: text.trim() }, ...notes],
    });
    notify("학습 노트에 저장했습니다.");
  };
  const close = (id: string) => {
    if (tabs.length === 1) return notify("마지막 탭입니다.");
    const next = tabs.filter((t) => t !== id);
    if (id === current || pair?.doc === id) stopCompare();
    patch({
      tabs: next,
      current:
        current === id
          ? next[Math.min(tabs.indexOf(id), next.length - 1)]
          : current,
    });
    setSel(null);
  };
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.defaultPrevented) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setModal("search");
        return;
      }
      if (
        modal ||
        !actual ||
        /INPUT|TEXTAREA|SELECT/.test((e.target as HTMLElement).tagName)
      )
        return;
      if (e.key === "Escape") {
        if (sel) setSel(null);
        else if (pair) stopCompare();
        else if (width < 1080) setSide(false);
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "d") {
        e.preventDefault();
        toggleMark(actual);
      }
      if (
        ["ArrowLeft", "ArrowRight"].includes(e.key) &&
        !e.metaKey &&
        !e.ctrlKey
      ) {
        e.preventDefault();
        const n = Math.min(
          lookup(actual.doc)!.count,
          Math.max(1, actual.page + (e.key === "ArrowLeft" ? -1 : 1)),
        );
        if (focus && pair) setPair({ ...pair, page: n });
        else patch({ positions: { ...positions, [actual.doc]: n } });
        setSel(null);
      }
    };
    document.addEventListener("keydown", k);
    return () => document.removeEventListener("keydown", k);
  });
  useEffect(() => {
    listRef.current
      ?.querySelector(".selected")
      ?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [current, tabs]);
  async function importFile(file: File) {
    if (loading) return;
    if (file.size > 50 * 1024 * 1024)
      return notify("50 MB 이하의 PDF를 선택해 주세요.");
    setModal(null);
    setLoading(file.name);
    try {
      const data = new FormData();
      data.append("file", file);
      const r = await fetch("/api/upload", { method: "POST", body: data });
      const j = await r.json();
      if (!r.ok) throw Error(j.detail);
      await load();
      const s = useDesk.getState();
      patch({ current: j.id, tabs: add(s.tabs, j.id) });
      setPair(null);
      setSel(null);
      setFocus(false);
      setPanel("links");
      choose(undefined);
      if (width < 1080) setSide(false);
      if (width > 750) setChat(true);
      if (j.profiled === false)
        notify(
          "PDF를 저장했어요. 개념 추출이 지연되어 원문에 명시된 연결만 보여 드립니다.",
        );
      if (j.connections) {
        setDiscovery({ result: j.connections, duplicate: j.duplicate });
        setModal("discovery");
      } else
        notify(
          "PDF는 저장됐어요. " +
            (j.connection_error || "연결을 찾지 못했어요."),
        );
    } catch (e) {
      notify(e instanceof Error ? e.message : "추가할 수 없습니다.");
    } finally {
      setLoading("");
    }
  }
  const fileInput = (
    <input
      ref={upload}
      type="file"
      accept="application/pdf"
      hidden
      onChange={(e) => {
        if (e.target.files?.[0]) importFile(e.target.files[0]);
        e.target.value = "";
      }}
    />
  );
  const uploadDrop = (
    <button
      className={"drop " + (drag ? "hovered" : "")}
      disabled={!!loading}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        if (e.dataTransfer.files[0]) importFile(e.dataTransfer.files[0]);
      }}
      onClick={() => upload.current?.click()}
    >
      <UploadCloud size={32} />
      {loading
        ? loading + " · 색인 중…"
        : "PDF를 여기에 놓거나 클릭해 선택하세요."}
      <small>한 번에 한 파일 · 최대 50MB, 500쪽 · 이 기기에 저장</small>
    </button>
  );
  if (ready && !docs.length)
    return (
      <main className="init emptyLibrary">
        <div className="emptyShelf">
          <img width="38" alt="Folio" src="/mark.svg" />
          <h1>첫 PDF를 추가하세요</h1>
          <p>읽거나 함께 비교할 자료를 선택하세요.</p>
          {fileInput}
          {uploadDrop}
          {toast && <p role="status">{toast}</p>}
        </div>
      </main>
    );
  if (!main || !actual || !left)
    return (
      <div className="init">
        <img width="40" src="/mark.svg" />
        {error || "자료를 여는 중…"}
      </div>
    );
  const panelTabs = (
    <nav className="panelTabs" aria-label="학습 도구">
      <button
        aria-pressed={panel === "links"}
        onClick={() => setPanel("links")}
      >
        <Network size={16} />
        연결
        {!!activeLinks.concepts.length && (
          <small>{activeLinks.concepts.length}</small>
        )}
      </button>
      <button aria-pressed={panel === "ai"} onClick={() => setPanel("ai")}>
        <Sparkles size={15} />
        Folio AI
      </button>
    </nav>
  );
  const nav = (
    <aside className="library">
      <div className="brand">
        <img src="/mark.svg" width={31} />
        <strong>Folio</strong>
        <button
          className="deskIcon"
          title="자료함 접기"
          onClick={() => setSide(false)}
        >
          <PanelLeft size={18} />
        </button>
      </div>
      <nav>
        <button onClick={() => setModal("search")}>
          <Search />
          전체 검색<kbd>⌘ K</kbd>
        </button>
        <button onClick={() => setModal("bookmarks")}>
          <Bookmark />
          북마크{marks.length > 0 && <small>{marks.length}</small>}
        </button>
        <button onClick={() => setModal("notes")}>
          <NotebookPen />
          학습 노트{notes.length > 0 && <small>{notes.length}</small>}
        </button>
      </nav>
      <div className="libHead">
        내 자료
        <button
          className="deskIcon"
          title="자료 추가"
          onClick={() => setModal("upload")}
        >
          <Plus size={16} />
        </button>
      </div>
      <div className="tree">
        {Array.from(new Set(docs.map((d) => courseName(d) || "미분류"))).map(
          (group) => {
            const closed = folded.includes(group),
              groupDocs = docs.filter(
                (d) => (courseName(d) || "미분류") === group,
              );
            return (
              <div key={group} className="branch">
                <button
                  className="folder"
                  onClick={() =>
                    patch({
                      folded: closed
                        ? folded.filter((x) => x !== group)
                        : [...folded, group],
                    })
                  }
                >
                  {closed ? (
                    <ChevronRight size={14} />
                  ) : (
                    <ChevronDown size={14} />
                  )}
                  {closed ? <Folder size={17} /> : <FolderOpen size={17} />}{" "}
                  <span title={group}>{group}</span>
                  <small>{groupDocs.length}</small>
                </button>
                {!closed &&
                  groupDocs.map((d) => (
                    <button
                      key={d.id}
                      title={d.name}
                      onClick={() => go(point(d.id))}
                      className={
                        "file " + (d.id === actual.doc ? "current" : "")
                      }
                    >
                      <PdfIcon />
                      <span>{d.name}</span>
                    </button>
                  ))}
              </div>
            );
          },
        )}
      </div>
      {fileInput}
      <button
        className="addPdf"
        disabled={!!loading}
        onClick={() => setModal("upload")}
      >
        {loading ? <LoaderCircle className="spin" /> : <Plus />}
        {loading ? "자료 색인 중" : "PDF 추가"}
      </button>
      <footer>
        <span className="dot" />
        로컬 AI 연결됨
        <button
          className="deskIcon"
          title="단축키"
          onClick={() => setModal("shortcuts")}
        >
          <Keyboard size={18} />
        </button>
      </footer>
    </aside>
  );
  const renderReader = (p: Point, right: boolean) => (
    <div
      className={"pane " + (pair && focus === right ? "focused" : "")}
      onPointerDownCapture={() => {
        if (pair && focus !== right) {
          setFocus(right);
          setSel(null);
        }
      }}
    >
      <Reader
        doc={lookup(p.doc)!}
        page={p.page}
        split={!!pair}
        marks={right ? rightMarks : leftMarks}
        onConcept={(id) => {
          setFocus(right);
          showConcept(id);
        }}
        bookmarked={marks.some((m) => same(p, m))}
        onPage={(n) => {
          if (right) setPair({ ...p, page: n });
          if (!right || pair?.doc !== current)
            patch({ positions: { ...positions, [p.doc]: n } });
          setSel(null);
          setFocus(right);
        }}
        onBookmark={() => toggleMark(p)}
        onCompare={() => (pair ? stopCompare() : setModal("compare"))}
        onSelect={(text, action) => {
          setFocus(right);
          if (action === "save") {
            save(p, text);
            return;
          }
          setPanel("ai");
          setSel({ text: text.slice(0, 1400), action, nonce: Date.now() });
          setChat(true);
        }}
      />
    </div>
  );
  const titles = {
    search: "전체 검색",
    notes: "학습 노트",
    bookmarks: "북마크",
    compare: "함께 볼 자료 선택",
    shortcuts: "키보드 단축키",
    upload: "PDF 추가",
    discovery: discovery?.duplicate
      ? "이미 등록된 자료의 연결"
      : "새 자료의 연결",
  };
  return (
    <div
      className={
        "workspace " +
        (pair ? "splitView " : "") +
        (side ? "leftOpen " : "") +
        (chat ? "chatOpen" : "")
      }
    >
      {side && width < 1080 && (
        <div className="cover" onClick={() => setSide(false)} />
      )}
      {nav}
      <div className="mainCol">
        <div className="tabBar">
          {!side && (
            <button
              className="deskIcon"
              title="자료함 열기"
              onClick={() => setSide(true)}
            >
              <PanelLeft size={19} />
            </button>
          )}
          <div className="tabs" ref={listRef}>
            {tabs.map((t) => (
              <div
                key={t}
                className={
                  "docTab " +
                  (t === current || pair?.doc === t ? "selected" : "")
                }
              >
                <button title={lookup(t)?.name} onClick={() => go(point(t))}>
                  <PdfIcon />
                  <span>{lookup(t)?.name}</span>
                </button>
                <button
                  className="deskIcon"
                  title="탭 닫기"
                  onClick={() => close(t)}
                >
                  <X size={14} />
                </button>
              </div>
            ))}
            <button
              className="deskIcon"
              title="자료 열기"
              onClick={() => setModal("search")}
            >
              <Plus size={18} />
            </button>
          </div>
          {pair && (
            <button className="compareEnd" onClick={stopCompare}>
              <Columns2 size={15} />
              비교 종료
            </button>
          )}
          {!chat && (
            <button className="aiOpen" onClick={() => setChat(true)}>
              {panel === "links" ? (
                <>
                  <Network size={16} />
                  연결
                </>
              ) : (
                <>
                  <Sparkles size={16} />
                  Folio AI
                </>
              )}
            </button>
          )}
        </div>
        {pair && (
          <Bridge
            key={[left.doc, left.page, pair.doc, pair.page].join(":")}
            a={left}
            b={pair}
            left={leftLinks}
            right={rightLinks}
            common={common}
            selected={shared?.id}
            choose={choose}
            docs={docs}
          />
        )}
        <div className="panes">
          {renderReader(left, false)}
          {pair && renderReader(pair, true)}
          {pair && shared && (
            <ConceptThread
              key={[left.doc, left.page, pair.doc, pair.page, shared.id].join(
                ":",
              )}
            />
          )}
        </div>
      </div>
      <div className="chatColumn">
        {panel === "links" && (
          <section className="linksPane" aria-label="연결">
            <div className="fc-header">
              {panelTabs}
              <button
                className="deskIcon"
                title="연결 패널 닫기"
                onClick={() => setChat(false)}
              >
                <PanelRightClose size={18} />
              </button>
            </div>
            <LinksPanel
              active={actual}
              page={activeLinks}
              docs={docs}
              current={selected}
              choose={choose}
              compare={showPair}
              go={go}
              other={secondary}
              ask={(text) => {
                setPanel("ai");
                setSel({ text, action: "ask", nonce: Date.now() });
              }}
            />
          </section>
        )}
        <div hidden={panel !== "ai"} style={{ height: "100%" }}>
          <Chat
            panelTabs={panelTabs}
            docs={docs}
            active={actual}
            other={secondary}
            selection={sel}
            onClear={() => setSel(null)}
            onHide={() => setChat(false)}
            onRestore={(a, b) => {
              if (!lookup(a.doc) || (b && !lookup(b.doc))) {
                notify("기록에 있는 원본 파일을 찾을 수 없습니다.");
                return;
              }
              if (b) compare(a, b);
              else {
                setPair(null);
                patch({
                  current: a.doc,
                  tabs: add(tabs, a.doc),
                  positions: { ...positions, [a.doc]: a.page },
                });
                setFocus(false);
              }
              setChat(true);
            }}
            onSave={save}
            onOpen={go}
            onCompare={compare}
          />
        </div>
      </div>
      {modal && (
        <div
          className="shade"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setModal(null);
          }}
        >
          <section role="dialog" aria-label={titles[modal]} className="dialog">
            <header>
              {titles[modal]}
              <button
                className="deskIcon"
                title="닫기"
                onClick={() => setModal(null)}
              >
                <X size={19} />
              </button>
            </header>
            {modal === "discovery" && discovery && (
              <DiscoveryPanel
                result={discovery.result}
                doc={main}
                docs={docs}
                compare={showPair}
                dismiss={() => {
                  setModal(null);
                  if (width <= 750) setChat(false);
                }}
                review={(c) => {
                  go(c.source);
                  showConcept(c.id);
                }}
              />
            )}
            {modal === "upload" && uploadDrop}
            {modal === "search" && (
              <label className="deskSearch">
                <Search size={18} />
                <input
                  autoFocus
                  placeholder="파일 이름 또는 본문 검색"
                  value={term}
                  onChange={(e) => setTerm(e.target.value)}
                />
              </label>
            )}
            {(modal === "search" || modal === "compare") && (
              <>
                {docs
                  .filter((d) =>
                    modal === "compare"
                      ? d.id !== current
                      : d.name.toLowerCase().includes(term.toLowerCase()),
                  )
                  .map((d) => (
                    <button
                      key={d.id}
                      className="deskResult"
                      onClick={() =>
                        modal === "compare"
                          ? compare(left, point(d.id))
                          : go(point(d.id))
                      }
                    >
                      <PdfIcon />
                      {d.name}
                      <small>
                        {courseName(d) && courseName(d) + " · "}
                        {d.count}쪽
                      </small>
                      <ArrowRight size={15} />
                    </button>
                  ))}
                {modal === "search" && term && (
                  <div className="hitCount">본문 검색 결과 {hits.length}개</div>
                )}
                {modal === "search" &&
                  hits.map((h) => (
                    <button
                      key={h.doc + h.page}
                      className="deskResult searchHit"
                      onClick={() => go(h)}
                    >
                      <small>
                        {lookup(h.doc)?.name} · {h.page}쪽
                      </small>
                      {h.text}
                    </button>
                  ))}
              </>
            )}
            {modal === "notes" && (
              <form
                className="writeNote"
                onSubmit={(e) => {
                  e.preventDefault();
                  save(actual, noteInput.current!.value);
                  noteInput.current!.value = "";
                }}
              >
                <textarea
                  ref={noteInput}
                  placeholder="이 페이지에 메모 남기기"
                  required
                />
                <div>
                  <Paperclip size={14} />
                  {lookup(actual.doc)?.name} · {actual.page}쪽
                  <button>저장</button>
                </div>
              </form>
            )}
            {modal === "bookmarks" && marks.length === 0 && (
              <p>리더에서 북마크를 누르면 이곳에서 다시 열 수 있어요.</p>
            )}
            {(modal === "bookmarks"
              ? marks
              : modal === "notes"
                ? notes
                : []
            ).map((m, i) => (
              <div className="savedLine" key={i}>
                <button className="deskResult searchHit" onClick={() => go(m)}>
                  <small>
                    {lookup(m.doc)?.name || "원문 없음"} · {m.page}쪽{" "}
                    <ArrowUpRight size={14} />
                  </small>
                  {"text" in m ? String(m.text) : ""}
                </button>
                <button
                  title="삭제"
                  className="deskIcon"
                  onClick={() =>
                    modal === "bookmarks"
                      ? toggleMark(m)
                      : patch({ notes: notes.filter((n) => n !== m) })
                  }
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
            {modal === "shortcuts" &&
              [
                ["전체 검색", "⌘ K"],
                ["현재 페이지 북마크", "⌘ D"],
                ["페이지 이동", "←  →"],
                ["창 닫기 · 비교 종료", "Esc"],
              ].map(([title, key]) => (
                <div className="deskResult" key={key}>
                  {title}
                  <kbd>{key}</kbd>
                </div>
              ))}
          </section>
        </div>
      )}
      {(toast || loading) && (
        <div className="notice" role="status">
          {loading ? (
            <LoaderCircle className="spin" size={17} />
          ) : (
            <Check size={16} />
          )}
          {toast || loading + " · 페이지를 분석하고 있어요"}
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
