/**
 * Library:         lib_bejson_AI_Core_local_guard.ts
 * Family:          AI_Core
 * Module Purpose:  TypeScript parity of lib_bejson_AI_Core_local_guard.py: loopback-bind enforcement, pure Host/Origin
 *                  request check (DNS-rebinding + CSRF), SSRF-safe URL fetch, secret redaction, safe filenames.
 * Architecture:    BEJSON 105 Multi-AI Gateway (Tier 2 support). No Core import (family validator rules). Pure helpers
 *                  run anywhere; safe_fetch_text is Node-only and lazy-loads dns/http/https, so importing this file in
 *                  a browser bundle is harmless as long as safe_fetch_text is never called. Deliberately NOT exported
 *                  from AI_Core/index.ts (the barrel stays browser-safe).
 * Version:         1.0.0
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   2c8f6b13-9e40-4d7a-b5a1-60d3e7f94c82
 *
 * Changelog:
 *   1.0.0 (2026-12-16) -- Initial TS port. Source: Py local_guard 1.0.0 plus the remix-ai-talk-radio urlPrefetch.ts
 *         safe-fetch (promoted, then aligned to Py semantics).
 *         * is_loopback_host / enforce_loopback_bind / check_local_request: same decisions as Py except one fix: a bare
 *           IPv6 literal ('::1') and IPv6 Origins ('http://[::1]:9') are accepted here; Py refuses both (fail-closed
 *           functional bug in Py hostname_of, logged in dev/security-notes.md). Pure and framework-free, so
 *           Express/Vite/Node servers can call them; install_flask_guard has no TS twin, see
 *           LOCAL_GUARD_SECURITY_HEADERS for the equivalent response headers.
 *         * is_public_address: IPv4 blocklist (leading-zero octets refused) + IPv6 allow-only-2000::/3 with reserved
 *           sub-ranges removed; IPv4-mapped is unwrapped, 6to4 and NAT64 are refused. Stricter than Py's is_global on
 *           NAT64 (64:ff9b::/96), site-local, 1::/16-style unallocated space, IPv4-compatible and 192.88.99.0/24.
 *         * validate_fetch_url / safe_fetch_text: connect-time address validation with the resolved address PINNED into
 *           the socket (no TOCTOU), every redirect hop re-validated, no proxy support, userinfo and non-http(s)
 *           refused. Differences from Py: returns {text, contentType, finalUrl, truncated}; text-like content types
 *           only by default (requireTextContent); optional allowedPorts; blocked-hostname list as defence in depth.
 *         * redact_secrets / redact_structure / validate_simple_filename / slugify_filename_stem / safe_child_path.
 *         * Not ported: install_flask_guard (Flask), append_capped_log (Py file-mode specifics).
 */

import * as path from "path";

export const VERSION = "1.0.0";

export const LOCAL_HOSTNAMES: ReadonlySet<string> = new Set(["127.0.0.1", "localhost", "::1"]);
export const DEFAULT_MAX_CONTENT_LENGTH = 16 * 1024 * 1024;
export const DEFAULT_FETCH_MAX_BYTES = 250_000;
export const DEFAULT_FETCH_TIMEOUT_MS = 12_000;
export const MAX_FETCH_REDIRECTS = 3;
const WRITE_METHODS: ReadonlySet<string> = new Set(["POST", "PUT", "PATCH", "DELETE"]);

/** Response headers the Py install_flask_guard adds; apply with res.setHeader() in Express/Node servers. */
export const LOCAL_GUARD_SECURITY_HEADERS: Readonly<Record<string, string>> = Object.freeze({
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
  "Cross-Origin-Resource-Policy": "same-origin",
});

/** Hostnames refused even before DNS (defence in depth; Py relies on connect-time address checks alone). */
const BLOCKED_HOSTNAMES: ReadonlySet<string> = new Set([
  "localhost",
  "localhost.localdomain",
  "metadata",
  "metadata.google.internal",
  "instance-data",
  "broadcasthost",
]);
const BLOCKED_HOST_SUFFIXES: ReadonlyArray<string> = [".localhost", ".local", ".internal", ".home.arpa"];

export class LocalGuardError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "LocalGuardError";
    Object.setPrototypeOf(this, LocalGuardError.prototype);
  }
}

