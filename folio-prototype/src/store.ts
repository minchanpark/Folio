import { create } from "zustand";
import { persist } from "zustand/middleware";
export type Doc = { id: string; name: string; course: string; count: number };
export function courseName(doc?: Doc) {
  const name = doc?.course?.trim();
  return name && name !== "미분류" && name !== "추가한 자료" ? name : "";
}
export function docName(docs: Doc[], id: string) {
  return docs.find((d) => d.id === id)?.name || "원문 없음";
}
export type Point = { doc: string; page: number };
export type Note = Point & { id: string; text: string };
type Session = {
  tabs: string[];
  current: string;
  positions: Record<string, number>;
  marks: Point[];
  notes: Note[];
  folded: string[];
  patch: (change: Partial<Session>) => void;
};
export const useDesk = create<Session>()(
  persist(
    (set) => ({
      tabs: [],
      current: "",
      positions: {},
      marks: [],
      notes: [],
      folded: [],
      patch: (change) => set(change),
    }),
    { name: "folio-desk-1" },
  ),
);
