export function independentCount(evidence) {
  return new Set(
    evidence
      .filter((e) => e.replicated && e.position === "支持")
      .map((e) => e.group),
  ).size;
}

export function compareCases(a, b) {
  return b.updated.localeCompare(a.updated) || b.id.localeCompare(a.id);
}

export function otherCasesForPaper(cases, current) {
  const doi = current.doi?.toLowerCase();
  return cases.filter((c) => {
    if (c.id === current.id) return false;
    if (doi && c.doi) return doi === c.doi.toLowerCase();
    return Boolean(current.paperUrl) && current.paperUrl === c.paperUrl;
  });
}

export function buildCases(data, explain = () => undefined) {
  return data.cases
    .map((c) => {
      const evidence = data.evidence.filter((e) => e.caseId === c.id);
      const events = data.events
        .filter((e) => e.caseId === c.id)
        .sort((a, b) => a.date.localeCompare(b.date));
      const open = c.questions.filter((q) => !q.resolved);
      return {
        ...c,
        explanation: explain(c, evidence),
        evidence,
        events,
        open,
        independent: independentCount(evidence),
        response: evidence.some((e) => e.response) ? "有回应" : "未登记回应",
      };
    })
    .sort(compareCases);
}