// ─── IP parsing and classification ───────────────────────────────────────────
function parseIPv4(text: string): number[] | null {
  const parts = text.split(".");
  if (parts.length !== 4) return null;
  const octets: number[] = [];
  for (const part of parts) {
    if (!/^(0|[1-9]\d{0,2})$/.test(part)) return null; // no leading zeros: resolvers disagree (octal vs decimal)
    const value = Number(part);
    if (value > 255) return null;
    octets.push(value);
  }
  return octets;
}

function parseIPv6(rawText: string): number[] | null {
  let text = rawText.split("%")[0].toLowerCase();
  if (!text.includes(":")) return null;
  let tailGroups: number[] = [];
  const lastColon = text.lastIndexOf(":");
  const tail = text.slice(lastColon + 1);
  if (tail.includes(".")) {
    const v4 = parseIPv4(tail);
    if (!v4) return null;
    tailGroups = [(v4[0] << 8) | v4[1], (v4[2] << 8) | v4[3]];
    text = text.slice(0, lastColon + 1) + "0:0"; // placeholder groups, replaced below
  }
  const doubleColonParts = text.split("::");
  if (doubleColonParts.length > 2) return null;
  const toGroups = (segment: string): number[] | null => {
    if (segment === "") return [];
    const out: number[] = [];
    for (const piece of segment.split(":")) {
      if (!/^[0-9a-f]{1,4}$/.test(piece)) return null;
      out.push(parseInt(piece, 16));
    }
    return out;
  };
  const head = toGroups(doubleColonParts[0]);
  if (head === null) return null;
  let groups: number[];
  if (doubleColonParts.length === 2) {
    const rest = toGroups(doubleColonParts[1]);
    if (rest === null) return null;
    const missing = 8 - head.length - rest.length;
    if (missing < 1) return null;
    groups = head.concat(new Array<number>(missing).fill(0), rest);
  } else {
    groups = head;
  }
  if (groups.length !== 8) return null;
  if (tailGroups.length === 2) {
    groups[6] = tailGroups[0];
    groups[7] = tailGroups[1];
  }
  return groups;
}

function stripIpText(ipText: string): string {
  return String(ipText ?? "").trim().replace(/^\[|\]$/g, "");
}

const BLOCKED_V4_RANGES: ReadonlyArray<readonly [string, number]> = [
  ["0.0.0.0", 8],
  ["10.0.0.0", 8],
  ["100.64.0.0", 10],
  ["127.0.0.0", 8],
  ["169.254.0.0", 16],
  ["172.16.0.0", 12],
  ["192.0.0.0", 24],
  ["192.0.2.0", 24],
  ["192.88.99.0", 24],
  ["192.168.0.0", 16],
  ["198.18.0.0", 15],
  ["198.51.100.0", 24],
  ["203.0.113.0", 24],
  ["224.0.0.0", 4],
  ["240.0.0.0", 4],
];

function v4ToInt(octets: number[]): number {
  return ((octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3]) >>> 0;
}

function isPublicV4(octets: number[]): boolean {
  const ipInt = v4ToInt(octets);
  for (const [base, prefix] of BLOCKED_V4_RANGES) {
    const baseOctets = parseIPv4(base) as number[];
    const mask = prefix === 0 ? 0 : (~0 << (32 - prefix)) >>> 0;
    if (((ipInt & mask) >>> 0) === ((v4ToInt(baseOctets) & mask) >>> 0)) return false;
  }
  return true;
}

function groupsToV4(hi: number, lo: number): number[] {
  return [(hi >> 8) & 0xff, hi & 0xff, (lo >> 8) & 0xff, lo & 0xff];
}

