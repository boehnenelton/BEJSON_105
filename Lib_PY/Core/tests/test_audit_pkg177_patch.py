"""
Name:          test_audit_pkg177_patch.py
Description:   Regression tests for nightly9 PKG177 audit findings F1-F9 across Python, JS, and Bash.
VERSION:       1.0.0
Date Created:  2026-12-31
Author:        Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID: 4c8e2a19-7b5f-4d30-9e61-8a2c5f0b3d17
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CORE_PY = ROOT / "Lib_PY" / "Core"
CORE_JS = ROOT / "Lib_JS" / "Core"
CORE_SH = ROOT / "Lib_SH" / "Core"
sys.path.insert(0, str(CORE_PY))

import lib_bejson_Core_bejson_chunking as CH
import lib_bejson_Core_bejson_core as BC
import lib_bejson_Core_bejson_errors as BE
import lib_bejson_Core_bejson_validator as VA
import lib_bejson_Core_mfdb_core as MC
import lib_bejson_Core_mfdb_validator as MV


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    env.pop("BASH_ENV", None)
    return env


def _uid(c: str, n: int) -> str:
    return f"{c * 8}-0001-4000-8000-{n:012d}"


def _fld(name: str, i: int, **kw) -> dict:
    return {"name": name, "type": "string", "field_uuid": _uid("1", i), **kw}


def _doc(ver, rt, fields, values, **head) -> dict:
    return {
        "Format": "BEJSON",
        "Format_Version": ver,
        "Format_Creator": "Elton Boehnen",
        **head,
        "Records_Type": rt,
        "Fields": fields,
        "Values": values,
    }


def _make_db(root: Path, entities: dict) -> str:
    (root / "data").mkdir(parents=True, exist_ok=True)
    rows = [[_uid("a", i), e, f"data/{e.lower()}.bejson"] for i, e in enumerate(entities, 1)]
    man = _doc(
        "105a",
        ["mfdb"],
        [_fld("entity_name", 1), _fld("file_path", 2)],
        rows,
        MFDB_Version="1.40",
        DB_Name="t",
        Ref_Integrity="true",
    )
    (root / "105a.mfdb.bejson").write_text(json.dumps(man), encoding="utf-8")
    for e, (fields, values) in entities.items():
        (root / "data" / f"{e.lower()}.bejson").write_text(
            json.dumps(_doc("105", [e], fields, values, Parent_Hierarchy="../105a.mfdb.bejson")),
            encoding="utf-8",
        )
    return str(root / "105a.mfdb.bejson")


class AuditPKG177PatchTests(unittest.TestCase):
    def setUp(self) -> None:
        logging.disable(logging.CRITICAL)
        self._td = tempfile.TemporaryDirectory(prefix="pkg177_patch_")
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        logging.disable(logging.NOTSET)
        self._td.cleanup()

    def _run(self, cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
        return subprocess.run(cmd, cwd=cwd, env=_clean_env(), capture_output=True, text=True, timeout=60)

    def test_f1_f2_chunking_valid_and_cross_language_roundtrip(self) -> None:
        src = self.tmp / "src"
        (src / "sub").mkdir(parents=True)
        (src / "a.py").write_text("hello\n", encoding="utf-8")
        (src / "sub" / "b.txt").write_text("world\n", encoding="utf-8")

        py_doc = CH.bejson_core_chunking_create_chunked_105a(str(src))
        (self.tmp / "py.json").write_text(json.dumps(py_doc), encoding="utf-8")
        self.assertTrue(VA.validate_bejson(str(self.tmp / "py.json"), is_file=True).is_valid)

        if shutil.which("node"):
            r = self._run(
                [
                    "node",
                    "-e",
                    "const C=require(process.argv[1]),fs=require('fs');"
                    "fs.writeFileSync('js.json',JSON.stringify(C.bejsonCoreChunkingCreateChunked105('src')))",
                    str(CORE_JS / "lib_bejson_Core_bejson_chunking.js"),
                ],
                self.tmp,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            res = VA.validate_bejson(str(self.tmp / "js.json"), is_file=True)
            self.assertTrue(res.is_valid, f"JS chunk invalid: {res.errors}")

            # PY -> JS unpack
            r = self._run(
                [
                    "node",
                    "-e",
                    "const C=require(process.argv[1]),fs=require('fs');"
                    "C.bejsonCoreChunkingUnchunkChunked104(JSON.parse(fs.readFileSync('py.json','utf8')),'o_js')",
                    str(CORE_JS / "lib_bejson_Core_bejson_chunking.js"),
                ],
                self.tmp,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((self.tmp / "o_js" / "a.py").read_text(encoding="utf-8"), "hello\n")
            self.assertEqual((self.tmp / "o_js" / "sub" / "b.txt").read_text(encoding="utf-8"), "world\n")

            # JS -> PY unpack
            n = CH.bejson_core_chunking_unchunk_chunked_105a(
                json.loads((self.tmp / "js.json").read_text(encoding="utf-8")),
                str(self.tmp / "o_py_from_js"),
            )
            self.assertEqual(n, 2)
            self.assertEqual((self.tmp / "o_py_from_js" / "a.py").read_text(encoding="utf-8"), "hello\n")

        if shutil.which("bash") and shutil.which("jq"):
            r = self._run(
                [
                    "bash",
                    "-c",
                    'source "$1"; bejson_core_chunking_create_chunked_105a src > sh.json',
                    "_",
                    str(CORE_SH / "lib_bejson_Core_bejson_chunking.sh"),
                ],
                self.tmp,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            res = VA.validate_bejson(str(self.tmp / "sh.json"), is_file=True)
            self.assertTrue(res.is_valid, f"SH chunk invalid: {res.errors}")

            # SH -> PY unpack
            n = CH.bejson_core_chunking_unchunk_chunked_105a(
                json.loads((self.tmp / "sh.json").read_text(encoding="utf-8")),
                str(self.tmp / "o_py_from_sh"),
            )
            self.assertEqual(n, 2)
            self.assertEqual((self.tmp / "o_py_from_sh" / "a.py").read_text(encoding="utf-8"), "hello\n")

            # PY -> SH unpack
            r = self._run(
                [
                    "bash",
                    "-c",
                    'source "$1"; bejson_core_chunking_unchunk_chunked_105a "$(cat py.json)" o_sh',
                    "_",
                    str(CORE_SH / "lib_bejson_Core_bejson_chunking.sh"),
                ],
                self.tmp,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((self.tmp / "o_sh" / "a.py").read_text(encoding="utf-8"), "hello\n")

    def test_f2_wrong_row_width_rejected(self) -> None:
        src = self.tmp / "src"
        src.mkdir()
        (src / "a.py").write_text("hi\n", encoding="utf-8")
        bad = CH.bejson_core_chunking_create_chunked_105a(str(src))
        bad["Values"][0] = bad["Values"][0][1:]  # width 8 instead of 9
        (self.tmp / "bad.json").write_text(json.dumps(bad), encoding="utf-8")

        with self.assertRaises(ValueError):
            CH.bejson_core_chunking_unchunk_chunked_105a(bad, str(self.tmp / "w_py"))

        if shutil.which("node"):
            r = self._run(
                [
                    "node",
                    "-e",
                    "const C=require(process.argv[1]),fs=require('fs');"
                    "C.bejsonCoreChunkingUnchunkChunked104(JSON.parse(fs.readFileSync('bad.json','utf8')),'w_js')",
                    str(CORE_JS / "lib_bejson_Core_bejson_chunking.js"),
                ],
                self.tmp,
            )
            self.assertNotEqual(r.returncode, 0)

        if shutil.which("bash") and shutil.which("jq"):
            r = self._run(
                [
                    "bash",
                    "-c",
                    'source "$1"; bejson_core_chunking_unchunk_chunked_105a "$(cat bad.json)" w_sh',
                    "_",
                    str(CORE_SH / "lib_bejson_Core_bejson_chunking.sh"),
                ],
                self.tmp,
            )
            self.assertNotEqual(r.returncode, 0)

    def test_f3_path_traversal_blocked_on_unpack(self) -> None:
        src = self.tmp / "src"
        src.mkdir()
        (src / "a.py").write_text("pwn\n", encoding="utf-8")
        evil = CH.bejson_core_chunking_create_chunked_105a(str(src))
        evil["Values"][0][6] = "../escaped.txt"  # Relative_Path
        (self.tmp / "evil.json").write_text(json.dumps(evil), encoding="utf-8")

        with self.assertRaises(ValueError):
            CH.bejson_core_chunking_unchunk_chunked_105a(evil, str(self.tmp / "jail_py"))
        self.assertFalse((self.tmp / "escaped.txt").exists())

        if shutil.which("node"):
            r = self._run(
                [
                    "node",
                    "-e",
                    "const C=require(process.argv[1]),fs=require('fs');"
                    "C.bejsonCoreChunkingUnchunkChunked104(JSON.parse(fs.readFileSync('evil.json','utf8')),'jail_js')",
                    str(CORE_JS / "lib_bejson_Core_bejson_chunking.js"),
                ],
                self.tmp,
            )
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse((self.tmp / "escaped.txt").exists())

        if shutil.which("bash") and shutil.which("jq"):
            r = self._run(
                [
                    "bash",
                    "-c",
                    'source "$1"; bejson_core_chunking_unchunk_chunked_105a "$(cat evil.json)" jail_sh',
                    "_",
                    str(CORE_SH / "lib_bejson_Core_bejson_chunking.sh"),
                ],
                self.tmp,
            )
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse((self.tmp / "escaped.txt").exists())

    def test_f4_bash_fk_at_fields_zero(self) -> None:
        if not (shutil.which("bash") and shutil.which("jq")):
            self.skipTest("bash/jq required")
        ref = dict(fk_target_entity="User", fk_on_delete="restrict")
        ok = _make_db(
            self.tmp / "ok",
            {
                "User": ([_fld("name", 3)], [[_uid("b", 1), "al"]]),
                "Order": ([_fld("user_uuid_fk", 4, **ref)], [[_uid("c", 1), _uid("b", 1)]]),
            },
        )
        bad = _make_db(
            self.tmp / "bad",
            {
                "Node": (
                    [_fld("parent_uuid_fk", 5, fk_target_entity="Node", fk_on_delete="null")],
                    [[_uid("d", 1), _uid("e", 9)]],
                )
            },
        )
        cmd = 'source "$1"; mfdb_validator_check_referential_integrity "$2"'
        r_ok = self._run(["bash", "-c", cmd, "_", str(CORE_SH / "lib_bejson_Core_mfdb_validator.sh"), ok], self.tmp)
        self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
        r_bad = self._run(["bash", "-c", cmd, "_", str(CORE_SH / "lib_bejson_Core_mfdb_validator.sh"), bad], self.tmp)
        self.assertNotEqual(r_bad.returncode, 0)
        self.assertIn("E_MFDB_FK_UNRESOLVED", r_bad.stdout)

    def test_f5_f6_journal_relative_moved_and_all_writers(self) -> None:
        crash = (
            "import os,sys,logging;logging.disable(50);sys.path.insert(0,sys.argv[1]);"
            "import lib_bejson_Core_mfdb_core as C\n"
            "R=C.bejson_core_delete_record\n"
            "C.bejson_core_delete_record=lambda d,u: os._exit(9) if d['Records_Type']==['User'] else R(d,u)\n"
            "C.mfdb_core_delete_entity_record_105(sys.argv[2],'User',sys.argv[3])"
        )
        ref = dict(fk_target_entity="User", fk_on_delete="cascade")

        # F5a: relative manifest path
        base_rel = self.tmp / "j_rel"
        _make_db(
            base_rel / "db",
            {
                "User": ([_fld("name", 3)], [[_uid("b", 1), "al"]]),
                "Order": ([_fld("user_uuid_fk", 4, **ref)], [[_uid("c", 1), _uid("b", 1)]]),
            },
        )
        self._run([sys.executable, "-I", "-c", crash, str(CORE_PY), "db/105a.mfdb.bejson", _uid("b", 1)], base_rel)
        self.assertTrue(MC.mfdb_core_recover_journal(str(base_rel / "db" / "105a.mfdb.bejson")))
        self.assertEqual(len(json.loads((base_rel / "db" / "data" / "order.bejson").read_text())["Values"]), 1)

        # F5b: moved database folder with pending journal
        base_mv = self.tmp / "j_mv"
        _make_db(
            base_mv / "db_old",
            {
                "User": ([_fld("name", 3)], [[_uid("b", 1), "al"]]),
                "Order": ([_fld("user_uuid_fk", 4, **ref)], [[_uid("c", 1), _uid("b", 1)]]),
            },
        )
        self._run([sys.executable, "-I", "-c", crash, str(CORE_PY), "db_old/105a.mfdb.bejson", _uid("b", 1)], base_mv)
        shutil.move(str(base_mv / "db_old"), str(base_mv / "db_new"))
        self.assertTrue(MC.mfdb_core_recover_journal(str(base_mv / "db_new" / "105a.mfdb.bejson")))
        self.assertEqual(len(json.loads((base_mv / "db_new" / "data" / "order.bejson").read_text())["Values"]), 1)

        # F6: register_entity recovers journal before mutating so new entity survives
        base_reg = self.tmp / "j_reg"
        _make_db(
            base_reg / "db",
            {
                "User": ([_fld("name", 3)], [[_uid("b", 1), "al"]]),
                "Order": ([_fld("user_uuid_fk", 4, **ref)], [[_uid("c", 1), _uid("b", 1)]]),
            },
        )
        man = base_reg / "db" / "105a.mfdb.bejson"
        self._run([sys.executable, "-I", "-c", crash, str(CORE_PY), str(man), _uid("b", 1)], base_reg)
        (base_reg / "db" / "data" / "extra.bejson").write_text(
            json.dumps(_doc("105", ["Extra"], [_fld("n", 7)], [], Parent_Hierarchy="../105a.mfdb.bejson")),
            encoding="utf-8",
        )
        MC.mfdb_core_register_entity(str(man), {"entity_name": "Extra", "file_path": "data/extra.bejson"})
        self.assertFalse(MC.mfdb_core_recover_journal(str(man)))
        self.assertIn("Extra", [r[1] for r in json.loads(man.read_text())["Values"]])

    def test_f7_compile_core_and_dist_headers_350(self) -> None:
        compile_py = (ROOT / "tools" / "compile_core.py").read_text(encoding="utf-8")
        self.assertIn("RELEASE_VERSION = 350", compile_py)
        for name in ("bejson_core_bundle.py", "bejson_core_bundle.js", "bejson_core_bundle.ts", "bejson_core_bundle.sh"):
            head = (ROOT / "dist" / name).read_text(encoding="utf-8")[:500]
            self.assertIn("Release_Version: 350", head, f"{name} missing Release_Version: 350")

    def test_f8_105sf_unvalidated_delete_rejects_bad_fk_on_delete(self) -> None:
        for variant in ("missing", "null", "invalid"):
            fk_field = {"name": "u_fk", "type": "string", "field_uuid": str(uuid.uuid4()), "fk_target_entity": "User"}
            if variant == "null":
                fk_field["fk_on_delete"] = None
            elif variant == "invalid":
                fk_field["fk_on_delete"] = "explode"
            u_id = str(uuid.uuid4())
            o_id = str(uuid.uuid4())
            doc = {
                "Format": "BEJSON",
                "Format_Version": "105SF",
                "Format_Creator": "Elton Boehnen",
                "Records_Type": ["User", "Order"],
                "Fields_User": [{"name": "name", "type": "string", "field_uuid": str(uuid.uuid4())}],
                "Values_User": [[u_id, "al"]],
                "Fields_Order": [fk_field],
                "Values_Order": [[o_id, u_id]],
            }
            with self.assertRaises(BC.SFCoreError) as ctx:
                BC.sf_core_delete_record(doc, "User", u_id)
            self.assertEqual(ctx.exception.code, BE.E_MFDB_FK_INVALID_ON_DELETE)
            self.assertEqual(len(doc["Values_User"]), 1)

            if shutil.which("node"):
                doc_p = self.tmp / f"sf_{variant}.json"
                doc_p.write_text(json.dumps(doc), encoding="utf-8")
                r = self._run(
                    [
                        "node",
                        "-e",
                        "const C=require(process.argv[1]),fs=require('fs');"
                        "const d=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));"
                        "try{C.sf_core_delete_record(d,'User',process.argv[3]);process.exit(2)}"
                        "catch(e){process.exit(e.code===47?0:3)}",
                        str(CORE_JS / "lib_bejson_Core_bejson_core.js"),
                        str(doc_p),
                        u_id,
                    ],
                    self.tmp,
                )
                self.assertEqual(r.returncode, 0, f"JS 105SF {variant} failed: rc={r.returncode} {r.stderr}")

    def test_f9_bejson_project_package_version_is_string(self) -> None:
        bp = json.loads((ROOT / "bejson_project.json").read_text(encoding="utf-8"))
        self.assertIsInstance(bp["Package_Version"], str)


if __name__ == "__main__":
    unittest.main()
