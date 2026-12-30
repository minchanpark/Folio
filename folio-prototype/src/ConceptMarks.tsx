import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link2 } from "lucide-react";
import type { Mark } from "./concepts";

type Box = { x: number; y: number; w: number; h: number };
type Located = { mark: Mark; boxes: Box[]; badge?: Box };
const overlaps = (a: Box, b: Box) =>
  a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;

function locate(layer: HTMLElement, marks: Mark[]): Located[] {
  const base = layer.parentElement!.getBoundingClientRect();
  const runs: { node: Text; start: number; end: number; box: Box }[] = [];
  let content = "";
  for (const span of layer.querySelectorAll("span:not(.markedContent)")) {
    const node = span.firstChild;
    if (!(node instanceof Text) || !node.length) continue;
    const r = span.getBoundingClientRect();
    const box = { x: r.x - base.x, y: r.y - base.y, w: r.width, h: r.height };
    const last = runs.at(-1)?.box;
    if (
      last &&
      (Math.abs(last.y - box.y) > box.h * 0.4 ||
        box.x > last.x + last.w + box.h * 0.12)
    )
      content += " ";
    runs.push({
      node,
      box,
      start: content.length,
      end: content.length + node.length,
    });
    content += node.data;
  }
  const found: Located[] = [];
  for (const mark of [...marks].sort(
    (a, b) => Number(b.active) - Number(a.active),
  )) {
    if (found.some((f) => f.mark.id === mark.id)) continue;
    const terms = [...new Set(mark.terms)]
      .filter((t) => t.trim())
      .sort((a, b) => b.length - a.length);
    // A definition often contains both the short form and expansion.
    // Link the entire expression, including the acronym that students click.
    const forms = terms.flatMap((t) =>
      terms
        .filter((u) => u !== t && u.length <= 10)
        .flatMap((u) => [t + " (" + u + ")", u + " (" + t + ")"]),
    );
    term: for (const term of [...forms, ...terms]) {
      const pattern = term
        .trim()
        .split(/[\s\-‐‑–]+/u)
        .map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
        .join("[\\s\\-‐‑–]+");
      if (!pattern) continue;
      for (const match of content.matchAll(new RegExp(pattern, "giu"))) {
        const i = match.index!,
          end = i + match[0].length;
        // Match complete words and abbreviations.
        if (
          (/[a-z0-9]/i.test(term[0]) &&
            /[a-z0-9]/i.test(content[i - 1] || "")) ||
          (/[a-z0-9]/i.test(term.at(-1)!) &&
            /[a-z0-9]/i.test(content[end] || ""))
        )
          continue;
        const boxes: Box[] = [];
        for (const run of runs) {
          if (run.end <= i || run.start >= end) continue;
          const range = document.createRange();
          range.setStart(run.node, Math.max(0, i - run.start));
          range.setEnd(run.node, Math.min(run.node.length, end - run.start));
          for (const r of range.getClientRects()) {
            if (r.width < 1 || r.height < 1) continue;
            const box = {
              x: r.x - base.x,
              y: r.y - base.y,
              w: r.width,
              h: r.height,
            };
            const last = boxes.at(-1);
            if (
              last &&
              Math.abs(last.y - box.y) < 2 &&
              Math.abs(box.x - last.x - last.w) < 4
            ) {
              last.w = box.x + box.w - last.x;
            } else boxes.push(box);
          }
        }
        if (
          !boxes.length ||
          found.some((f) =>
            boxes.some((b) => f.boxes.some((prev) => overlaps(b, prev))),
          )
        )
          continue;
        const tail = boxes[boxes.length - 1];
        const badge = {
          x: tail.x + tail.w + Math.max(6, tail.h * 0.35),
          y: tail.y + (tail.h - 14) / 2,
          w: 24,
          h: 14,
        };
        const clear =
          badge.x + badge.w <= base.width - 2 &&
          !runs.some((run) => overlaps(badge, run.box)) &&
          !found.some((f) => f.badge && overlaps(f.badge, badge));
        found.push({ mark, boxes, badge: clear ? badge : undefined });
        break term;
      }
    }
  }
  return found;
}

