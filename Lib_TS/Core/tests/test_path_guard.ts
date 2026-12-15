import * as assert from "assert";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import {
  bejson_path_guard_is_within_root,
  bejson_path_guard_resolve_confined,
} from "../lib_bejson_Core_bejson_path_guard";
import { secure_zip_validate } from "../lib_bejson_Core_bejson_secure_zip";

let passed = 0;
function t(name: string, fn: () => void) {
  fn();
  console.log("  ok - " + name);
  passed++;
}

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "bejson_ts_pg_"));
try {
  const root = path.join(tmp, "root");
  const outside = path.join(tmp, "outside");
  fs.mkdirSync(path.join(root, "sub"), { recursive: true });
  fs.mkdirSync(outside, { recursive: true });
  fs.writeFileSync(path.join(outside, "secret.txt"), "topsecret");
  fs.writeFileSync(path.join(root, "sub", "ok.bejson"), "{}");

  // Symlink inside root -> outside dir
  fs.symlinkSync(outside, path.join(root, "escape_dir"));
  // Symlink inside root -> outside file
  fs.symlinkSync(path.join(outside, "secret.txt"), path.join(root, "escape_file"));
  // Broken symlink inside root -> outside non-existent file
  fs.symlinkSync(path.join(outside, "nonexistent.bejson"), path.join(root, "broken_escape"));

  t("accepts normal nested file", () => {
    assert.strictEqual(bejson_path_guard_is_within_root("sub/ok.bejson", root), true);
  });
  t("accepts non-existent target inside root", () => {
    assert.strictEqual(bejson_path_guard_is_within_root("sub/new_entity.bejson", root), true);
  });
  t("blocks .. traversal escape", () => {
    assert.strictEqual(bejson_path_guard_is_within_root("../outside/secret.txt", root), false);
    assert.throws(() => bejson_path_guard_resolve_confined("../outside/secret.txt", root));
  });
  t("blocks symlink inside root pointing outside", () => {
    assert.strictEqual(bejson_path_guard_is_within_root("escape_file", root), false);
  });
  t("blocks non-existent target through symlinked parent pointing outside (H6)", () => {
    assert.strictEqual(bejson_path_guard_is_within_root("escape_dir/new_file.bejson", root), false);
  });
  t("blocks broken symlink pointing outside (H6)", () => {
    assert.strictEqual(bejson_path_guard_is_within_root("broken_escape", root), false);
  });
  t("blocks absolute path outside root", () => {
    assert.strictEqual(bejson_path_guard_is_within_root(path.join(outside, "secret.txt"), root), false);
  });
  t("blocks null-byte injection", () => {
    assert.strictEqual(bejson_path_guard_is_within_root("sub/ok.bejson\0.txt", root), false);
  });
  t("secure_zip_validate accepts safe entries", () => {
    assert.strictEqual(secure_zip_validate(["data/users.bejson", "105a.mfdb.bejson"], root), true);
  });
  t("secure_zip_validate rejects zip-slip and symlink escape entries", () => {
    assert.throws(() => secure_zip_validate(["../evil.txt"], root));
    assert.throws(() => secure_zip_validate(["/etc/passwd"], root));
    assert.throws(() => secure_zip_validate(["escape_dir/pwn.bejson"], root));
  });
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
console.log("TS path_guard & secure_zip tests passed: " + passed);
