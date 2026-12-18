/**
 * Library:         test_local_guard.ts
 * Family:          AI_Core
 * Module Purpose:  Tests for lib_bejson_AI_Core_local_guard.ts (address classification, request guard, redaction,
 *                  filenames, and safe_fetch_text against a loopback test server with allowPrivate).
 * Version:         1.0.0
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   e5a07c92-41d6-4b38-8f1e-3a9d62c7b014
 */
import * as http from "http";
import * as g from "../lib_bejson_AI_Core_local_guard";

declare const process: { exit(code: number): never; argv: string[] };
declare const console: { log(...a: unknown[]): void; error(...a: unknown[]): void };

let passed = 0;
let failed = 0;
function check(name: string, cond: boolean): void {
  if (cond) passed++;
  else { failed++; console.error("FAIL: " + name); }
}
async function rejectsGuard(name: string, fn: () => Promise<unknown> | unknown): Promise<void> {
  try { await fn(); check(name, false); }
  catch (e) { check(name, e instanceof g.LocalGuardError); }
}

const PUBLIC = ["8.8.8.8", "1.1.1.1", "93.184.216.34", "2606:4700:4700::1111", "2a00:1450:4009:81f::200e"];
const PRIVATE = [
  "127.0.0.1", "10.1.2.3", "172.16.0.1", "172.31.255.255", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0",
  "224.0.0.1", "255.255.255.255", "198.18.0.1", "192.0.2.1", "::", "::1", "fe80::1", "fc00::1", "fd12:3456::1",
  "ff02::1", "::ffff:127.0.0.1", "::ffff:7f00:1", "::ffff:10.0.0.1", "64:ff9b::7f00:1", "2001:db8::1", "2002:7f00:1::1", "2002:808:808::1", "01.2.3.4", "010.1.1.1", "1::1", "::8.8.8.8", "192.88.99.1",
  "not-an-ip", "", "999.1.1.1", "1.2.3",
];

