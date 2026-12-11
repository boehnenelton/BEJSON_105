// @bejson:mod id=bejson_path_guard
/**
 * Library:         lib_bejson_Core_bejson_path_guard.ts
 * Family:          Core
 * Description:     Path confinement guard preventing root escape, traversal, and null-byte injection in TypeScript.
 * Version:         1.0.0
 * Release_Version: 320
 * Date:            2026-11-24
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   ac1fe3f3-321b-4c2e-bfe9-b8744e0c47d6
 * License:         PolyForm-Noncommercial-1.0.0
 */
import * as fs from "fs";
import * as path from "path";

export function bejson_path_guard_is_within_root(candidatePath: string, rootDir: string): boolean {
  if (!candidatePath || !rootDir || String(candidatePath).includes("\0")) return false;
  try {
    const realRoot = fs.existsSync(rootDir) ? fs.realpathSync(rootDir) : path.resolve(rootDir);
    const resolvedCandidate = path.resolve(realRoot, candidatePath);
    const realCandidate = fs.existsSync(resolvedCandidate) ? fs.realpathSync(resolvedCandidate) : resolvedCandidate;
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
  const realRoot = fs.existsSync(rootDir) ? fs.realpathSync(rootDir) : path.resolve(rootDir);
  return path.resolve(realRoot, candidatePath);
}