/** True only for globally routable unicast addresses (not private, loopback, link-local, CGNAT, multicast). */
export function is_public_address(ipText: string): boolean {
  const clean = stripIpText(ipText);
  const v4 = parseIPv4(clean);
  if (v4) return isPublicV4(v4);
  const g = parseIPv6(clean);
  if (!g) return false;
  // ::ffff:a.b.c.d (IPv4-mapped): judge the embedded IPv4 address.
  if (g[0] === 0 && g[1] === 0 && g[2] === 0 && g[3] === 0 && g[4] === 0 && g[5] === 0xffff) {
    return isPublicV4(groupsToV4(g[6], g[7]));
  }
  // Only global unicast 2000::/3 can be public; everything else (::, ::1, fc00::/7, fe80::/10, ff00::/8, NAT64...) is refused.
  if ((g[0] & 0xe000) !== 0x2000) return false;
  if (g[0] === 0x2001 && g[1] < 0x0200) return false; // 2001::/23 IETF protocol assignments (Teredo, ORCHID, benchmarking)
  if (g[0] === 0x2001 && g[1] === 0x0db8) return false; // 2001:db8::/32 documentation
  if (g[0] === 0x3fff && (g[1] & 0xf000) === 0) return false; // 3fff::/20 documentation
  if (g[0] === 0x2002) return false; // 2002::/16 6to4: refused outright (embedded IPv4 is attacker-chosen)
  return true;
}

// ─── Loopback bind / request guard ───────────────────────────────────────────
/** Lower-case hostname of a Host header value ('[::1]:5050' -> '::1'). */
export function hostname_of(hostHeader: string): string {
  const text = String(hostHeader ?? "").trim();
  if (!text) return "";
  try {
    return new URL("http://" + text).hostname.replace(/^\[|\]$/g, "").toLowerCase();
  } catch {
    return "";
  }
}

/** True only for localhost or a loopback IP literal. '0.0.0.0', '::' and '' are NOT loopback. */
export function is_loopback_host(host: string): boolean {
  const trimmed = stripIpText(host);
  // A bare IPv6 literal ('::1') is not a valid Host-header form, so test it directly before parsing as a header.
  const name = parseIPv6(trimmed) !== null ? trimmed.toLowerCase() : hostname_of(host);
  if (!name) return false;
  if (LOCAL_HOSTNAMES.has(name)) return true;
  const v4 = parseIPv4(name);
  if (v4) return v4[0] === 127;
  const g = parseIPv6(name);
  if (!g) return false;
  return g.slice(0, 7).every((x) => x === 0) && g[7] === 1; // ::1 only (IPv4-mapped loopback is not accepted)
}

/** Return host unchanged when loopback, else throw LocalGuardError (fail closed). */
export function enforce_loopback_bind(host: string): string {
  if (!is_loopback_host(host)) {
    throw new LocalGuardError(
      `Refusing to bind to '${host}': this server holds live API keys and has no authentication, ` +
        "so it may only bind to a loopback interface (127.0.0.1 / localhost / ::1).",
    );
  }
  return host;
}

/**
 * Pure request check. Returns null when allowed, otherwise a short refusal reason.
 * - Host must be loopback for every method (blocks DNS-rebinding reads).
 * - A present Origin must be loopback and use the same port as Host (blocks CSRF from other local ports/sites).
 * - Writes with Sec-Fetch-Site cross-site are refused.
 */
export function check_local_request(
  method: string,
  hostHeader: string,
  originHeader?: string | null,
  secFetchSite?: string | null,
): string | null {
  if (!is_loopback_host(hostHeader)) return "Requests are accepted for localhost only";
  if (originHeader !== undefined && originHeader !== null) {
    const originText = String(originHeader).trim();
    let originUrl: URL;
    let hostUrl: URL;
    try {
      originUrl = new URL(originText);
      hostUrl = new URL("http://" + String(hostHeader).trim());
    } catch {
      return "Cross-origin request rejected";
    }
    if (!is_loopback_host(originUrl.hostname)) return "Cross-origin request rejected";
    if (originUrl.port !== hostUrl.port) return "Cross-origin request rejected";
  }
  if (WRITE_METHODS.has(String(method).toUpperCase()) && String(secFetchSite ?? "").toLowerCase() === "cross-site") {
    return "Cross-origin request rejected";
  }
  return null;
}

// ─── SSRF-safe fetch ─────────────────────────────────────────────────────────
export interface ValidateFetchUrlOptions {
  allowPrivate?: boolean;
  /** When set, only these ports (explicit or scheme default) are allowed, e.g. [80, 443]. Py has no port rule. */
  allowedPorts?: ReadonlyArray<number>;
}

