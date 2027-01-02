import { cases, link } from "./lib";
import { lessons } from "./labStories.mjs";
import { editions } from "./revisions.mjs";

// Both the home carousel and /lab/ must lead to the same registered evidence.
const chapter = editions["EVT-000160"];
export const lab = lessons.map((lesson) => {
  const table = lesson.id === "starvla";
  const record = cases.find((c) =>
    table
      ? c.evidence.some((e) => e.id === chapter.evidence)
      : c.explanation?.demo === lesson.id,
  );
  if (!record) throw new Error("找不到互动核查对应的案件 " + lesson.id);
  return {
    ...lesson,
    caseId: record.id,
    href: link(record.id) + (table ? "#" + chapter.evidence : "#story"),
  };
});
