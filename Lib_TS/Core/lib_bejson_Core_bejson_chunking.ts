// @bejson:mod id=bejson_chunking deps=bejson_path_guard,mfdb_validators
/**
 * Library:         lib_bejson_Core_bejson_chunking.ts
 * Family:          Core
 * Module Purpose:  Chunked-105a project packaging (directory <-> one 104a document).
 * Architecture:    Chunked-105a packaging: a directory tree stored as one BEJSON 104a document, and mfdb140, which packs an entire MFDB (manifest + entity files) into one Chunked-105a document. Neither is BEJSON 104db.
 * Format_Scope:    Chunked-105a and mfdb140 packaging (NOT 105SF)
 * Glossary:        BEJSON 105, 105a, and 105SF are the Integrity Era formats (Format_Version). 105SF = ONE file holding 2+ entity types
 *                  (Record_Type_Parent discriminator, null-padding). MFDB is NOT a format and NOT 104db: it is a layer made of one 104a manifest
 *                  (105a.mfdb.bejson) plus dense 104 entity files linked by Parent_Hierarchy. mfdb140 = an MFDB packed into one Chunked-105a document.
 * Version:         1.9.0
 * Release_Version: 350
 * Date:            2026-12-31
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   72fe7e5c-9e08-427b-b58d-b366a7aaaa6d
 */

import * as fs from "fs";
import * as path from "path";
import * as nodeCrypto from "crypto";
import {
  bejson_path_guard_resolve_confined,
} from "./lib_bejson_Core_bejson_path_guard";
import {
  isMfdb140Package,
  validateMfdb132Package,
  detectMfdbInChunk,
  MfdbPackageValidationResult,
  MfdbInChunkDetection,
} from "./lib_bejson_Core_mfdb_validators";

export const DEFAULT_EXTENSIONS: string[] = [
  ".py", ".js", ".ts", ".html", ".css", ".md", ".json",
  ".sh", ".txt", ".bejson", ".tsx", ".jsx",
];

export const DEFAULT_EXCLUDES: string[] = [
  ".git", "__pycache__", "node_modules", "lib", "output",
  ".mfdb_lock", "dist", "build",
];

export interface BejsonField {
  name: string;
  type: string;
  field_uuid?: string;
}

export const CHUNKED_105A_FIELDS: BejsonField[] = [
  { name: "File_Name", type: "string" },
  { name: "File_Extension", type: "string" },
  { name: "File_Content", type: "string" },
  { name: "File_Version", type: "string" },
  { name: "File_Hash", type: "string" },
  { name: "Relative_Path", type: "string" },
  { name: "Is_Binary", type: "boolean" },
  { name: "Is_Mounted", type: "boolean" },
];

export const MFDB_MANIFEST_FILENAME = "105a.mfdb.bejson";
// Fixed packaging-format identifier for the mfdb140 spec itself — NOT the
// database's own MFDB_Version (which lives inside the wrapped manifest and
// increments normally). This constant intentionally never changes; "1.40" is
// what makes it "mfdb140." Do not bump this to track DB schema changes.
export const MFDB_CHUNK_SCHEMA_VERSION = "1.40";

export interface ChunkedDocument {
  Format: string;
  Format_Version: string;
  Format_Creator: string;
  Schema_Name: string;
  Schema_Version: string;
  Schema_Description: string;
  "Chunk_Date": string;
  // Session-level mount flag (real boolean); distinct from the per-row Is_Mounted field in Fields[].
  Session_Is_Mounted: boolean;
  Mount_Path: string;
  Records_Type: string[];
  Fields: BejsonField[];
  Values: any[][];
  Package_Version?: string;
  MFDB_Version?: string;
  DB_Name?: string;
  Package_Format?: string;
  [key: string]: any;
}

export interface ValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

/**
 * ISO-8601 UTC timestamp for chunk-document headers.
 */
