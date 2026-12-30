import { memo, useEffect, useLayoutEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import {
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronDown,
  ChevronLeft,
  Columns2,
  Copy,
  FileText,
  History,
  Layers3,
  Lightbulb,
  List,
  LoaderCircle,
  NotebookPen,
  PanelRightClose,
  Plus,
  Quote,
  RotateCcw,
  ScanSearch,
  Square,
  ThumbsDown,
  ThumbsUp,
  X,
} from "lucide-react";
import "./chat.css";

import { docName, type Doc, type Point } from "./store";
type Props = {
  panelTabs: React.ReactNode;
  docs: Doc[];
  active: Point;
  other: Point | null;
  selection: { text: string; action: "ask" | "explain"; nonce: number } | null;
  onRestore: (a: Point, b: Point | null) => void;
  onClear: () => void;
  onOpen: (p: Point) => void;
  onCompare: (a: Point, b: Point) => void;
  onSave: (p: Point, text: string) => void;
  onHide: () => void;
};
type Source = Point & { title: string; excerpt: string };
const relationNames = {
  same: "동일 개념",
  prerequisite: "선수 개념",
  application: "응용",
  contrast: "대조",
  unknown: "근거 부족으로 판단 보류",
};
type Inspector = {
  relation?: keyof typeof relationNames | null;
  plan: { intent: string; concept: string; query: string };
  concept: string;
  quotes: { term?: string; noun?: string; quote?: string }[];
  candidates: (Source & { scores: number[] })[];
  ms: Record<string, number>;
};
type Question = Point & {
  q: string;
  other: Point | null;
  selection: string;
  scope: string[];
  compare: boolean;
  thread: string;
};
type Turn = Question & {
  answer: string;
  sources: Source[];
  inspector?: Inspector;
  id?: number;
  rating: number;
  at?: string;
  error?: string;
};
type Scope = "all" | "open" | string[];
const newThread = () => crypto.randomUUID();
const same = (a: Point, b: Point) => a.doc === b.doc && a.page === b.page;
const locate = (p: Point): Point => ({ doc: p.doc, page: p.page });
const fileName = (docs: Doc[], p: Point) => docName(docs, p.doc);
const describe = (docs: Doc[], p: Point) =>
  fileName(docs, p) + " · " + p.page + "쪽";

function Spark({ size = 22 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="currentColor"
      aria-hidden
    >
      <path d="M10 3Q10.7 3 10.9 4.3C12 9.8 13.2 11 18.7 12.1Q21.3 13 18.7 13.9C13.2 15 12 16.2 10.9 21.7Q10 24.3 9.1 21.7C8 16.2 6.8 15 1.3 13.9Q-1.3 13 1.3 12.1C6.8 11 8 9.8 9.1 4.3Q9.3 3 10 3Z" />
      <path d="M19 0C20.2 4 20 3.8 24 5C20 6.2 20.2 6 19 10C17.8 6 18 6.2 14 5C18 3.8 17.8 4 19 0Z" />
    </svg>
  );
}

function ScopeMenu({
  docs,
  scope,
  required,
  setScope,
  close,
}: {
  docs: Doc[];
  scope: Scope;
  required: string[];
  setScope: (s: Scope) => void;
  close: () => void;
}) {
  const [chosen, choose] = useState(
    Array.isArray(scope)
      ? scope
      : scope === "all"
        ? docs.map((d) => d.id)
        : required,
  );
  function select(value: Scope) {
    setScope(value);
    close();
  }
  return (
    <div className="fc-pop">
      <strong>답변에 사용할 자료</strong>
      <button onClick={() => select("all")}>
        <Layers3 size={16} />
        전체 자료<span>{docs.length}개</span>
        {scope === "all" && <Check size={16} />}
      </button>
      <button onClick={() => select("open")}>
        <BookOpen size={16} />
        {required.length > 1 ? "열린 자료 두 개" : "현재 자료만"}
        {scope === "open" && <Check size={16} />}
      </button>
      <div className="fc-line" />
      <strong>직접 선택</strong>
      {docs.map((d) => (
        <label key={d.id} title={d.name}>
          <input
            type="checkbox"
            checked={required.includes(d.id) || chosen.includes(d.id)}
            disabled={required.includes(d.id)}
            onChange={(e) =>
              choose(
                e.target.checked
                  ? [...chosen, d.id]
                  : chosen.filter((id) => id !== d.id),
              )
            }
          />
          <span>{d.name}</span>
          {required.includes(d.id) && <small>열린 자료</small>}
        </label>
      ))}
      <button
        className="fc-apply"
        onClick={() => select([...new Set([...required, ...chosen])])}
      >
        선택 적용
      </button>
    </div>
  );
}

function Evidence({
  turn,
  docs,
  onOpen,
}: { turn: Turn } & Pick<Props, "docs" | "onOpen">) {
  const info = turn.inspector;
  if (!info) return null;
  return (
    <div className="fc-inspector">
      <strong>검색에 사용한 자료 {turn.scope.length}개</strong>
      {turn.scope.map((id) => (
        <div key={id}>{fileName(docs, { doc: id, page: 1 })}</div>
      ))}
      <strong>질문 분석 · {info.plan.intent}</strong>
      <div>{info.plan.concept}</div>
      <div>{info.plan.query}</div>
      <strong>근거에서 확인한 개념</strong>
      {info.concept}
      {info.relation && (
        <>
          <strong>두 인용문의 관계 · AI 추정</strong>
          <div>{relationNames[info.relation]}</div>
        </>
      )}
      {info.quotes?.map(
        (item, i) =>
          (item.quote || item.term || item.noun) && (
            <blockquote key={i}>
              [{i + 1}]{" "}
              {(item.term || item.noun) && <b>{item.term || item.noun} </b>}
              {item.quote}
            </blockquote>
          ),
      )}
      {info.candidates.length > 0 && (
        <>
          <strong>검색 후보 · 유사도</strong>
          <div>질문과의 유사도 / 검색어와의 유사도</div>
          {info.candidates.map((c) => (
            <button
              key={c.doc + c.page}
              title={c.excerpt}
              onClick={() => onOpen(locate(c))}
            >
              <span>{describe(docs, c)}</span>
              <b>{c.scores.map((s) => s.toFixed(2)).join(" / ")}</b>
            </button>
          ))}
        </>
      )}
      <strong>처리 시간</strong>
      {Object.entries(info.ms).map(([name, ms]) => (
        <div className="fc-time" key={name}>
          {name}
          <span>{(ms / 1000).toFixed(2)}초</span>
        </div>
      ))}
    </div>
  );
}

const Message = memo(function Message({
  turn: t,
  docs,
  onOpen,
  onCompare,
  onSave,
  pending,
  stage,
  retry,
}: {
  turn: Turn;
  pending: boolean;
  stage: string;
  retry: () => void;
} & Pick<Props, "docs" | "onOpen" | "onCompare" | "onSave">) {
  const [rating, setRating] = useState(t.rating);
  const [detail, setDetail] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");
  const [ratingBusy, setRatingBusy] = useState(false);
  async function rate(value: number) {
    setRatingBusy(true);
    try {
      const response = await fetch(
        "/api/rate/" + t.id + "/" + (rating === value ? 0 : value),
        { method: "POST" },
      );
      if (!response.ok) throw Error();
      setRating((await response.json()).rating);
      setError("");
    } catch {
      setError("평가를 저장하지 못했어요. 다시 시도해 주세요.");
    } finally {
      setRatingBusy(false);
    }
  }
  const refs = t.sources
    .map((s, i) => "[" + (i + 1) + "] " + describe(docs, s))
    .join("\n");
  const note = t.q + "\n\n" + t.answer + "\n\n" + refs;
  async function copy() {
    try {
      await navigator.clipboard.writeText(t.answer + "\n\n" + refs);
      setCopied(true);
      setError("");
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setError("복사 권한을 확인해 주세요.");
    }
  }
  const partner =
    t.other ??
    t.sources.find((s) => s.doc !== t.doc) ??
    t.sources.find((s) => !same(t, s));
  return (
    <article className="fc-turn">
      <button
        className="fc-context"
        title="질문한 페이지 열기"
        onClick={() =>
          t.other ? onCompare(locate(t), t.other) : onOpen(locate(t))
        }
      >
        <span>
          {describe(docs, t)}
          {t.other && " 외 1개"}
        </span>
        <ArrowUpRight size={13} />
      </button>
      <div className="fc-question">
        {t.selection && <blockquote>{t.selection}</blockquote>}
        {t.q}
      </div>
      <div className="fc-author">
        <Spark size={17} />
        Folio AI
      </div>
      {pending && !t.answer && (
        <div className="fc-progress" role="status">
          <LoaderCircle size={15} />
          {stage}
        </div>
      )}
      {t.answer && (
        <div className="fc-answer">
          <Markdown
            skipHtml
            disallowedElements={["img"]}
            components={{
              a: ({ href, children }) => {
                const n = Number(href?.match(/^#folio-(\d+)$/)?.[1]);
                const source = t.sources[n - 1];
                return source ? (
                  <button
                    className="fc-citation"
                    title={describe(docs, source) + "\n" + source.excerpt}
                    onClick={() => onOpen(locate(source))}
                  >
                    {n}
                  </button>
                ) : (
                  <>{children}</>
                );
              },
            }}
          >
            {t.answer.replace(/\[(\d+)\](?!\()/g, "[$1](#folio-$1)")}
          </Markdown>
        </div>
      )}
      {t.error && (
        <div className="fc-error" role="alert">
          {t.error}
          <button onClick={retry}>
            <RotateCcw size={14} />
            다시 시도
          </button>
        </div>
      )}
      {t.sources.length > 0 && (
        <div className="fc-sources">
          <div className="fc-row">
            <strong>참고 자료 {t.sources.length}개</strong>
            {partner && (
              <button onClick={() => onCompare(locate(t), locate(partner))}>
                <Columns2 size={14} />
                나란히 보기
              </button>
            )}
          </div>
          {t.sources.map((s, i) => (
            <div className="fc-source" key={s.doc + s.page}>
              <button title={s.excerpt} onClick={() => onOpen(locate(s))}>
                <b>{i + 1}</b>
                <span>{describe(docs, s)}</span>
              </button>
              {!same(t, s) && (
                <button
                  title="질문한 페이지와 비교"
                  aria-label={describe(docs, s) + " 비교"}
                  onClick={() => onCompare(locate(t), locate(s))}
                >
                  <Columns2 size={14} />
                </button>
              )}
            </div>
          ))}
        </div>
      )}
      {t.id && (
        <div className="fc-tools">
          <button title="답변 복사" aria-label="답변 복사" onClick={copy}>
            {copied ? <Check size={15} /> : <Copy size={15} />}
          </button>
          <button
            title="노트에 저장"
            aria-label="노트에 저장"
            onClick={() => onSave(locate(t), note)}
          >
            <NotebookPen size={16} />
          </button>
          <button
            disabled={ratingBusy}
            title="도움이 됐어요"
            aria-label="도움이 됐어요"
            aria-pressed={rating === 1}
            onClick={() => rate(1)}
          >
            <ThumbsUp size={15} />
          </button>
          <button
            disabled={ratingBusy}
            title="아쉬워요"
            aria-label="아쉬워요"
            aria-pressed={rating === -1}
            onClick={() => rate(-1)}
          >
            <ThumbsDown size={15} />
          </button>
          <button aria-expanded={detail} onClick={() => setDetail(!detail)}>
            <ScanSearch size={14} />
            검색 과정
          </button>
        </div>
      )}
      {error && (
        <div className="fc-error" role="alert">
          {error}
        </div>
      )}
      {detail && <Evidence turn={t} docs={docs} onOpen={onOpen} />}
    </article>
  );
});

function HistoryView({
  docs,
  select,
  close,
}: {
  docs: Doc[];
  select: (t: Turn[]) => void;
  close: () => void;
}) {
  const [list, setList] = useState<Turn[][]>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/history", { signal: controller.signal })
      .then((r) => r.json())
      .then((rows: Turn[]) => {
        const groups = new Map<string, Turn[]>();
        for (const row of rows) {
          const group = groups.get(row.thread) ?? [];
          group.push(row);
          groups.set(row.thread, group);
        }
        setList(
          [...groups.values()].sort(
            (a, b) => b[b.length - 1].id! - a[a.length - 1].id!,
          ),
        );
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });
    return () => controller.abort();
  }, []);
  return (
    <div className="fc-history">
      <button onClick={close}>
        <ChevronLeft size={17} />
        대화 기록
      </button>
      {failed
        ? "기록을 불러오지 못했어요."
        : !list
          ? "기록을 불러오고 있어요."
          : !list.length
            ? "아직 저장된 대화가 없어요."
            : list.map((group) => {
                const last = group[group.length - 1];
                return (
                  <button key={last.thread} onClick={() => select(group)}>
                    <span>{group[0].q}</span>
                    <small>
                      {describe(docs, last)} · 질문 {group.length}개
                    </small>
                    {last.at && (
                      <small>
                        {new Date(
                          last.at.replace(" ", "T") + "Z",
                        ).toLocaleString("ko-KR", {
                          dateStyle: "medium",
                          timeStyle: "short",
                        })}
                      </small>
                    )}
                  </button>
                );
              })}
    </div>
  );
}

export default function Chat({
  docs,
  active,
  other,
  selection,
  onClear,
  onOpen,
  onCompare,
  onSave,
  panelTabs,
  onHide,
  onRestore,
}: Props) {
  const [thread, setThread] = useState<string>(newThread);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [scope, setScope] = useState<Scope>("all");
  const [question, setQuestion] = useState("");
  const [showScope, toggleScope] = useState(false);
  const [showHistory, toggleHistory] = useState(false);
  const [stage, setStage] = useState("");
  const [related, setRelated] = useState<Source[]>([]);
  const [relatedError, setRelatedError] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const feed = useRef<HTMLDivElement>(null);
  const scopeBox = useRef<HTMLDivElement>(null);
  const request = useRef<AbortController | null>(null);
  const follow = useRef(true);
  const handled = useRef<number | null>(null);
  const required = [...new Set([active.doc, ...(other ? [other.doc] : [])])];
  const ids = docs
    .filter(
      (d) =>
        scope === "all" ||
        required.includes(d.id) ||
        (Array.isArray(scope) && scope.includes(d.id)),
    )
    .map((d) => d.id);
  const keys = ids.join(",");
  const busy = !!stage;
  const empty = !turns.length;
  useEffect(() => {
    setRelated([]);
    setRelatedError(false);
    if (!empty || !keys) return;
    const ctrl = new AbortController();
    fetch("/api/related/" + active.doc + "/" + active.page + "?scope=" + keys, {
      signal: ctrl.signal,
    })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((data) => setRelated(data.links.slice(0, 2)))
      .catch(() => {
        if (!ctrl.signal.aborted) setRelatedError(true);
      });
    return () => ctrl.abort();
  }, [active.doc, active.page, keys, empty]);
  useEffect(() => {
    if (!showScope) return;
    const outside = (e: PointerEvent) => {
      if (!scopeBox.current?.contains(e.target as Node)) toggleScope(false);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") toggleScope(false);
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [showScope]);
  useLayoutEffect(() => {
    const el = feed.current;
    if (el && follow.current) el.scrollTop = el.scrollHeight;
  }, [turns, stage, showHistory]);
  useLayoutEffect(() => {
    const el = input.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(125, el.scrollHeight) + "px";
    }
  }, [question, showHistory]);

  async function send(q: string, compare = false, retry?: Turn) {
    if (!q.trim() || request.current) return;
    const payload: Question = retry
      ? {
          ...locate(retry),
          q: retry.q,
          other: retry.other,
          selection: retry.selection,
          thread,
          compare: retry.compare,
          scope: retry.scope,
        }
      : {
          ...locate(active),
          q: q.trim(),
          other: other && locate(other),
          selection: (selection?.text || "").slice(0, 1400),
          thread,
          compare,
          scope: ids,
        };
    const ctrl = new AbortController();
    request.current = ctrl;
    follow.current = true;
    toggleHistory(false);
    toggleScope(false);
    if (!retry) {
      setQuestion("");
      onClear();
    }
    setStage("질문을 읽고 있어요");
    let turn: Turn = { ...payload, sources: [], answer: "", rating: 0 };
    setTurns((prev) => [...prev.filter((row) => row !== retry), turn]);
    function update(part: Partial<Turn>) {
      turn = { ...turn, ...part };
      const next = turn;
      setTurns((prev) => [...prev.slice(0, -1), next]);
    }
    let message = "답변을 받지 못했어요. 연결 상태를 확인해 주세요.";
    try {
      const res = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: ctrl.signal,
      });
      if (!res.ok || !res.body) throw Error();
      const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      for (;;) {
        const chunk = await reader.read();
        buffer += chunk.value ?? "";
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";
        if (chunk.done && buffer) lines.push(buffer);
        for (const line of lines) {
          if (!line.trim()) continue;
          const { type, value } = JSON.parse(line);
          if (type === "stage") setStage(value);
          if (type === "evidence") update(value);
          if (type === "token") update({ answer: turn.answer + value });
          if (type === "done") {
            update(value);
            return;
          }
          if (type === "error") {
            message = value;
            throw Error();
          }
        }
        if (chunk.done) throw Error();
      }
    } catch {
      update({
        error: ctrl.signal.aborted ? "답변 생성을 중지했어요." : message,
      });
    } finally {
      request.current = null;
      setStage("");
    }
  }

  useEffect(() => {
    if (!selection || selection.nonce === handled.current) return;
    toggleHistory(false);
    if (selection.action === "explain" && busy) return;
    handled.current = selection.nonce;
    if (selection.action === "explain")
      void send("선택한 부분을 쉽게 설명해 줘");
    else requestAnimationFrame(() => input.current?.focus());
  }, [selection, busy]);

  function switchTo(rows: Turn[]) {
    const last = rows[rows.length - 1];
    setThread(last?.thread ?? newThread());
    setTurns(rows);
    setQuestion("");
    toggleHistory(false);
    toggleScope(false);
    onClear();
    follow.current = true;
    if (last) {
      setScope(last.scope.length === docs.length ? "all" : last.scope);
      onRestore(locate(last), last.other);
    }
    requestAnimationFrame(() => input.current?.focus());
  }
  const prompts = [
    { icon: List, label: "이 페이지의 핵심만 요약해 줘" },
    { icon: Lightbulb, label: "예시를 들어 쉽게 설명해 줘" },
    ...(ids.length > 1
      ? [
          {
            icon: Columns2,
            label: other
              ? "두 페이지의 공통점과 차이점은?"
              : "다른 자료에서는 어떻게 설명해?",
            compare: true,
          },
        ]
      : []),
  ];
  return (
    <section className="folio-chat" aria-label="Folio AI">
      <div className="fc-header">
        {panelTabs}
        <button
          disabled={busy}
          title="대화 기록"
          aria-label="대화 기록"
          aria-pressed={showHistory}
          onClick={() => toggleHistory(!showHistory)}
        >
          <History size={18} />
        </button>
        <button
          disabled={busy}
          title="새 대화"
          aria-label="새 대화"
          onClick={() => switchTo([])}
        >
          <Plus size={20} />
        </button>
        <button title="AI 패널 닫기" aria-label="AI 패널 닫기" onClick={onHide}>
          <PanelRightClose size={18} />
        </button>
      </div>
      {showHistory ? (
        <HistoryView
          docs={docs}
          select={switchTo}
          close={() => toggleHistory(false)}
        />
      ) : (
        <>
          <div
            className="fc-feed"
            ref={feed}
            onScroll={(e) => {
              const el = e.currentTarget;
              follow.current =
                el.scrollHeight - el.scrollTop - el.clientHeight < 80;
            }}
          >
            {empty ? (
              <div className="fc-empty">
                <h2>
                  {other ? "두 자료를 함께 살펴볼까요?" : "무엇이 궁금한가요?"}
                </h2>
                <p>자료에서 근거를 찾아 출처와 함께 답해요.</p>
                <div className="fc-prompts">
                  {prompts.map(({ icon: Icon, label, compare }) => (
                    <button key={label} onClick={() => send(label, compare)}>
                      <Icon size={17} />
                      {label}
                      <ArrowUpRight size={15} />
                    </button>
                  ))}
                </div>
                {related.length > 0 && (
                  <div className="fc-related">
                    <h3>이 페이지와 연결된 자료</h3>
                    {related.map((source) => (
                      <div className="fc-card" key={source.doc}>
                        <button
                          title={source.excerpt}
                          onClick={() => onOpen(locate(source))}
                        >
                          <i>
                            <FileText size={18} />
                          </i>
                          <span>
                            <b>{source.title || fileName(docs, source)}</b>
                            <small>{describe(docs, source)}</small>
                          </span>
                        </button>
                        <button
                          title="현재 페이지와 나란히 보기"
                          aria-label={describe(docs, source) + " 비교"}
                          onClick={() =>
                            onCompare(locate(active), locate(source))
                          }
                        >
                          <Columns2 size={16} />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
                {relatedError && <p>연결된 자료를 불러오지 못했어요.</p>}
              </div>
            ) : (
              turns.map((turn, i) => (
                <Message
                  key={turn.thread + "-" + i}
                  turn={turn}
                  docs={docs}
                  onOpen={onOpen}
                  onCompare={onCompare}
                  onSave={onSave}
                  pending={busy && i === turns.length - 1}
                  stage={stage}
                  retry={() => send(turn.q, turn.compare, turn)}
                />
              ))
            )}
          </div>
          <div className="fc-footer">
            <div className="fc-composer">
              {selection && (
                <div className="fc-quote">
                  <Quote size={14} />
                  <span title={selection.text}>
                    {selection.text.slice(0, 1400)}
                  </span>
                  <button
                    title="선택 해제"
                    aria-label="선택 해제"
                    onClick={onClear}
                  >
                    <X size={15} />
                  </button>
                </div>
              )}
              <textarea
                rows={1}
                ref={input}
                aria-label="자료에 질문하기"
                maxLength={1200}
                placeholder={
                  selection
                    ? "선택한 부분에 대해 질문하세요"
                    : other
                      ? "두 자료에 대해 질문하세요"
                      : "자료에 대해 질문하세요"
                }
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing
                  ) {
                    e.preventDefault();
                    void send(question);
                  }
                }}
              />
              <div className="fc-row">
                <div ref={scopeBox} className="fc-scope">
                  {showScope && (
                    <ScopeMenu
                      docs={docs}
                      scope={scope}
                      required={required}
                      setScope={setScope}
                      close={() => toggleScope(false)}
                    />
                  )}
                  <button
                    title="답변에 사용할 자료 선택"
                    aria-expanded={showScope}
                    onClick={() => toggleScope(!showScope)}
                  >
                    <Layers3 size={15} />
                    {scope === "all"
                      ? "전체 자료"
                      : scope === "open"
                        ? required.length > 1
                          ? "열린 자료"
                          : "현재 자료"
                        : "선택 자료"}{" "}
                    <span>{ids.length}</span>
                    <ChevronDown size={13} />
                  </button>
                </div>
                {busy ? (
                  <button
                    className="fc-send"
                    title="응답 중지"
                    aria-label="응답 중지"
                    onClick={() => request.current?.abort()}
                  >
                    <Square size={13} fill="currentColor" />
                  </button>
                ) : (
                  <button
                    className="fc-send"
                    title="질문 보내기"
                    aria-label="질문 보내기"
                    disabled={!question.trim()}
                    onClick={() => send(question)}
                  >
                    <ArrowUp size={19} strokeWidth={2.3} />
                  </button>
                )}
              </div>
            </div>
            <small>AI 답변은 원문과 함께 확인해 주세요.</small>
          </div>
        </>
      )}
    </section>
  );
}
