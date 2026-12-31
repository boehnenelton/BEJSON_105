// @bejson:mod id=bejson_secure_zip deps=bejson_path_guard
/**
 * Library:         lib_bejson_Core_bejson_secure_zip.ts
 * Family:          Core
 * Description:     Zip-slip safe archive entry validator for TypeScript (4-language H5 parity).
 * Version:         1.0.0
 * Release_Version: 350
 * Date:            2026-12-14
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   fe761781-3410-477d-a42e-6e2f44a7bc9e
 * License:         PolyForm-Noncommercial-1.0.0
 * Module Purpose: Zip-slip safe archive entry validator for TypeScript (4-language H5 parity).
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 * Format_Creator: Elton Boehnen
 */
import { bejson_path_guard_is_within_root } from "./lib_bejson_Core_bejson_path_guard";

export interface ZipLike {
  getEntries(): Array<{ entryName: string }>;
}

export function secure_zip_validate(zipOrEntries: ZipLike | string[], targetDir: string): boolean {
  const names: string[] = Array.isArray(zipOrEntries)
    ? zipOrEntries
    : zipOrEntries.getEntries().map((e) => e.entryName);
  for (const name of names) {
    if (!name || name.includes("\0") || name.startsWith("/") || name.startsWith("\\") || /^[A-Za-z]:/.test(name)) {
      throw new Error(`[E_ZIP_SLIP] Unsafe archive entry: ${name}`);
    }
    if (!bejson_path_guard_is_within_root(name, targetDir)) {
      throw new Error(`[E_ZIP_SLIP] Archive entry escapes target directory: ${name}`);
    }
  }
  return true;
}
