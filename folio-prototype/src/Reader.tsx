import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import {
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Columns2,
  Maximize,
  MessageCircle,
  Minus,
  Plus,
  Sparkles,
} from "lucide-react";
import {
  getDocument,
  GlobalWorkerOptions,
  TextLayer,
  type PDFDocumentProxy,
  type PDFPageProxy,
} from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import "./reader.css";
import ConceptMarks from "./ConceptMarks";
import type { Mark } from "./concepts";

GlobalWorkerOptions.workerSrc = workerUrl;

type SelectionAction = "ask" | "explain" | "save";
type ReaderProps = {
  doc: { id: string; name: string; count: number; course: string };
  page: number;
  onPage: (page: number) => void;
  onSelect: (text: string, action: SelectionAction) => void;
  bookmarked: boolean;
  onBookmark: () => void;
  split: boolean;
  onCompare: () => void;
  marks?: Mark[];
  onConcept?: (id: string) => void;
};

function Tool({
  name,
  children,
  onClick,
  active,
  disabled,
}: {
  name: string;
  children: ReactNode;
  onClick: () => void;
  active?: boolean;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      className={"fr-tool" + (active ? " fr-on" : "")}
      onClick={onClick}
      title={name}
      aria-label={name}
      aria-pressed={active}
      disabled={disabled}
    >
      {children}
    </button>
  );
}

// Each render gets its own canvas, so a cancelled task never paints into its successor.
function draw(
  page: PDFPageProxy,
  width: number,
  host: HTMLDivElement,
  ratio: number,
) {
  const scale = width / page.getViewport({ scale: 1 }).width;
  const viewport = page.getViewport({ scale });
  const canvas = document.createElement("canvas");
  canvas.setAttribute("aria-hidden", "true");
  canvas.width = Math.max(1, Math.round(viewport.width * ratio));
  canvas.height = Math.max(1, Math.round(viewport.height * ratio));
  host.replaceChildren(canvas);
  const task = page.render({
    canvas,
    viewport,
    transform: [ratio, 0, 0, ratio, 0, 0],
  });
  return { task, viewport };
}

function Thumbnail({
  pdf,
  num,
  current,
  go,
}: {
  pdf: PDFDocumentProxy;
  num: number;
  current: boolean;
  go: () => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let stale = false;
    let task: ReturnType<typeof draw>["task"] | undefined;
    pdf
      .getPage(num)
      .then(async (p) => {
        if (stale || !host.current) return;
        task = draw(p, 100, host.current, 1.5).task;
        await task.promise;
      })
      .catch(() => {});
    return () => {
      stale = true;
      task?.cancel();
    };
  }, [pdf, num]);
  return (
    <button
      type="button"
      className={"fr-thumb" + (current ? " fr-current" : "")}
      onClick={go}
      aria-label={num + "쪽으로 이동"}
      aria-current={current ? "page" : undefined}
    >
      <div className="fr-thumb-box" ref={host} />
      <span>{num}</span>
    </button>
  );
}

