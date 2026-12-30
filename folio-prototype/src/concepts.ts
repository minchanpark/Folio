import type { Point } from "./store";
export type Mark = {
  id: string;
  label: string;
  terms: string[];
  count: number;
  active: boolean;
  color: "green" | "purple" | "amber";
  hint: string;
};
export type Hit = Point & { title: string; excerpt: string };
export type Concept = {
  id: string;
  label: string;
  terms: string[];
  count: number;
  source: Hit;
  targets: Hit[];
};
export type Discovery = {
  documents: number;
  courses: number;
  concepts: Concept[];
};