export default function ConceptMarks({
  layer,
  marks,
  onConcept,
}: {
  layer: HTMLElement;
  marks: Mark[];
  onConcept: (id: string) => void;
}) {
  const [items, setItems] = useState<Located[]>([]);
  const [hover, setHover] = useState<string | null>(null);
  const [focus, setFocus] = useState<string | null>(null);
  const tip = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    setItems(locate(layer, marks));
  }, [layer, marks]);
  useEffect(() => {
    const paper = layer.parentElement!;
    function hit(event: MouseEvent) {
      const rect = paper.getBoundingClientRect();
      const x = event.clientX - rect.x,
        y = event.clientY - rect.y;
      return items.find(({ boxes }) =>
        boxes.some(
          (b) => x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h,
        ),
      );
    }
    function move(event: PointerEvent) {
      const target = event.target as Element;
      if (tip.current?.contains(target) || target.closest(".fr-mark-button"))
        return;
      const hovered = !event.buttons && hit(event);
      setHover(hovered ? hovered.mark.id : null);
    }
    function leave() {
      setHover(null);
    }
    function click(event: MouseEvent) {
      if (
        !(event.target instanceof Element) ||
        !layer.contains(event.target) ||
        !window.getSelection()?.isCollapsed ||
        event.detail > 1
      )
        return;
      const item = hit(event);
      if (item) {
        onConcept(item.mark.id);
        setHover(null);
      }
    }
    paper.addEventListener("pointermove", move);
    paper.addEventListener("pointerleave", leave);
    paper.addEventListener("click", click);
    return () => {
      paper.removeEventListener("pointermove", move);
      paper.removeEventListener("pointerleave", leave);
      paper.removeEventListener("click", click);
    };
  }, [items, layer, onConcept]);
  const selected = items.find((f) => f.mark.id === (hover || focus));
  const anchor = selected?.boxes[0];
  const w = layer.clientWidth;
  return (
    <div className="fr-concepts">
      {items.map(({ mark, boxes, badge }) => {
        const point = badge || boxes[0];
        return (
          <div
            key={mark.id}
            className={
              "fr-concept fr-tint-" +
              mark.color +
              (mark.active ? " fr-concept-active" : "")
            }
            data-concept-id={mark.id}
          >
            {boxes.map((b, i) => (
              <i
                key={i}
                className="fr-concept-line"
                style={{ left: b.x, top: b.y, width: b.w, height: b.h }}
              />
            ))}
            <button
              type="button"
              className={"fr-mark-button" + (badge ? "" : " fr-mark-key")}
              style={{
                left: point.x,
                top: point.y,
                width: point.w,
                height: point.h,
              }}
              aria-label={
                mark.label + " · 연결된 다른 자료 " + mark.count + "개 보기"
              }
              onFocus={() => setFocus(mark.id)}
              onBlur={() => setFocus(null)}
              onPointerEnter={() => setHover(mark.id)}
              onClick={() => {
                setHover(null);
                onConcept(mark.id);
              }}
            >
              {badge && (
                <>
                  <Link2 aria-hidden="true" />
                  {mark.count}
                </>
              )}
            </button>
          </div>
        );
      })}
      {selected && anchor && (
        <div
          ref={tip}
          role="tooltip"
          className={"fr-concept-tip fr-tint-" + selected.mark.color}
          style={{
            left: Math.max(4, Math.min(anchor.x, w - Math.min(218, w - 8) - 4)),
            top: anchor.y > 80 ? anchor.y : anchor.y + anchor.h,
            width: Math.min(218, w - 8),
            transform: anchor.y > 80 ? "translateY(-100%)" : undefined,
          }}
        >
          <button
            type="button"
            tabIndex={-1}
            aria-label={selected.mark.label + " 연결 보기"}
            onClick={() => onConcept(selected.mark.id)}
          >
            <span>
              <Link2 />
              {selected.mark.label}
            </span>
            <small>다른 자료 {selected.mark.count}개</small>
          </button>
          {selected.mark.hint && <p>{selected.mark.hint}</p>}
        </div>
      )}
    </div>
  );
}