/** Syntactic and literal-IP checks. Hostnames are resolved and checked at connect time by safe_fetch_text. */
export function validate_fetch_url(url: string, options: ValidateFetchUrlOptions = {}): URL {
  const candidate = String(url ?? "").trim();
  let parts: URL;
  try {
    parts = new URL(candidate);
  } catch (exc) {
    throw new LocalGuardError(`Invalid URL: ${(exc as Error).message}`);
  }
  if (parts.protocol !== "http:" && parts.protocol !== "https:") {
    throw new LocalGuardError("Only http and https URLs are allowed");
  }
  const host = parts.hostname.replace(/^\[|\]$/g, "").toLowerCase().replace(/\.$/, "");
  if (!host) throw new LocalGuardError("URL has no host");
  if (parts.username || parts.password) {
    throw new LocalGuardError("URLs with embedded credentials are not allowed");
  }
  if (options.allowedPorts) {
    const port = parts.port ? Number(parts.port) : parts.protocol === "https:" ? 443 : 80;
    if (!options.allowedPorts.includes(port)) throw new LocalGuardError(`Port blocked: ${port}`);
  }
  if (!options.allowPrivate) {
    if (BLOCKED_HOSTNAMES.has(host) || BLOCKED_HOST_SUFFIXES.some((s) => host.endsWith(s))) {
      throw new LocalGuardError(`Blocked hostname: ${host}`);
    }
    const isLiteral = parseIPv4(host) !== null || parseIPv6(host) !== null;
    if (isLiteral && !is_public_address(host)) {
      throw new LocalGuardError("Fetching private, loopback or link-local addresses is blocked");
    }
  }
  return parts;
}

export interface SafeFetchOptions extends ValidateFetchUrlOptions {
  timeoutMs?: number;
  maxBytes?: number;
  maxRedirects?: number;
  userAgent?: string;
  signal?: AbortSignal;
  /** Default true: refuse bodies whose Content-Type is not text/json/xml/xhtml/javascript. Py does not check. */
  requireTextContent?: boolean;
}

export interface SafeFetchResult {
  text: string;
  contentType: string;
  finalUrl: string;
  /** True when the body was cut at maxBytes. */
  truncated: boolean;
}

interface HopResult {
  status: number;
  location?: string;
  contentType: string;
  bytes: Uint8Array;
  truncated: boolean;
}

async function resolvePinned(host: string, allowPrivate: boolean): Promise<{ address: string; family: 4 | 6 }> {
  const bare = host.replace(/^\[|\]$/g, "");
  if (parseIPv4(bare) !== null) return { address: bare, family: 4 };
  if (parseIPv6(bare) !== null) return { address: bare, family: 6 };
  const dns = await import("dns");
  const records = await dns.promises.lookup(bare, { all: true, verbatim: true });
  if (!records || records.length === 0) throw new Error(`DNS resolution returned no records for ${bare}`);
  if (!allowPrivate) {
    for (const record of records) {
      if (!is_public_address(record.address)) {
        throw new LocalGuardError("Fetching private, loopback or link-local addresses is blocked");
      }
    }
  }
  const chosen = records.find((r) => r.family === 4) ?? records[0];
  return { address: chosen.address, family: chosen.family === 6 ? 6 : 4 };
}

function concatBytes(chunks: Uint8Array[], total: number): Uint8Array {
  const out = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    out.set(chunk, offset);
    offset += chunk.length;
  }
  return out;
}

const TEXT_TYPE_MARKERS: ReadonlyArray<string> = ["text/", "json", "xml", "xhtml", "javascript"];

/**
 * Fetch a page as text without letting the URL reach private networks (Node only).
 * Throws LocalGuardError when blocked; plain Error for network/HTTP failures.
 * The validated address is pinned into the socket, so DNS cannot change between check and connect.
 */
