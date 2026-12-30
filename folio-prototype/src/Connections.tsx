import { useRef, useEffect, useMemo, useState } from "react";
import {
  ArrowUpRight,
  Columns2,
  Link2,
  Network,
  FileText,
  Sparkles,
  ChevronDown,
  ArrowRight,
  LoaderCircle,
} from "lucide-react";
import type { Concept, Discovery, Hit, Mark } from "./concepts";
import { courseName, docName, type Doc, type Point } from "./store";
import "./connections.css";

type Result = {
  key: string;
  concepts: Concept[];
  similar: Hit[];
  error?: boolean;
};
const empty: Concept[] = [];
export function useConnections(p: Point | null, docs: Doc[]) {
  const scope = docs.map((d) => d.id).join(",");
  const key = p ? p.doc + "/" + p.page + "?scope=" + scope : "";
  const [result, update] = useState<Result>();
  useEffect(() => {
    if (!key) return;
    const ctrl = new AbortController();
    async function get(route: string) {
      const res = await fetch("/api/" + route + "/" + key, {
        signal: ctrl.signal,
      });
      if (!res.ok) throw Error();
      return res.json();
    }
    (async () => {
      const { concepts } = await get("concepts");
      const similar = concepts.length ? [] : (await get("related")).links;
      if (!ctrl.signal.aborted) update({ key, concepts, similar });
    })().catch(() => {
      if (!ctrl.signal.aborted)
        update({ key, concepts: [], similar: [], error: true });
    });
    return () => ctrl.abort();
  }, [key]);
  return result?.key === key
    ? { ...result, loading: false }
    : { key, concepts: empty, similar: [], loading: !!key, error: false };
}

type PageLinks = ReturnType<typeof useConnections>;
function caption(docs: Doc[], p: Point) {
  const d = docs.find((d) => d.id === p.doc);
  return (courseName(d) || docName(docs, p.doc)) + " · " + p.page + "쪽";
}

export function useMarks(items: Concept[], docs: Doc[], selected?: string) {
  return useMemo(
    () =>
      items.map((c, i): Mark => ({
        id: c.id,
        label: c.label,
        count: c.count,
        terms: c.terms,
        active: c.id === selected,
        color: c.id === selected ? "green" : i % 2 ? "purple" : "amber",
        hint:
          c.targets
            .slice(0, 2)
            .map((t) => caption(docs, t))
            .join("  /  ") + (c.count > 2 ? " 외 " + (c.count - 2) + "개" : ""),
      })),
    [items, docs, selected],
  );
}

function Quote({ hit, concept }: { hit: Hit; concept?: Concept }) {
  let text = hit.excerpt.replace(/\s+/g, " ").trim();
  if (
    text.startsWith(hit.title) &&
    text.length - hit.title.length > 40 &&
    (!concept ||
      concept.terms.some((t) =>
        text.slice(hit.title.length).toLowerCase().includes(t.toLowerCase()),
      ))
  )
    text = text.slice(hit.title.length).replace(/^[\s•♦]+/, "");
  if (!concept) return <>{text}</>;
  const terms = concept.terms.map((t) =>
    t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"),
  );
  const parts = text.split(
    new RegExp("(?<![a-z0-9])(" + terms.join("|") + ")(?![a-z0-9])", "gi"),
  );
  return (
    <>{parts.map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part))}</>
  );
}

type ShowPair = (a: Point, b: Point, id?: string) => void;

