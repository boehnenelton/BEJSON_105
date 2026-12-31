// @bejson:mod id=bejson_path_guard
/**
 * Library:         lib_bejson_Core_bejson_path_guard.ts
 * Family:          Core
 * Description:     Path confinement guard preventing root escape, symlink traversal, and null-byte injection in TypeScript.
 * Version:         1.1.0
 * Release_Version: 350
 * Date:            2026-12-14
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   93fc5610-3cd2-43f9-a0bc-1e46e1d88028
 * License:         PolyForm-Noncommercial-1.0.0
 * Module Purpose: Path confinement guard preventing root escape, symlink traversal, and null-byte injection in TypeScript.
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 * Format_Creator: Elton Boehnen
 */
import * as fs from "fs";
import * as path from "path";

function _resolveRealWithAncestors(targetPath: string, depth = 0): string {
  if (depth > 40) throw new Error("Symlink loop detected");
  const abs = path.resolve(targetPath);
  const tail: string[] = [];
  let cur = abs;
  while (true) {
    try {
      return path.join(fs.realpathSync(cur), ...tail.reverse());
    } catch {
      try {
        const st = fs.lstatSync(cur);
        if (st.isSymbolicLink()) {
          const linkTarget = fs.readlinkSync(cur);
          const next = path.resolve(path.dirname(cur), linkTarget);
          return _resolveRealWithAncestors(path.join(next, ...tail.reverse()), depth + 1);
        }
      } catch {}
      const parent = path.dirname(cur);
      if (parent === cur) {
        return path.join(cur, ...tail.reverse());
      }
      tail.push(path.basename(cur));
      cur = parent;
    }
  }
}

export function bejson_path_guard_is_within_root(candidatePath: string, rootDir: string): boolean {
  if (!candidatePath || !rootDir || String(candidatePath).includes("\0") || String(rootDir).includes("\0")) return false;
  try {
    const realRoot = _resolveRealWithAncestors(rootDir);
    const resolvedCandidate = path.resolve(realRoot, candidatePath);
    const realCandidate = _resolveRealWithAncestors(resolvedCandidate);
    const rel = path.relative(realRoot, realCandidate);
    return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel));
  } catch {
    return false;
  }
}

export function bejson_path_guard_resolve_confined(candidatePath: string, rootDir: string): string {
  if (!bejson_path_guard_is_within_root(candidatePath, rootDir)) {
    throw new Error(`[E_PATH_ESCAPE] Candidate path escapes root directory: ${candidatePath}`);
  }
  const realRoot = _resolveRealWithAncestors(rootDir);
  return _resolveRealWithAncestors(path.resolve(realRoot, candidatePath));
}