export async function safe_fetch_text(url: string, options: SafeFetchOptions = {}): Promise<SafeFetchResult> {
  const allowPrivate = options.allowPrivate === true;
  const timeoutMs = options.timeoutMs ?? DEFAULT_FETCH_TIMEOUT_MS;
  const maxBytes = Math.max(1, Math.floor(options.maxBytes ?? DEFAULT_FETCH_MAX_BYTES));
  const maxRedirects = options.maxRedirects ?? MAX_FETCH_REDIRECTS;
  const requireText = options.requireTextContent !== false;
  const userAgent = options.userAgent ?? "Mozilla/5.0 (compatible; BEJSON-AI-Core/1.0)";
  const validateOptions: ValidateFetchUrlOptions = { allowPrivate, allowedPorts: options.allowedPorts };
  const httpModule = await import("http");
  const httpsModule = await import("https");

  let currentUrl = String(url ?? "").trim();
  for (let hop = 0; hop <= maxRedirects; hop++) {
    if (options.signal?.aborted) throw new Error("Aborted");
    const parsed = validate_fetch_url(currentUrl, validateOptions);
    const host = parsed.hostname.replace(/^\[|\]$/g, "");
    const pinned = await resolvePinned(host, allowPrivate);
    const isTls = parsed.protocol === "https:";
    const isLiteralHost = parseIPv4(host) !== null || parseIPv6(host) !== null;

    const result = await new Promise<HopResult>((resolve, reject) => {
      let settled = false;
      const finish = (fn: () => void): void => {
        if (!settled) {
          settled = true;
          fn();
        }
      };
      const requestOptions: Record<string, unknown> = {
        protocol: parsed.protocol,
        hostname: host,
        port: parsed.port || (isTls ? 443 : 80),
        path: `${parsed.pathname}${parsed.search}`,
        method: "GET",
        headers: {
          "User-Agent": userAgent,
          Accept: "text/html,application/xhtml+xml,text/plain,application/json;q=0.9,*/*;q=0.5",
          "Accept-Encoding": "identity",
          Connection: "close",
        },
        agent: false, // never route through a shared/proxy agent
        timeout: timeoutMs,
        // Pin the already-validated address. Node >= 20 may call lookup with {all:true} and expect an array back.
        lookup: (
          _hostname: string,
          lookupOptions: { all?: boolean } | undefined,
          cb: (err: Error | null, address: unknown, family?: number) => void,
        ): void => {
          if (lookupOptions && lookupOptions.all) cb(null, [{ address: pinned.address, family: pinned.family }]);
          else cb(null, pinned.address, pinned.family);
        },
      };
      if (isTls && !isLiteralHost) requestOptions["servername"] = host;

      const mod = isTls ? httpsModule : httpModule;
      const req = mod.request(requestOptions, (res) => {
        const status = res.statusCode ?? 0;
        const rawLocation = res.headers["location"];
        const location = Array.isArray(rawLocation) ? rawLocation[0] : rawLocation;
        const contentType = String(res.headers["content-type"] ?? "").toLowerCase();
        if (status >= 300 && status < 400 && location) {
          res.resume();
          finish(() => resolve({ status, location, contentType, bytes: new Uint8Array(0), truncated: false }));
          return;
        }
        if (status < 200 || status >= 300) {
          res.resume();
          finish(() => reject(new Error(`HTTP ${status}`)));
          return;
        }
        if (requireText && contentType && !TEXT_TYPE_MARKERS.some((m) => contentType.includes(m))) {
          res.destroy();
          finish(() => reject(new LocalGuardError(`Unsupported content-type: ${contentType}`)));
          return;
        }
        const chunks: Uint8Array[] = [];
        let total = 0;
        let truncated = false;
        const done = (): void =>
          finish(() => resolve({ status, contentType, bytes: concatBytes(chunks, total), truncated }));
        res.on("data", (chunk: Uint8Array) => {
          const remaining = maxBytes - total;
          if (remaining <= 0) return;
          const slice = chunk.length > remaining ? chunk.subarray(0, remaining) : chunk;
          chunks.push(slice);
          total += slice.length;
          if (chunk.length > remaining || total >= maxBytes) {
            truncated = true;
            res.destroy();
          }
        });
        res.on("end", done);
        res.on("close", done);
        res.on("error", (err: Error) => {
          if (total > 0) done();
          else finish(() => reject(err));
        });
      });

      const onAbort = (): void => req.destroy(new Error("Aborted"));
      options.signal?.addEventListener("abort", onAbort, { once: true });
      req.on("close", () => options.signal?.removeEventListener("abort", onAbort));
      req.on("timeout", () => req.destroy(new Error("Timeout fetching URL")));
      req.on("error", (err: Error) => finish(() => reject(err)));
      req.end();
    });

    if (result.location) {
      currentUrl = new URL(result.location, parsed).toString();
      continue;
    }
    return {
      text: new TextDecoder("utf-8", { fatal: false }).decode(result.bytes),
      contentType: result.contentType,
      finalUrl: currentUrl,
      truncated: result.truncated,
    };
  }
  throw new LocalGuardError("Too many redirects");
}