function Sheet({
  pdfPage,
  width,
  onSelect,
  marks,
  onConcept,
}: {
  pdfPage: PDFPageProxy;
  width: number;
  onSelect: ReaderProps["onSelect"];
  marks?: Mark[];
  onConcept?: ReaderProps["onConcept"];
}) {
  const paper = useRef<HTMLDivElement>(null);
  const picture = useRef<HTMLDivElement>(null);
  const text = useRef<HTMLDivElement>(null);
  const [readyWidth, setReadyWidth] = useState(0);
  const [failure, setFailure] = useState(false);
  const [selection, setSelection] = useState<{
    text: string;
    x: number;
    y: number;
  } | null>(null);
  const native = pdfPage.getViewport({ scale: 1 });
  const scale = width / native.width;
  const height = native.height * scale;

  useLayoutEffect(() => {
    if (!picture.current || !text.current) return;
    let stale = false;
    setSelection(null);
    setFailure(false);
    setReadyWidth(0);
    const { task, viewport } = draw(
      pdfPage,
      width,
      picture.current,
      Math.min(2, devicePixelRatio || 1),
    );
    text.current.replaceChildren();
    const container = text.current;
    let layer: TextLayer | undefined;
    task.promise.catch(() => {
      if (!stale) setFailure(true);
    });
    pdfPage
      .getTextContent()
      .then(async (content) => {
        if (stale) return;
        layer = new TextLayer({
          container,
          textContentSource: content,
          viewport,
        });
        await layer.render();
        if (stale) return;
        // Fallback fonts can render narrower than the source PDF. Batch geometry
        // reads, then align horizontal selection spans to their PDF advances.
        const runs = content.items.filter((item) => "str" in item);
        const corrections = layer.textDivs.map((span, i) => {
          const item = runs[i];
          if (
            !item?.str.trim() ||
            item.str !== span.textContent ||
            span.style.getPropertyValue("--rotate")
          )
            return;
          const rendered = span.getBoundingClientRect().width;
          const ratio = (item.width * viewport.scale) / rendered;
          if (
            ratio < 0.7 ||
            ratio > 1.4 ||
            !Number.isFinite(ratio) ||
            Math.abs(1 - ratio) < 0.01
          )
            return;
          return {
            span,
            scale:
              ratio * (Number(span.style.getPropertyValue("--scale-x")) || 1),
          };
        });
        for (const fix of corrections)
          if (fix) fix.span.style.setProperty("--scale-x", String(fix.scale));
        setReadyWidth(width);
      })
      .catch(() => {});
    return () => {
      stale = true;
      task.cancel();
      layer?.cancel();
    };
  }, [pdfPage, width]);

  useEffect(() => {
    function capture() {
      const range = window.getSelection();
      if (
        !range?.rangeCount ||
        !text.current?.contains(range.anchorNode) ||
        !text.current.contains(range.focusNode) ||
        !paper.current
      ) {
        setSelection(null);
        return;
      }
      const value = range.toString().trim();
      if (!value) {
        setSelection(null);
        return;
      }
      const rect = range.getRangeAt(0).getBoundingClientRect();
      const base = paper.current.getBoundingClientRect();
      const half = Math.min(104, base.width / 2);
      setSelection({
        text: value,
        x: Math.min(
          base.width - half,
          Math.max(half, rect.left + rect.width / 2 - base.left),
        ),
        y:
          rect.top - base.top >= 44
            ? rect.top - base.top - 42
            : rect.bottom - base.top + 5,
      });
    }
    document.addEventListener("selectionchange", capture);
    return () => document.removeEventListener("selectionchange", capture);
  }, []);

  function act(action: SelectionAction) {
    if (selection) onSelect(selection.text, action);
    setSelection(null);
  }
  return (
    <div
      className="fr-sheet"
      ref={paper}
      style={
        {
          width,
          height,
          "--total-scale-factor": scale * pdfPage.userUnit,
        } as CSSProperties
      }
      aria-label={pdfPage.pageNumber + "쪽 본문"}
    >
      <div className="fr-picture" ref={picture} />
      <div ref={text} className="fr-text-layer" />
      {readyWidth === width && text.current && marks?.length && onConcept ? (
        <ConceptMarks
          layer={text.current}
          marks={marks}
          onConcept={onConcept}
        />
      ) : null}
      {failure && (
        <div role="alert" className="fr-status">
          페이지를 표시할 수 없습니다.
        </div>
      )}
      {selection && (
        <div
          className="fr-actions"
          role="toolbar"
          aria-label="선택한 텍스트"
          style={{ left: selection.x, top: selection.y }}
          onMouseDown={(e) => e.preventDefault()}
        >
          <button onClick={() => act("ask")}>
            <MessageCircle />
            질문
          </button>
          <button onClick={() => act("explain")}>
            <Sparkles />
            쉽게 설명
          </button>
          <button onClick={() => act("save")}>
            <Bookmark />
            저장
          </button>
        </div>
      )}
    </div>
  );
}

