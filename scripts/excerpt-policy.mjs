// Freeze the pre-excerpt submissions and reader mappings at the same commit.
// Advance only when checking the final integration tree, never on later builds.
import { execFileSync } from "node:child_process";

export const baseline = "1a342d925f35b1560e402cc3b51604f435fea162";
function git(root, args, input) {
  return execFileSync("git", ["-C", root, ...args], {
    input,
    encoding: "utf8",
    stdio: ["pipe", "pipe", "pipe"],
    env: {
      ...process.env,
      GIT_NO_LAZY_FETCH: "1",
      GIT_NO_REPLACE_OBJECTS: "1",
    },
  });
}

function bundle(path) {
  const [, folder, file] = path.split("/");
  return file ? "submissions/" + folder + "/README.md" : path;
}

// Hash the working files (not the index). Quote paths for Git and avoid
// Windows command-line limits even when all text files have CRLF endings.
function mismatches(root, files, previous, filters) {
  if (!files.length) return [];
  const hashes = git(
    root,
    ["hash-object", "--stdin-paths", ...filters],
    files.map((path) => JSON.stringify(path) + "\n").join(""),
  )
    .trimEnd()
    .split(/\r?\n/);
  return files.filter((path, i) => hashes[i] !== previous.get(path));
}

export function unchanged(paths, previous, root = ".") {
  const tracked = [...paths].filter((path) => previous.has(path));
  // Some old outputs were committed as CRLF. Keep exact matches first,
  // then let Git apply the path's clean rules to checkout-only differences.
  const raw = mismatches(root, tracked, previous, ["--no-filters"]);
  const result = new Set(tracked.map(bundle));
  for (const path of mismatches(root, raw, previous, []))
    result.delete(bundle(path));
  for (const path of paths)
    if (!previous.has(path)) result.delete(bundle(path));
  for (const path of previous.keys())
    if (!paths.has(path)) result.delete(bundle(path));
  return result;
}

export function historicalFiles(paths) {
  const snapshot = git(".", ["ls-tree", "-rz", baseline, "--", "submissions/"]);
  const previous = new Map();
  for (const row of snapshot.split("\0").filter(Boolean)) {
    const tab = row.indexOf("\t");
    previous.set(row.slice(tab + 1), row.slice(0, tab).split(" ")[2]);
  }
  return unchanged(paths, previous);
}

export function baselineJson(path, root = ".") {
  return JSON.parse(git(root, ["cat-file", "blob", baseline + ":" + path]));
}