// ─── Secret redaction ────────────────────────────────────────────────────────
const SECRET_PATTERNS: ReadonlyArray<readonly [RegExp, string]> = [
  [/AIza[0-9A-Za-z\-_]{20,}/g, "[REDACTED_API_KEY]"],
  [/\bsk-[A-Za-z0-9_\-]{16,}/g, "[REDACTED_API_KEY]"],
  [/\bgsk_[A-Za-z0-9]{16,}/g, "[REDACTED_API_KEY]"],
  [/\bxai-[A-Za-z0-9]{16,}/g, "[REDACTED_API_KEY]"],
  [/\bhf_[A-Za-z0-9]{20,}/g, "[REDACTED_API_KEY]"],
  [/\b(?:ghp|gho|ghs|ghu)_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}/g, "[REDACTED_TOKEN]"],
  [/\bBearer\s+[A-Za-z0-9._~+/=\-]{16,}/gi, "Bearer [REDACTED_TOKEN]"],
  [/\b((?:api[_-]?)?key|token|secret|password|authorization)=([^&\s"']{4,})/gi, "$1=[REDACTED]"],
];
const SENSITIVE_KEY_RE = /(api[_-]?key|token|secret|password|passwd|authorization|credential)/i;
export const DEFAULT_REDACT_MAX_CHARS = 2000;

/** Redact key/token-shaped substrings and cap length. */
export function redact_secrets(rawText: unknown, maxChars: number = DEFAULT_REDACT_MAX_CHARS): string {
  let text = String(rawText);
  for (const [pattern, replacement] of SECRET_PATTERNS) text = text.replace(pattern, replacement);
  return text.length > maxChars ? text.slice(0, maxChars) + " [truncated]" : text;
}

/** Recursively redact a JSON-like structure; values under sensitive-looking keys are masked entirely. */
export function redact_structure(value: unknown, maxChars: number = 500, depth: number = 0): unknown {
  if (depth > 6) return "[max depth]";
  if (Array.isArray(value)) return value.slice(0, 50).map((item) => redact_structure(item, maxChars, depth + 1));
  if (value !== null && typeof value === "object") {
    const cleaned: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
      cleaned[key] = SENSITIVE_KEY_RE.test(key) ? "[REDACTED]" : redact_structure(item, maxChars, depth + 1);
    }
    return cleaned;
  }
  if (typeof value === "string") return redact_secrets(value, maxChars);
  return value;
}

// ─── Filenames and path confinement ──────────────────────────────────────────
const SIMPLE_FILENAME_RE = /^[A-Za-z0-9][A-Za-z0-9._\-]{0,127}$/;

/** Allow-list a bare filename (no separators, no leading dot, no '..'). Returns the name or throws. */
export function validate_simple_filename(name: unknown, requiredSuffix?: string): string {
  const candidate = typeof name === "string" ? name : "";
  if (!SIMPLE_FILENAME_RE.test(candidate) || candidate.includes("..")) throw new LocalGuardError("Invalid filename");
  if (requiredSuffix && !candidate.endsWith(requiredSuffix)) {
    throw new LocalGuardError(`Filename must end with ${requiredSuffix}`);
  }
  return candidate;
}

/** Lower-case a display name into a safe filename stem. */
export function slugify_filename_stem(text: unknown, defaultStem: string = "item", maxLen: number = 64): string {
  const slug = String(text ?? "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, maxLen)
    .replace(/^_+|_+$/g, "");
  return slug || defaultStem;
}

/** Join a validated bare filename onto baseDir and confirm the resolved result stays inside it. */
export function safe_child_path(baseDir: string, filename: string): string {
  const safeName = validate_simple_filename(filename);
  const basePath = path.resolve(baseDir);
  const targetPath = path.resolve(basePath, safeName);
  if (targetPath !== basePath && !targetPath.startsWith(basePath + path.sep)) {
    throw new LocalGuardError("Path traversal detected");
  }
  return targetPath;
}