async function main(): Promise<void> {
  // address classification
  for (const ip of PUBLIC) check("public " + ip, g.is_public_address(ip));
  for (const ip of PRIVATE) check("blocked " + JSON.stringify(ip), !g.is_public_address(ip));
  check("bracketed v6", g.is_public_address("[2606:4700:4700::1111]"));
  check("zone id stripped", !g.is_public_address("fe80::1%eth0"));

  // loopback + request guard
  check("hostname_of v6 port", g.hostname_of("[::1]:5050") === "::1");
  check("loopback localhost:3000", g.is_loopback_host("localhost:3000"));
  check("loopback 127.0.0.1", g.is_loopback_host("127.0.0.1:80"));
  check("bare ::1 loopback", g.is_loopback_host("::1"));
  check("bracketed ::1 loopback", g.is_loopback_host("[::1]"));
  check("mapped loopback not accepted", !g.is_loopback_host("[::ffff:127.0.0.1]:80"));
  check("enforce bare ::1", g.enforce_loopback_bind("::1") === "::1");
  check("v6 origin same port", g.check_local_request("POST", "[::1]:9", "http://[::1]:9") === null);
  check("0.0.0.0 not loopback", !g.is_loopback_host("0.0.0.0"));
  check(":: not loopback", !g.is_loopback_host("[::]:8000"));
  check("empty not loopback", !g.is_loopback_host(""));
  check("evil host", !g.is_loopback_host("evil.com"));
  check("lookalike host", !g.is_loopback_host("localhost.evil.com"));
  check("enforce ok", g.enforce_loopback_bind("127.0.0.1") === "127.0.0.1");
  try { g.enforce_loopback_bind("0.0.0.0"); check("enforce refuses 0.0.0.0", false); }
  catch (e) { check("enforce refuses 0.0.0.0", e instanceof g.LocalGuardError); }
  check("req ok", g.check_local_request("GET", "localhost:5000") === null);
  check("req bad host", g.check_local_request("GET", "evil.com") !== null);
  check("req origin same port", g.check_local_request("POST", "localhost:5000", "http://localhost:5000") === null);
  check("req origin other port", g.check_local_request("POST", "localhost:5000", "http://localhost:6000") !== null);
  check("req origin other site", g.check_local_request("POST", "localhost:5000", "https://evil.com") !== null);
  check("req origin null string", g.check_local_request("POST", "localhost:5000", "null") !== null);
  check("req cross-site write", g.check_local_request("POST", "localhost:5000", null, "cross-site") !== null);
  check("req cross-site read ok", g.check_local_request("GET", "localhost:5000", null, "cross-site") === null);

  // redaction
  const red = g.redact_secrets("key=AIzaSyA1234567890abcdefghijklmnop and Bearer abcdefghijklmnop1234 sk-abcdefghijklmnopqrst");
  check("redact AIza", !red.includes("AIzaSy"));
  check("redact bearer", red.includes("Bearer [REDACTED_TOKEN]"));
  check("redact sk", !red.includes("sk-abcdef"));
  check("redact query", g.redact_secrets("https://x?token=abcd1234&a=1").includes("token=[REDACTED]"));
  check("redact cap", g.redact_secrets("x".repeat(50), 10).endsWith("[truncated]"));
  const rs = g.redact_structure({ api_key: "k", nested: { Password: "p", note: "ok" }, list: [1, "sk-abcdefghijklmnopqrst"] }) as any;
  check("struct key mask", rs.api_key === "[REDACTED]" && rs.nested.Password === "[REDACTED]" && rs.nested.note === "ok");
  check("struct list redact", rs.list[1] === "[REDACTED_API_KEY]");

  // filenames / paths
  check("fn ok", g.validate_simple_filename("a-b_1.json", ".json") === "a-b_1.json");
  for (const bad of ["../x", "a/b", ".hidden", "", "a..b", "x".repeat(200), 5 as unknown])
    await rejectsGuard("fn bad " + String(bad).slice(0, 12), () => g.validate_simple_filename(bad));
  await rejectsGuard("fn suffix", () => g.validate_simple_filename("a.txt", ".json"));
  check("slug", g.slugify_filename_stem("  Hello, World!! ") === "hello_world");
  check("slug default", g.slugify_filename_stem("!!!", "item") === "item");
  check("child path", g.safe_child_path("/tmp/base", "a.json") === "/tmp/base/a.json");
  await rejectsGuard("child traversal", () => g.safe_child_path("/tmp/base", "../a.json"));

  // validate_fetch_url
  await rejectsGuard("scheme", () => g.validate_fetch_url("file:///etc/passwd"));
  await rejectsGuard("ftp", () => g.validate_fetch_url("ftp://example.com/"));
  await rejectsGuard("userinfo", () => g.validate_fetch_url("http://u:p@example.com/"));
  await rejectsGuard("garbage", () => g.validate_fetch_url("::::"));
  await rejectsGuard("loopback literal", () => g.validate_fetch_url("http://127.0.0.1/"));
  await rejectsGuard("decimal ip normalised", () => g.validate_fetch_url("http://2130706433/"));
  await rejectsGuard("hex ip normalised", () => g.validate_fetch_url("http://0x7f000001/"));
  await rejectsGuard("v6 loopback", () => g.validate_fetch_url("http://[::1]/"));
  await rejectsGuard("metadata ip", () => g.validate_fetch_url("http://169.254.169.254/latest/meta-data/"));
  await rejectsGuard("localhost name", () => g.validate_fetch_url("http://localhost/"));
  await rejectsGuard("internal suffix", () => g.validate_fetch_url("http://db.internal/"));
  await rejectsGuard("port rule", () => g.validate_fetch_url("http://example.com:8080/", { allowedPorts: [80, 443] }));
  check("public url ok", g.validate_fetch_url("https://example.com/a?b=1").hostname === "example.com");
  check("allowPrivate bypass", g.validate_fetch_url("http://127.0.0.1:9/", { allowPrivate: true }).port === "9");

  // safe_fetch_text blocked by default (no network needed: literal / name refused before connect)
  await rejectsGuard("fetch loopback blocked", () => g.safe_fetch_text("http://127.0.0.1:9/"));
  await rejectsGuard("fetch localhost blocked", () => g.safe_fetch_text("http://localhost:9/"));

  // safe_fetch_text against a loopback server (allowPrivate only for the test)
  const big = "A".repeat(600_000);
  const server = http.createServer((req, res) => {
    const u = req.url ?? "/";
    if (u === "/ok") { res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" }); res.end("héllo"); }
    else if (u === "/redir") { res.writeHead(302, { Location: "/ok" }); res.end(); }
    else if (u === "/loop") { res.writeHead(302, { Location: "/loop" }); res.end(); }
    else if (u === "/big") { res.writeHead(200, { "Content-Type": "text/html" }); res.end(big); }
    else if (u === "/bin") { res.writeHead(200, { "Content-Type": "application/octet-stream" }); res.end("xx"); }
    else if (u === "/json") { res.writeHead(200, { "Content-Type": "application/json" }); res.end("{\"a\":1}"); }
    else { res.writeHead(404, { "Content-Type": "text/plain" }); res.end("no"); }
  });
  const port: number = await new Promise((resolve) => {
    server.listen(0, "127.0.0.1", () => resolve((server.address() as { port: number }).port));
  });
  const base = `http://127.0.0.1:${port}`;
  try {
    const ok = await g.safe_fetch_text(base + "/ok", { allowPrivate: true });
    check("fetch text", ok.text === "héllo" && ok.contentType.includes("text/plain") && !ok.truncated);
    const rd = await g.safe_fetch_text(base + "/redir", { allowPrivate: true });
    check("fetch redirect", rd.text === "héllo" && rd.finalUrl === base + "/ok");
    const bg = await g.safe_fetch_text(base + "/big", { allowPrivate: true, maxBytes: 1000 });
    check("fetch cap", bg.text.length === 1000 && bg.truncated);
    const bg2 = await g.safe_fetch_text(base + "/big", { allowPrivate: true });
    check("fetch default cap", bg2.text.length === g.DEFAULT_FETCH_MAX_BYTES && bg2.truncated);
    const js = await g.safe_fetch_text(base + "/json", { allowPrivate: true });
    check("fetch json", js.text === "{\"a\":1}");
    await rejectsGuard("fetch loop", () => g.safe_fetch_text(base + "/loop", { allowPrivate: true }));
    await rejectsGuard("fetch binary refused", () => g.safe_fetch_text(base + "/bin", { allowPrivate: true }));
    const bin = await g.safe_fetch_text(base + "/bin", { allowPrivate: true, requireTextContent: false });
    check("fetch binary allowed when opted", bin.text === "xx");
    try { await g.safe_fetch_text(base + "/nope", { allowPrivate: true }); check("fetch 404 throws", false); }
    catch (e) { check("fetch 404 throws", String((e as Error).message) === "HTTP 404"); }
    try {
      const ac = new AbortController(); ac.abort();
      await g.safe_fetch_text(base + "/ok", { allowPrivate: true, signal: ac.signal });
      check("fetch abort", false);
    } catch (e) { check("fetch abort", String((e as Error).message) === "Aborted"); }
  } finally {
    await new Promise<void>((resolve) => { server.close(() => resolve()); });
  }

  console.log(`AI_Core local_guard TS: ${passed} passed, ${failed} failed`);
  process.exit(failed === 0 ? 0 : 1);
}
main().catch((e) => { console.error("UNHANDLED", e); process.exit(2); });