function ReaderPane({
  doc,
  page,
  onPage,
  onSelect,
  bookmarked,
  onBookmark,
  split,
  onCompare,
  marks,
  onConcept,
}: ReaderProps) {
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [pdfPage, setPdfPage] = useState<PDFPageProxy | null>(null);
  const [error, setError] = useState("");
  const [zoom, setZoom] = useState(1);
  const [entry, setEntry] = useState(String(page));
  const [size, setSize] = useState({ w: 0, h: 0 });
  const stage = useRef<HTMLDivElement>(null);
  const count = pdf?.numPages ?? doc.count;
  useEffect(() => {
    let stale = false;
    const load = getDocument({
      url: "/api/pdf/" + encodeURIComponent(doc.id),
      useSystemFonts: true,
      cMapUrl: "/pdfjs/cmaps/",
      cMapPacked: true,
      standardFontDataUrl: "/pdfjs/standard_fonts/",
      wasmUrl: "/pdfjs/wasm/",
    });
    load.promise
      .then((d) => {
        if (!stale) setPdf(d);
      })
      .catch(() => {
        if (!stale) setError("PDF를 열 수 없습니다.");
      });
    return () => {
      stale = true;
      void load.destroy().catch(() => {});
    };
  }, [doc.id]);
  useEffect(() => {
    let stale = false;
    setEntry(String(page));
    if (pdf) {
      setError("");
      pdf
        .getPage(page)
        .then((p) => {
          if (!stale) setPdfPage(p);
        })
        .catch(() => {
          if (!stale) setError("페이지를 불러올 수 없습니다.");
        });
    }
    if (stage.current) stage.current.scrollTo(0, 0);
    return () => {
      stale = true;
    };
  }, [pdf, page]);
  useLayoutEffect(() => {
    if (!stage.current) return;
    const box = stage.current;
    const update = () => setSize({ w: box.clientWidth, h: box.clientHeight });
    const observer = new ResizeObserver(update);
    observer.observe(box);
    update();
    return () => observer.disconnect();
  }, []);
  const native = pdfPage?.getViewport({ scale: 1 });
  const margin = split || size.w < 410 ? 28 : 52;
  const width = native
    ? Math.max(
        1,
        Math.floor(
          Math.min(
            size.w - margin,
            ((size.h - 36) * native.width) / native.height,
          ) * zoom,
        ),
      )
    : 0;
  const total = Math.min(count, size.w < 340 ? 3 : size.w < 610 ? 5 : 7);
  const start = Math.max(
    1,
    Math.min(count - total + 1, page - Math.floor(total / 2)),
  );
  function commitPage() {
    const n = Number(entry);
    const next =
      entry.trim() && Number.isInteger(n)
        ? Math.min(count, Math.max(1, n))
        : page;
    setEntry(String(next));
    if (next !== page) onPage(next);
  }
  return (
    <section
      className={"fr-reader" + (split ? " fr-split" : "")}
      aria-label={doc.name + " PDF 뷰어"}
    >
      {split && (
        <div className="fr-docname" title={doc.name}>
          {doc.name}
        </div>
      )}
      <div className="fr-toolbar">
        <div className="fr-group fr-pages">
          <Tool
            name="이전 페이지"
            disabled={page <= 1}
            onClick={() => onPage(page - 1)}
          >
            <ChevronLeft />
          </Tool>
          <input
            aria-label="현재 페이지"
            value={entry}
            inputMode="numeric"
            onFocus={(e) => e.target.select()}
            onChange={(e) => setEntry(e.target.value)}
            onBlur={commitPage}
            onKeyDown={(e) => {
              if (e.key === "Enter") e.currentTarget.blur();
            }}
          />
          <span className="fr-pagecount">/ {count}</span>
          <Tool
            name="다음 페이지"
            disabled={page >= count}
            onClick={() => onPage(page + 1)}
          >
            <ChevronRight />
          </Tool>
        </div>
        <i className="fr-rule" />
        <div className="fr-group fr-scale">
          <Tool
            name="축소"
            disabled={zoom <= 0.5}
            onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))}
          >
            <Minus />
          </Tool>
          <span>{Math.round(zoom * 100)}%</span>
          <Tool
            name="확대"
            disabled={zoom >= 3}
            onClick={() => setZoom((z) => Math.min(3, z + 0.25))}
          >
            <Plus />
          </Tool>
        </div>
        <Tool name="페이지 맞춤" onClick={() => setZoom(1)}>
          <Maximize />
        </Tool>
        <div className="fr-group fr-end">
          <Tool
            name={bookmarked ? "북마크 해제" : "페이지 북마크"}
            active={bookmarked}
            onClick={onBookmark}
          >
            <Bookmark fill={bookmarked ? "currentColor" : "none"} />
          </Tool>
          <i className="fr-rule" />
          <Tool
            name={split ? "비교 보기 닫기" : "문서 비교"}
            active={split}
            onClick={onCompare}
          >
            <Columns2 />
            <span>비교</span>
          </Tool>
        </div>
      </div>
      <div
        className="fr-stage"
        ref={stage}
        tabIndex={0}
        aria-label="PDF 페이지"
        onKeyDown={(e) => {
          if (e.target !== e.currentTarget) return;
          if (e.key === "ArrowRight" || e.key === "ArrowLeft")
            e.preventDefault();
          if (e.key === "ArrowRight" && page < count) onPage(page + 1);
          if (e.key === "ArrowLeft" && page > 1) onPage(page - 1);
        }}
      >
        {error ? (
          <div className="fr-status" role="alert">
            {error}
          </div>
        ) : pdfPage?.pageNumber === page && width > 0 ? (
          <Sheet
            key={page}
            pdfPage={pdfPage}
            width={width}
            onSelect={onSelect}
            marks={marks}
            onConcept={onConcept}
          />
        ) : (
          <div className="fr-status" role="status">
            페이지를 불러오는 중…
          </div>
        )}
      </div>
      <nav className="fr-film" aria-label="페이지 미리보기">
        {pdf &&
          Array.from({ length: total }, (_, i) => start + i).map((n) => (
            <Thumbnail
              key={n}
              pdf={pdf}
              num={n}
              current={n === page}
              go={() => onPage(n)}
            />
          ))}
      </nav>
    </section>
  );
}

export default function Reader(props: ReaderProps) {
  return <ReaderPane key={props.doc.id} {...props} />;
}
