export function searchText(record) {
  const values = new Set();
  function collect(value) {
    if (typeof value === "string" || typeof value === "number")
      values.add(String(value).toLowerCase());
    else if (value && typeof value === "object")
      Object.values(value).forEach(collect);
  }
  collect(record);
  // A single-line query should never match across two fields.
  return [...values].join("\n");
}