function Branches({
  item,
  docs,
  compare,
}: {
  item: Concept;
  docs: Doc[];
  compare: ShowPair;
}) {
  const subset = item.targets.slice(0, 3);
  return (
    <div className="branchMap">
      <b>
        <Link2 size={15} />
        {item.label}
      </b>
      <svg aria-hidden viewBox="0 0 300 32" preserveAspectRatio="none">
        {subset.map((t, i) => {
          const x = ((i + 0.5) * 300) / subset.length;
          return (
            <g key={t.doc}>
              <path
                d={`M150 0 C150 21 ${x} 10 ${x} 29`}
                fill="none"
                stroke="#76a493"
                strokeWidth="1.4"
              />
              <circle cx={x} cy={29} r="2.7" fill="#48816e" />
            </g>
          );
        })}
      </svg>
      <div>
        {subset.map((t) => (
          <button
            key={t.doc}
            title={docName(docs, t.doc) + " · " + t.page + "쪽 비교"}
            onClick={() => compare(item.source, t, item.id)}
          >
            <FileText size={13} />
            <span>{caption(docs, t)}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

export function LinksPanel({
  active,
  page,
  docs,
  current,
  choose,
  compare,
  go,
  ask,
  other,
}: {
  active: Point;
  page: PageLinks;
  docs: Doc[];
  current?: Concept;
  choose: (id: string) => void;
  compare: ShowPair;
  go: (p: Point) => void;
  ask: (text: string) => void;
  other: Point | null;
}) {
  const { loading, error, concepts, similar } = page;
  const targets = current?.targets ?? similar;
  if (loading || error)
    return (
      <div className="linkStatus" role="status">
        {loading ? (
          <>
            <LoaderCircle className="spin" size={18} />
            연결을 찾고 있어요
          </>
        ) : (
          "자료를 확인할 수 없어요. 로컬 서버와 원본 파일을 확인해 주세요."
        )}
      </div>
    );
  return (
    <div className="linkBody">
      <div className="linkScroll" key={page.key}>
        {current ? (
          <>
            <div className="linkHeading">
              이 페이지의 개념 <small>{concepts.length}</small>
            </div>
            <div className="linkChips">
              {concepts.map((c) => (
                <button
                  key={c.id}
                  aria-pressed={c === current}
                  onClick={() => choose(c.id)}
                >
                  {c.label}
                  <small>{c.count}</small>
                </button>
              ))}
            </div>
            <Branches item={current} docs={docs} compare={compare} />
          </>
        ) : (
          <div className="linkStatus">
            <Network size={26} />이 페이지에서 다른 자료와 겹치는 개념을 찾지
            못했어요.
          </div>
        )}
        {!!targets.length && (
          <div className="linkHeading">
            {current ? "연결된 자료" : "문맥이 비슷한 자료"}
            <small>{targets.length}</small>
          </div>
        )}
        {targets.map((t) => {
          const open = other?.doc === t.doc && other.page === t.page;
          return (
            <article className="linkCard" key={t.doc}>
              <div className="linkMeta">
                <FileText size={13} />
                <span title={docName(docs, t.doc)}>{docName(docs, t.doc)}</span>
                <small>{t.page}쪽</small>
              </div>
              <strong title={t.title}>{t.title}</strong>
              <p>
                <Quote hit={t} concept={current} />
              </p>
              <div className="linkActions">
                <button
                  onClick={() => {
                    if (current) choose(current.id);
                    go(t);
                  }}
                >
                  원문 열기
                  <ArrowUpRight size={13} />
                </button>
                <button
                  className="openPair"
                  disabled={open}
                  onClick={() => compare(active, t, current?.id)}
                >
                  <Columns2 size={14} />
                  {open ? "비교 중" : "나란히 보기"}
                </button>
              </div>
            </article>
          );
        })}
      </div>
      {current && (
        <div className="askLink">
          <button onClick={() => ask(current.label)}>
            <Sparkles size={15} />
            <span>{current.label}</span>에 대해 질문하기
          </button>
        </div>
      )}
    </div>
  );
}

export function Bridge({
  left,
  right,
  common,
  selected,
  choose,
  docs,
  a,
  b,
}: {
  left: PageLinks;
  right: PageLinks;
  common: Concept[];
  selected?: string;
  choose: (id: string) => void;
  docs: Doc[];
  a: Point;
  b: Point;
}) {
  const [pinned, pin] = useState(false);
  const item = common.find((c) => c.id === selected) ?? common[0];
  const match = right.concepts.find((c) => c.id === item?.id);
  function side(p: Point, hit?: Hit) {
    const title = hit?.title || docName(docs, p.doc);
    return (
      <div className="bridgeSide">
        <small>{caption(docs, p)}</small>
        <b title={title}>{title}</b>
      </div>
    );
  }
  return (
    <section className="bridge" aria-label="두 원문의 공통 개념">
      {side(a, item?.source)}
      <i />
      {item ? (
        <div className="bridgeChip">
          <button
            type="button"
            aria-pressed={pinned}
            title={pinned ? "연결선 고정 해제" : "두 원문의 연결선 고정"}
            onClick={() => pin(!pinned)}
          >
            <Link2 size={15} />
            <span>{item.label}</span>
          </button>
          {common.length > 1 && (
            <label>
              <ChevronDown size={14} />
              <select
                aria-label="공통 개념 선택"
                value={item.id}
                onChange={(e) => choose(e.target.value)}
              >
                {common.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      ) : (
        <small>
          {left.loading || right.loading
            ? "연결 확인 중"
            : left.error || right.error
              ? "연결 확인 실패"
              : "공통 개념 미확인"}
        </small>
      )}
      <i />
      {side(b, match?.source)}
    </section>
  );
}

export function DiscoveryPanel({
  result,
  doc,
  docs,
  compare,
  dismiss,
  review,
}: {
  result: Discovery;
  doc: Doc;
  docs: Doc[];
  compare: ShowPair;
  dismiss: () => void;
  review: (c: Concept) => void;
}) {
  const { concepts, documents, courses } = result;
  return (
    <div className="discovery">
      <div className="discoverySummary">
        <Network size={24} />
        <b>{doc.name}</b>
        <span>
          {documents ? (
            <>
              {courses > 0 && courses + "개 과목 · "}기존 자료 {documents}개와
              개념 {concepts.length}개가 겹쳐요.
            </>
          ) : (
            "다른 자료와 겹치는 개념을 아직 찾지 못했어요."
          )}
        </span>
      </div>
      <div className="discoveryList">
        {concepts.map((c) => {
          const t = c.targets[0];
          return (
            <div key={c.id}>
              <button
                onClick={() => review(c)}
                title="이 개념의 모든 연결 보기"
              >
                <b>
                  {c.label} <small>{c.count}</small>
                </b>
                <span>
                  {c.source.page}쪽 <ArrowRight size={12} />{" "}
                  {docName(docs, t.doc)} · {t.page}쪽{" "}
                  {c.count > 1 && " 외 " + (c.count - 1) + "개"}
                </span>
              </button>
              <button
                className="openPair"
                onClick={() => compare(c.source, t, c.id)}
              >
                <Columns2 size={15} />
                나란히 보기
              </button>
            </div>
          );
        })}
      </div>
      <button className="finishUpload" onClick={dismiss}>
        자료 읽기
        <ArrowRight size={16} />
      </button>
    </div>
  );
}

// Anchor the line to the rendered PDF ranges, including after independent zoom/scroll.
export function ConceptThread() {
  const svg = useRef<SVGSVGElement>(null);
  const [line, setLine] = useState<{
    x: number;
    y: number;
    u: number;
    v: number;
    path: string;
  }>();
  useEffect(() => {
    const el = svg.current!,
      host = el.parentElement!;
    const panes = Array.from(host.querySelectorAll<HTMLElement>(".pane"));
    function measure() {
      const base = el.getBoundingClientRect();
      const vertical = panes[1].offsetTop > panes[0].offsetTop;
      const anchors = panes.map((pane, i) => {
        const lines = pane.querySelectorAll<HTMLElement>(
          ".fr-concept-active .fr-concept-line",
        );
        const rect = lines[i ? 0 : lines.length - 1]?.getBoundingClientRect();
        const stage = pane.querySelector(".fr-stage")?.getBoundingClientRect();
        if (!rect || !stage) return;
        const x = vertical ? rect.right : i ? rect.left : rect.right;
        const y = rect.bottom;
        if (
          x < stage.left ||
          x > stage.right ||
          y < stage.top ||
          y > stage.bottom
        )
          return;
        return { x: x - base.x, y: y - base.y };
      });
      if (!anchors[0] || !anchors[1]) {
        setLine(undefined);
        return;
      }
      const { x, y } = anchors[0],
        { x: u, y: v } = anchors[1];
      const cx = (x + u) / 2,
        edge = base.width - 9;
      const path = vertical
        ? `M${x} ${y} Q${edge} ${y} ${edge} ${y + 22} V${v - 22} Q${edge} ${v} ${u} ${v}`
        : `M${x} ${y} C${cx} ${y} ${cx} ${v} ${u} ${v}`;
      setLine((prev) => (prev?.path === path ? prev : { x, y, u, v, path }));
    }
    let frame = 0;
    const schedule = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(measure);
    };
    const sizes = new ResizeObserver(schedule),
      changes = new MutationObserver(schedule);
    for (const pane of panes) {
      sizes.observe(pane);
      changes.observe(pane, {
        childList: true,
        attributes: true,
        subtree: true,
        attributeFilter: ["style", "class"],
      });
    }
    host.addEventListener("scroll", schedule, true);
    schedule();
    return () => {
      sizes.disconnect();
      changes.disconnect();
      host.removeEventListener("scroll", schedule, true);
      cancelAnimationFrame(frame);
    };
  }, []);
  return (
    <svg aria-hidden className="threadLine" ref={svg}>
      {line && (
        <g fill="none" stroke="#13775b" strokeWidth="2">
          <path d={line.path} stroke="white" strokeWidth="4" opacity=".85" />
          <path d={line.path} strokeDasharray="5 4" strokeLinecap="round" />
          <circle cx={line.x} cy={line.y} r="4" fill="white" />
          <circle cx={line.u} cy={line.v} r="4" fill="white" />
        </g>
      )}
    </svg>
  );
}