export function bejsonCoreChunkingGetTimestamp(): string {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

/**
 * True if a file should be treated as binary (stored base64) when chunking.
 */
export function bejsonCoreChunkingIsBinary(filePath: string): boolean {
  // Matches CLI_Chunker.py: attempt strict UTF-8 decode of first 1024 bytes.
  try {
    const fd = fs.openSync(filePath, "r");
    const buf = Buffer.alloc(1024);
    const bytesRead = fs.readSync(fd, buf, 0, 1024, 0);
    fs.closeSync(fd);
    const slice = buf.subarray(0, bytesRead);
    // TextDecoder with fatal:true throws on invalid UTF-8, mirroring Python's
    // UnicodeDecodeError behavior.
    new TextDecoder("utf-8", { fatal: true }).decode(slice);
    return false;
  } catch {
    return true;
  }
}

/**
 * SHA-256 hex of raw bytes: the File_Hash stored per row. Change/corruption detection, not a signature.
 */
// SHA-256 checksum for corruption detection (not a security signature).
export function bejsonCoreChunkingHashFileBytes(rawBytes: Buffer): string {
  return nodeCrypto.createHash("sha256").update(rawBytes).digest("hex");
}

/**
 * Recursively lists files under root, skipping excluded directory names.
 */
function walkDir(root: string, excludeDirs: string[]): string[] {
  const results: string[] = [];
  const stack: string[] = [root];
  while (stack.length) {
    const current = stack.pop() as string;
    const entries = fs.readdirSync(current, { withFileTypes: true });
    for (const entry of entries) {
      if (entry.isDirectory()) {
        if (!excludeDirs.includes(entry.name)) {
          stack.push(path.join(current, entry.name));
        }
      } else if (entry.isFile()) {
        results.push(path.join(current, entry.name));
      }
    }
  }
  return results;
}

/**
 * Next Package_Version string from a prior chunk document. Tracks chunk releases; unrelated to Format_Version.
 */
export function bejsonCoreChunkingBumpPackageVersion(
  priorDoc: ChunkedDocument | null | undefined
): string {
  // Package_Version tracking, mirroring the project schema tracker's
  // Project_Version / Package_Version split -- see PY sibling docstring
  // for full rationale. Numeric-string bump; non-numeric/missing -> "1".
  if (!priorDoc) return "1";
  const n = parseInt(String(priorDoc.Package_Version ?? ""), 10);
  return Number.isNaN(n) ? "1" : String(n + 1);
}

/**
 * Packs a directory into one Chunked-105a document (one row per file: name, extension, relative path, content, hash, binary flag). Chunked-105a = a directory stored in ONE BEJSON 104a document (one row per file). Not 104db, not MFDB.
 */
export function bejsonCoreChunkingCreateChunked104(
  targetDir: string,
  version: string = "latest",
  extensions: string[] | null = null,
  excludeDirs: string[] | null = null,
  packageVersion: string | null = null
): ChunkedDocument {
  const targetPath = path.resolve(targetDir);
  const exts = extensions !== null ? extensions : DEFAULT_EXTENSIONS;
  const excl = excludeDirs !== null ? excludeDirs : DEFAULT_EXCLUDES;

  const values: any[][] = [];
  const allFiles = walkDir(targetPath, excl);

  for (const filePath of allFiles) {
    const ext = path.extname(filePath).toLowerCase();
    if (!exts.includes(ext)) continue;
    try {
      const relPath = path.relative(targetPath, filePath).split(path.sep).join("/");
      const isBin = bejsonCoreChunkingIsBinary(filePath);
      const rawBytes = fs.readFileSync(filePath);
      const content = isBin ? rawBytes.toString("base64") : rawBytes.toString("utf-8");
      const fileHash = bejsonCoreChunkingHashFileBytes(rawBytes);

      values.push([
        nodeCrypto.randomUUID(),
        path.basename(filePath),
        path.extname(filePath),
        content,
        version,
        fileHash,
        relPath,
        isBin,
        false,
      ]);
    } catch {
      continue;
    }
  }

  return {
    Format: "BEJSON",
    Format_Version: "105a",
    Format_Creator: "Elton Boehnen",
    Schema_Name: "Chunked-105a",
    Schema_Version: "1.0.5",
    Schema_Description: "Standard schema for chunking single projects.",
    "Chunk_Date": bejsonCoreChunkingGetTimestamp().slice(0, 10),
    Session_Is_Mounted: false,
    Mount_Path: "",
    Package_Version: packageVersion || "1",
    Records_Type: ["105_Chunk"],
    Fields: CHUNKED_105A_FIELDS.map((f) => ({ ...f, field_uuid: nodeCrypto.randomUUID() })),
    Values: values,
  };
}

/**
 * Restores a Chunked-105a document's files into outputDir with a boundary check on every relative path. Returns the file count.
 */
export function bejsonCoreChunkingUnchunkChunked104(
  doc: ChunkedDocument,
  outputDir: string
): number {
  const off = (doc.Format_Version === "105" || doc.Format_Version === "105a") ? 1 : 0;
  const fields = doc.Fields || CHUNKED_105A_FIELDS;
  const expectedWidth = fields.length + off;
  const fm: Record<string, number> = {};
  fields.forEach((f, i) => (fm[f.name] = i + off));

  const outRoot = path.resolve(outputDir);
  let count = 0;

  for (const row of doc.Values || []) {
    if (!Array.isArray(row) || row.length !== expectedWidth) {
      throw new Error(
        `Chunk row width mismatch: expected ${expectedWidth}, got ${Array.isArray(row) ? row.length : typeof row}`
      );
    }
    const relPath = row[fm["Relative_Path"]];
    const isBinary = row[fm["Is_Binary"]];
    const content = row[fm["File_Content"]];
    if (!relPath || content === null || content === undefined) continue;
    if (typeof relPath !== "string" || path.isAbsolute(relPath)) {
      throw new Error(`[E_PATH_ESCAPE] Invalid relative path: ${relPath}`);
    }

    const targetFile = bejson_path_guard_resolve_confined(relPath, outRoot);
    fs.mkdirSync(path.dirname(targetFile), { recursive: true });
    if (isBinary) {
      fs.writeFileSync(targetFile, Buffer.from(content, "base64"));
    } else {
      fs.writeFileSync(targetFile, content, { encoding: "utf-8" });
    }
    count += 1;
  }

  return count;
}

// ── MFDB 1.32 packaging extension ──────────────────────────────────────────
// 1.31 stays fully valid and unchanged (manifest + entity files, optionally
// zipped). 1.32 adds a second, optional container: the entire MFDB directory
// (manifest + every entity file) chunked into ONE Chunked-105a document. This
// is purely additive — nothing about the 1.31 disk layout or validation rules
// changes.

/**
 * mfdb140 packaging: reads an MFDB directory (104a manifest 105a.mfdb.bejson + 104 entity files) and stores all of it in ONE Chunked-105a document. A packaging wrapper around an ordinary MFDB; not a new format and not 104db.
 */
export function bejsonCoreChunkingCreateMfdb132Package(
  mfdbRootDir: string,
  dbName: string,
  extensions: string[] | null = null,
  excludeDirs: string[] | null = null,
  packageVersion: string | null = null,
  priorPackageDoc: ChunkedDocument | null = null
): ChunkedDocument {
  const rootPath = path.resolve(mfdbRootDir);
  const manifestPath = path.join(rootPath, MFDB_MANIFEST_FILENAME);
  if (!fs.existsSync(manifestPath) || !fs.statSync(manifestPath).isFile()) {
    throw new Error(
      `No ${MFDB_MANIFEST_FILENAME} found at root of ${rootPath} — cannot ` +
        `package a directory that isn't a valid MFDB layout.`
    );
  }

  const resolvedPackageVersion =
    packageVersion || bejsonCoreChunkingBumpPackageVersion(priorPackageDoc);

  const doc = bejsonCoreChunkingCreateChunked104(
    rootPath,
    MFDB_CHUNK_SCHEMA_VERSION,
    extensions !== null ? extensions : DEFAULT_EXTENSIONS,
    excludeDirs,
    resolvedPackageVersion
  );

  // Overwrite the inherited Chunked-105a schema identity — see the PY
  // counterpart for rationale (Package_Format alone isn't authoritative for
  // discovery; Schema_Name/Records_Type must say mfdb140 too).
  doc.Schema_Name = "mfdb140";
  doc.Schema_Version = MFDB_CHUNK_SCHEMA_VERSION;
  doc.Records_Type = ["mfdb140"];
  doc.MFDB_Version = MFDB_CHUNK_SCHEMA_VERSION;
  doc.DB_Name = dbName;
  doc.Package_Format = "MFDB-Chunked-105a";
  return doc;
}

/**
 * True if a Chunked-105a document is a packaged mfdb140.
 */
export function bejsonCoreChunkingIsMfdb132Package(doc: ChunkedDocument): boolean {
  // Thin wrapper — validation logic lives in lib_bejson_Core_mfdb_validators.isMfdb140Package().
  return isMfdb140Package(doc);
}

/**
 * Level-1 validation of an mfdb140 package (delegates to mfdb_validator).
 */
export function bejsonCoreChunkingValidateMfdb132Package(
  doc: ChunkedDocument
): ValidationResult {
  // Thin wrapper — validation logic lives in lib_bejson_Core_mfdb_validators.validateMfdb132Package().
  return validateMfdb132Package(doc) as ValidationResult;
}

/**
 * Unpacks an mfdb140 package into a normal MFDB directory (104a manifest + 104 entity files).
 */
export function bejsonCoreChunkingUnchunkMfdb132Package(
  doc: ChunkedDocument,
  outputDir: string
): [number, ValidationResult] {
  const validation = bejsonCoreChunkingValidateMfdb132Package(doc);
  const count = bejsonCoreChunkingUnchunkChunked104(doc, outputDir);

  const outRoot = path.resolve(outputDir);
  const manifestRestored = fs.existsSync(path.join(outRoot, MFDB_MANIFEST_FILENAME));
  if (!manifestRestored) {
    validation.valid = false;
    validation.errors.push(
      `Manifest ${MFDB_MANIFEST_FILENAME} was not found on disk after unchunking.`
    );
  }

  return [count, validation];
}

// ── MFDB-in-chunk deep detection (validator extension) ──────────────────────
// Thin wrapper over lib_bejson_Core_mfdb_validators.ts; the types are re-exported so callers can import
// them from the chunking module.

export type { MfdbEntityCheck, MfdbInChunkDetection } from "./lib_bejson_Core_mfdb_validators";

/**
 * Scans any Chunked-105a document for an embedded valid MFDB (delegates to mfdb_validator).
 */
export function bejsonCoreChunkingDetectMfdbInChunk(doc: ChunkedDocument): MfdbInChunkDetection {
  // Thin wrapper — validation logic lives in
  // lib_bejson_Core_mfdb_validators.detectMfdbInChunk().
  return detectMfdbInChunk(doc);
}

// ── MFDB 1.32 session-based mount ─────────────────────────────────────────────
// Mirrors MFDBArchive (131) exactly, substituting unchunk/rechunk for
// unzip/rezip. Lock file is .mfdb140_lock. Is_Mounted and Mount_Path
// top-level headers on the chunk doc are live mount-state markers.

export const LOCK_FILE_140 = ".mfdb140_lock";

export interface LockData132 {
  pid: number;
  mounted_at: string;
  original_hash: string;
  chunk_doc_path: string;
  workspace_dir: string;
}

/**
 * SHA-256 of a file on disk, for chunk integrity checks.
 */
function _calculateChunkHash(filePath: string): string {
  const data = fs.readFileSync(filePath);
  return nodeCrypto.createHash("sha256").update(data).digest("hex");
}

/**
 * Writes Session_Is_Mounted and Mount_Path headers into a chunk document on disk.
 */
function _atomicWriteFileSync(targetPath: string, content: string): void {
  const tmpPath = `${targetPath}.${process.pid}.${Math.random().toString(36).slice(2, 8)}.tmp`;
  const fd = fs.openSync(tmpPath, "w");
  try {
    fs.writeFileSync(fd, content, "utf8");
    fs.fsyncSync(fd);
  } catch (err) {
    try { fs.closeSync(fd); } catch (_) {}
    try { if (fs.existsSync(tmpPath)) fs.unlinkSync(tmpPath); } catch (_) {}
    throw err;
  }
  fs.closeSync(fd);
  fs.renameSync(tmpPath, targetPath);
}

function _setChunkDocHeaders(chunkDocPath: string, isMounted: boolean, mountPath: string): void {
  try {
    const doc = JSON.parse(fs.readFileSync(chunkDocPath, "utf8")) as ChunkedDocument;
    doc["Session_Is_Mounted"] = !!isMounted;
    delete (doc as any)["Is_Mounted"]; // Session_Is_Mounted is the only document-level mount flag
    doc["Mount_Path"] = mountPath;
    _atomicWriteFileSync(chunkDocPath, JSON.stringify(doc, null, 2));
  } catch (e: any) {
    console.warn(`[MFDB140] Could not update chunk doc headers: ${e.message}`);
  }
}

export interface MountOptions { force?: boolean; sticky?: boolean; }

export class MFDB140Archive {
  /**
   * Extracts a chunk document into a workspace, takes a '132' session lock and sets Session_Is_Mounted / Mount_Path. sticky reuses valid extracted files. A packaged MFDB becomes an ordinary MFDB directory.
   */
  /**
   * mount — unchunk an MFDB140 package to a workspace and write a session lock.
   * sticky=true reuses an existing valid workspace when the chunk doc hash matches.
   * Returns the absolute path to the restored manifest.
   */
  static mount(chunkDocPath: string, targetDir: string,
               { force = false, sticky = true }: MountOptions = {}): string {
    const chunkAbs = path.resolve(chunkDocPath);
    if (!fs.existsSync(chunkAbs)) throw new Error(`Chunk doc not found: ${chunkDocPath}`);

    const lockFile    = path.join(targetDir, LOCK_FILE_140);
    const manifestOut = path.join(targetDir, MFDB_MANIFEST_FILENAME);
    const currentHash = _calculateChunkHash(chunkAbs);

    // Sticky reuse
    if (sticky && fs.existsSync(lockFile) && fs.existsSync(manifestOut)) {
      try {
        const lock = JSON.parse(fs.readFileSync(lockFile, "utf8")) as LockData132;
        if (lock.original_hash === currentHash) {
          const { validateDatabase } = require("./lib_bejson_Core_mfdb_validators");
          if (validateDatabase(manifestOut)) return path.resolve(manifestOut);
        }
      } catch (_) { /* fall through */ }
    }

    // Ownership check
    if (fs.existsSync(lockFile) && !force) {
      const lock = JSON.parse(fs.readFileSync(lockFile, "utf8")) as LockData132;
      if (lock.pid !== process.pid) {
        throw new Error(
          `Workspace ${targetDir} is locked by PID ${lock.pid}. Pass force=true to override.`
        );
      }
    }

    // Clear workspace, unchunk
    if (fs.existsSync(targetDir)) fs.rmSync(targetDir, { recursive: true, force: true });
    fs.mkdirSync(targetDir, { recursive: true });

    const doc   = JSON.parse(fs.readFileSync(chunkAbs, "utf8")) as ChunkedDocument;
    const count = bejsonCoreChunkingUnchunkChunked104(doc, targetDir);
    if (count === 0) {
      fs.rmSync(targetDir, { recursive: true, force: true });
      throw new Error("Unchunk produced zero files — chunk doc may be empty.");
    }
    if (!fs.existsSync(manifestOut)) {
      fs.rmSync(targetDir, { recursive: true, force: true });
      throw new Error("Invalid MFDB140 package: 105a.mfdb.bejson missing after unchunk.");
    }

    // Write session lock
    const lockData: LockData132 = {
      pid:            process.pid,
      mounted_at:     new Date().toISOString(),
      original_hash:  currentHash,
      chunk_doc_path: chunkAbs,
      workspace_dir:  path.resolve(targetDir),
    };
    _atomicWriteFileSync(lockFile, JSON.stringify(lockData, null, 2));
    _setChunkDocHeaders(chunkAbs, true, path.resolve(targetDir));
    return path.resolve(manifestOut);
  }

  /**
   * Re-chunks the mounted workspace into the chunk document (atomic); validate refuses to write on failure.
   */
  /**
   * commit — re-chunk the workspace back into an MFDB140 package atomically.
   * Runs full MFDB validation as a pre-write gate before touching disk.
   */
  static commit(mountDir: string, outputPath: string | null = null,
                validate = true): string {
    const lockFile    = path.join(mountDir, LOCK_FILE_140);
    const manifestOut = path.join(mountDir, MFDB_MANIFEST_FILENAME);

    if (!fs.existsSync(lockFile)) throw new Error(`No active 132 mount session in ${mountDir}`);
    const lockData = JSON.parse(fs.readFileSync(lockFile, "utf8")) as LockData132;

    // Pre-write validation gate
    if (validate) {
      if (!fs.existsSync(manifestOut)) throw new Error("Commit rejected: manifest missing.");
      const { validateDatabase } = require("./lib_bejson_Core_mfdb_validators");
      try { validateDatabase(manifestOut); }
      catch (e: any) { throw new Error(`Commit rejected: validation failed — ${e.message}`); }
    }

    const destPath = outputPath ?? lockData.chunk_doc_path;
    if (!destPath) throw new Error("Destination chunk doc path unknown.");

    const manifestDoc = JSON.parse(fs.readFileSync(manifestOut, "utf8"));
    const dbName: string = manifestDoc.DB_Name ?? "";

    const tempChunk = `${destPath}.tmp.${Date.now()}`;
    try {
      const newDoc = bejsonCoreChunkingCreateMfdb132Package(mountDir, dbName);
      fs.writeFileSync(tempChunk, JSON.stringify(newDoc, null, 2), "utf8");
      fs.renameSync(tempChunk, destPath);
    } catch (e: any) {
      if (fs.existsSync(tempChunk)) fs.unlinkSync(tempChunk);
      throw new Error(`Commit failed during rechunk: ${e.message}`);
    }

    const newHash = _calculateChunkHash(destPath);
    lockData.original_hash = newHash;
    _atomicWriteFileSync(lockFile, JSON.stringify(lockData, null, 2));
    _setChunkDocHeaders(destPath, true, path.resolve(mountDir));
    return destPath;
  }

  /**
   * Re-extracts one file from the chunk document into the mounted workspace (recovery).
   */
  /**
   * resurrect_file — re-unchunk a single file from the chunk doc into the workspace.
   */
  static resurrect_file(mountDir: string, relativePath: string): boolean {
    const lockFile = path.join(mountDir, LOCK_FILE_140);
    if (!fs.existsSync(lockFile)) return false;

    const lockData     = JSON.parse(fs.readFileSync(lockFile, "utf8")) as LockData132;
    const chunkDocPath = lockData.chunk_doc_path;
    if (!chunkDocPath || !fs.existsSync(chunkDocPath)) return false;

    try {
      const doc    = JSON.parse(fs.readFileSync(chunkDocPath, "utf8")) as ChunkedDocument;
      const off    = (doc.Format_Version === "105" || doc.Format_Version === "105a") ? 1 : 0;
      const fields = doc.Fields || CHUNKED_105A_FIELDS;
      const expectedWidth = fields.length + off;
      const fm: Record<string, number> = {};
      fields.forEach((f, i) => (fm[f.name] = i + off));
      const targetRel = path.normalize(relativePath);

      for (const row of doc.Values ?? []) {
        if (!Array.isArray(row) || row.length !== expectedWidth) {
          throw new Error(`Chunk row width mismatch: expected ${expectedWidth}, got ${Array.isArray(row) ? row.length : typeof row}`);
        }
        const rowRel = row[fm["Relative_Path"]];
        if (typeof rowRel === "string" && path.normalize(rowRel) === targetRel) {
          if (path.isAbsolute(rowRel)) {
            throw new Error(`[E_PATH_ESCAPE] Invalid relative path: ${rowRel}`);
          }
          const targetFile = bejson_path_guard_resolve_confined(rowRel, mountDir);
          fs.mkdirSync(path.dirname(targetFile), { recursive: true });
          const isBinary: boolean = row[fm["Is_Binary"]];
          const content:  string  = row[fm["File_Content"]];
          if (isBinary) {
            fs.writeFileSync(targetFile, Buffer.from(content, "base64"));
          } else {
            fs.writeFileSync(targetFile, content, { encoding: "utf-8" });
          }
          return true;
        }
      }
    } catch (e: any) {
      console.warn(`[MFDB140] resurrect_file failed for ${relativePath}: ${e.message}`);
    }
    return false;
  }

  /**
   * Releases the session lock, clears Session_Is_Mounted / Mount_Path; cleanup removes the workspace.
   */
  /**
   * unmount — release the 132 session lock and clear Is_Mounted / Mount_Path
   * headers on the chunk doc. Optionally deletes the workspace directory.
   */
  static unmount(mountDir: string, cleanup = true): void {
    const lockFile = path.join(mountDir, LOCK_FILE_140);
    if (fs.existsSync(lockFile)) {
      try {
        const lockData = JSON.parse(fs.readFileSync(lockFile, "utf8")) as LockData132;
        const cdp = lockData.chunk_doc_path;
        if (cdp && fs.existsSync(cdp)) _setChunkDocHeaders(cdp, false, "");
      } catch (_) {}
      fs.unlinkSync(lockFile);
    }
    if (cleanup && fs.existsSync(mountDir)) {
      fs.rmSync(mountDir, { recursive: true, force: true });
    }
  }
}

// ── MFDB rolling multi-version schema (unify layer) ─────────────────────────
// Everything above (bejsonCoreChunking*) is the Chunked-105a / mfdb140 flat
// one-shot schema. Everything below (bejsonCoreChunkingMfdb*) is a distinct
// function set, same file/family, for mfdb_chunker.py's rolling
// multi-version layout (manifest + entity split, one entity file holds ALL
// versions as rows). See the PY sibling file's comment block for the full
// description; the function set is identical across languages.

export const BEJSON_CORE_CHUNKING_MFDB_SCHEMA_MANIFEST = "mfdb_manifest";
export const BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY = "mfdb_entity";
export const BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY_LEGACY = "mfdb_entity_legacy";
export const BEJSON_CORE_CHUNKING_MFDB_SCHEMA_CHUNKED_105A = "chunked_105a";
export const BEJSON_CORE_CHUNKING_MFDB_SCHEMA_UNKNOWN = "unknown";

const _MFDB_ENTITY_FIELD_NAMES = new Set([
  "version", "File_Name", "File_Extension", "Relative_Path",
  "File_Content", "File_Hash", "Is_Binary", "Is_Mounted",
]);
const _MFDB_ENTITY_LEGACY_FIELD_NAMES = new Set([
  "version", "file_path", "file_name", "content", "is_binary", "is_base64",
]);
const _CHUNKED_105A_FIELD_NAMES = new Set(CHUNKED_105A_FIELDS.map((f) => f.name));

/**
 * True when two Sets contain the same members.
 */
function _setsEqual(a: Set<string>, b: Set<string>): boolean {
  if (a.size !== b.size) return false;
  for (const x of a) if (!b.has(x)) return false;
  return true;
}

export interface MfdbUnchunkResult {
  ok: boolean;
  message: string;
  schema: string;
  warning: string | null;
  out_dir?: string;
  file_count?: number;
}

/**
 * Field-name -> index map for a chunk document, cached per Fields signature.
 */
export function bejsonCoreChunkingMfdbGetFieldMap(doc: ChunkedDocument): Record<string, number> {
  const off = (doc.Format_Version === "105" || doc.Format_Version === "105a") ? 1 : 0;
  const fields = doc.Fields || [];
  const map: Record<string, number> = {};
  fields.forEach((f, i) => { map[f.name] = i + off; });
  return map;
}

/**
 * Classifies a chunk document's field layout (Chunked-105a file rows, MFDB entity rows, MFDB manifest rows, lowercase variants). Pure structure check.
 */
export function bejsonCoreChunkingMfdbDetectSchema(doc: ChunkedDocument): string {
  const recordsType = doc.Records_Type;
  const fieldNames = new Set((doc.Fields || []).map((f) => f.name));

  if ((Array.isArray(recordsType) && recordsType.length === 1 && recordsType[0] === "mfdb140") ||
      doc.Schema_Name === "mfdb140") {
    return BEJSON_CORE_CHUNKING_MFDB_SCHEMA_CHUNKED_105A;
  }
  if (Array.isArray(recordsType) && recordsType.length === 1 && (recordsType[0] === "105_Chunk" || recordsType[0] === "Chunked") &&
      _setsEqual(fieldNames, _CHUNKED_105A_FIELD_NAMES)) {
    return BEJSON_CORE_CHUNKING_MFDB_SCHEMA_CHUNKED_105A;
  }
  if (_setsEqual(fieldNames, _MFDB_ENTITY_FIELD_NAMES)) {
    return BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY;
  }
  if (_setsEqual(fieldNames, _MFDB_ENTITY_LEGACY_FIELD_NAMES)) {
    return BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY_LEGACY;
  }
  if (Array.isArray(recordsType) && recordsType.length === 1 && recordsType[0] === "mfdb" &&
      fieldNames.has("entity_name") && fieldNames.has("file_path")) {
    return BEJSON_CORE_CHUNKING_MFDB_SCHEMA_MANIFEST;
  }
  return BEJSON_CORE_CHUNKING_MFDB_SCHEMA_UNKNOWN;
}

/**
 * Checks the MFDB package version is a known one (1.31, 1.32, 1.38). This is the MFDB package/convention version, not a BEJSON Format_Version.
 */
export function bejsonCoreChunkingMfdbCheckVersion(
  doc: ChunkedDocument,
  knownVersions: string[] = ["1.40"]
): string | null {
  const mfdbVersion = (doc as any).MFDB_Version;
  if (mfdbVersion === undefined || mfdbVersion === null) return null;
  if (!knownVersions.includes(String(mfdbVersion))) {
    return `MFDB_Version '${mfdbVersion}' not in known set [${knownVersions.join(", ")}] -- ` +
      `proceeding on structural detection anyway, but this is worth a look.`;
  }
  return null;
}

/**
 * Restores a rolling multi-version MFDB chunk (manifest + entity split, all versions as rows) to a directory; version selects the release.
 */
export function bejsonCoreChunkingMfdbUnchunk(
  doc: ChunkedDocument,
  outputDir: string,
  version: string | null = null,
  manifestDir: string | null = null
): MfdbUnchunkResult {
  const schema = bejsonCoreChunkingMfdbDetectSchema(doc);
  const warning = bejsonCoreChunkingMfdbCheckVersion(doc);
  const outRoot = path.resolve(outputDir);

  if (schema === BEJSON_CORE_CHUNKING_MFDB_SCHEMA_CHUNKED_105A) {
    const count = bejsonCoreChunkingUnchunkChunked104(doc, outputDir);
    return { ok: true, message: `Restored ${count} file(s) from Chunked-105a/mfdb140 bundle.`,
      schema, warning, out_dir: outRoot, file_count: count };
  }

  if (schema === BEJSON_CORE_CHUNKING_MFDB_SCHEMA_MANIFEST) {
    if (manifestDir === null || !version) {
      return { ok: false, message: "MFDB manifest requires manifestDir and version.", schema, warning };
    }
    const fm = bejsonCoreChunkingMfdbGetFieldMap(doc);
    const row = (doc.Values || []).find((r: any[]) => r[fm.entity_name] === version);
    if (!row) {
      return { ok: false, message: `Version '${version}' not found in manifest.`, schema, warning };
    }
    const entityPath = bejson_path_guard_resolve_confined(row[fm.file_path], manifestDir);
    if (!fs.existsSync(entityPath)) {
      return { ok: false, message: `Entity file missing: ${entityPath}`, schema, warning };
    }
    const entityDoc = JSON.parse(fs.readFileSync(entityPath, "utf-8")) as ChunkedDocument;
    return bejsonCoreChunkingMfdbUnchunk(entityDoc, outputDir, version, null);
  }

  if (schema === BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY) {
    if (!version) {
      return { ok: false, message: "MFDB entity requires version.", schema, warning };
    }
    const fm = bejsonCoreChunkingMfdbGetFieldMap(doc);
    const rows = (doc.Values || []).filter((r: any[]) => r[fm.version] === version);
    if (rows.length === 0) {
      return { ok: false, message: `No rows for version '${version}'.`, schema, warning };
    }
    fs.mkdirSync(outRoot, { recursive: true });
    let count = 0;
    for (const row of rows) {
      const relPath = row[fm.Relative_Path];
      if (!relPath) continue;
      if (typeof relPath !== "string" || path.isAbsolute(relPath)) {
        throw new Error(`[E_PATH_ESCAPE] Invalid relative path: ${relPath}`);
      }
      const target = bejson_path_guard_resolve_confined(relPath, outRoot);
      fs.mkdirSync(path.dirname(target), { recursive: true });
      if (row[fm.Is_Binary]) {
        fs.writeFileSync(target, Buffer.from(row[fm.File_Content] || "", "base64"));
      } else {
        fs.writeFileSync(target, row[fm.File_Content] || "", "utf-8");
      }
      count += 1;
    }
    return { ok: true, message: `Restored ${count} file(s) for version '${version}'.`,
      schema, warning, out_dir: outRoot, file_count: count };
  }

  if (schema === BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY_LEGACY) {
    return { ok: false, message: "Legacy MFDB entity schema -- no migration path by design. " +
      "Re-chunk the source project with current tooling first.", schema, warning };
  }

  return { ok: false, message: "Could not identify chunk schema (structural detection failed).",
    schema: BEJSON_CORE_CHUNKING_MFDB_SCHEMA_UNKNOWN, warning };
}