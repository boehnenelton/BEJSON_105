// @bejson:mod id=bejson_env
/**
 * Library:         lib_bejson_Core_bejson_env.ts
 * Family:          Core
 * Description:     Dynamic DEFINITIONS_FILE environment variable loader and ENV: pointer resolver for TypeScript.
 * Version:         1.0.0
 * Release_Version: 350
 * Date:            2026-11-24
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   1359a63d-c33a-419b-9b46-5b3fdb691ef7
 * License:         PolyForm-Noncommercial-1.0.0
 * Module Purpose: Dynamic DEFINITIONS_FILE environment variable loader and ENV: pointer resolver for TypeScript.
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 * Format_Creator: Elton Boehnen
 */
import * as fs from "fs";
import * as path from "path";

export function resolve_path(inputPath: string): string {
  if (!inputPath) return inputPath;
  if (inputPath.startsWith("ENV:")) {
    const key = inputPath.slice(4).trim();
    return process.env[key] || inputPath;
  }
  return path.resolve(inputPath);
}

export function load_definitions(defFile?: string): Record<string, string> {
  const target = defFile || process.env.DEFINITIONS_FILE;
  if (!target || !fs.existsSync(target)) return {};
  try {
    const doc = JSON.parse(fs.readFileSync(target, "utf8"));
    const out: Record<string, string> = {};
    if (Array.isArray(doc.Values)) {
      for (const row of doc.Values) {
        if (Array.isArray(row) && row.length >= 2) out[String(row[0])] = String(row[1]);
      }
    }
    return out;
  } catch {
    return {};
  }
}
