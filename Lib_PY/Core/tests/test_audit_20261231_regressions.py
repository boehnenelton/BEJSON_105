"""
Name:          test_audit_20261231_regressions.py
Description:   Four-language regressions for the 2026-12-31 audit (C1, C2, H1-H3, M2-M4).
VERSION:       1.0.0
Date Created:  2026-12-31
Author:        Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID: c39e4741-5625-4053-b6e1-5ee51595c305
"""
import json, logging, os, shutil, subprocess, sys, tempfile, unittest, uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
CORE_PY, CORE_JS, CORE_SH, CORE_TS = (ROOT / f"Lib_{x}" / "Core" for x in ("PY", "JS", "SH", "TS"))
sys.path.insert(0, str(CORE_PY))
import lib_bejson_Core_bejson_validator as V
import lib_bejson_Core_mfdb_core as M
import lib_bejson_Core_mfdb_validator as MV

u = lambda: str(uuid.uuid4())
BASE = {"Format": "BEJSON", "Format_Creator": "Elton Boehnen"}


def F(name, **extra):
    return {"name": name, "type": "string", "field_uuid": u(), **extra}


def FK(name, target, action="cascade"):
    extra = {"fk_target_entity": target}
    if action is not None:
        extra["fk_on_delete"] = action
    return F(name, **extra)


def write(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Path(path).write_text(json.dumps(doc), encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.dirs = []

    def tearDown(self):
        logging.disable(logging.NOTSET)
        for d in self.dirs:
            shutil.rmtree(d, ignore_errors=True)

    def tmp(self):
        self.dirs.append(tempfile.mkdtemp())
        return self.dirs[-1]

    def db(self, entities):
        d = self.tmp()
        m = f"{d}/105a.mfdb.bejson"
        write(m, dict(BASE, Format_Version="105a", MFDB_Version="1.40", DB_Name="T", Ref_Integrity="true",
                      Records_Type=["mfdb"], Fields=[F("entity_name"), F("file_path")],
                      Values=[[u(), n, f"data/{n.lower()}.bejson"] for n in entities]))
        for name, (fields, rows) in entities.items():
            write(f"{d}/data/{name.lower()}.bejson", dict(BASE, Format_Version="105", Records_Type=[name],
                  Parent_Hierarchy="../105a.mfdb.bejson", Fields=fields, Values=rows))
        return d, m

    def rows(self, d, name):
        return json.loads(Path(f"{d}/data/{name.lower()}.bejson").read_text())["Values"]

    def sh(self, *cmd):
        return subprocess.run(cmd, capture_output=True, timeout=60).returncode == 0

    def delete(self, lang, m, entity, ru):
        if lang == "py":
            try:
                M.mfdb_core_delete_entity_record_105(m, entity, ru)
                return True
            except Exception:
                return False
        if lang == "js":
            code = (f"require('{CORE_JS}/lib_bejson_Core_mfdb_core.js')"
                    ".mfdb_core_delete_entity_record_105(...process.argv.slice(1))")
            return self.sh("node", "-e", code, m, entity, ru)
        return self.sh("bash", "-c", f'source "{CORE_SH}/lib_bejson_Core_mfdb_core.sh"; '
                       'mfdb_core_delete_entity_record_105 "$1" "$2" "$3"', "_", m, entity, ru)

    def valid(self, lang, m):
        if lang == "py":
            return MV.validate_mfdb_database(m).valid
        if lang == "js":
            code = (f"const r=require('{CORE_JS}/lib_bejson_Core_mfdb_validator.js');"
                    "try{const x=r.validate_mfdb_database(process.argv[1]);"
                    "process.exit(x===false||(x&&x.valid===false)?1:0)}catch(e){process.exit(1)}")
            return self.sh("node", "-e", code, m)
        return self.sh("bash", "-c", f'source "{CORE_SH}/lib_bejson_Core_mfdb_validator.sh"; '
                       'mfdb_validator_validate_database "$1"', "_", m)


LANGS = ["py"] + (["js"] if shutil.which("node") else []) + (["sh"] if shutil.which("jq") else [])


class ForeignKeys(Base):
    def test_c1_self_reference(self):
        for lang in LANGS:
            for action, expect in (("restrict", None), ("cascade", 0), ("null", 1)):
                with self.subTest(lang=lang, action=action):
                    a, b, c = u(), u(), u()
                    rows = [[a, None], [b, a]] + ([[c, b]] if action == "cascade" else [])
                    d, m = self.db({"Node": ([FK("p_fk", "Node", action)], rows)})
                    ok = self.delete(lang, m, "Node", a)
                    left = self.rows(d, "Node")
                    if action == "restrict":
                        self.assertFalse(ok)
                        self.assertEqual(len(left), 2)
                    else:
                        self.assertTrue(ok)
                        self.assertEqual(len(left), expect)
                        self.assertTrue(all(r[1] is None for r in left))

    def test_c1_row_pointing_at_itself_can_be_deleted(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                a = u()
                d, m = self.db({"Node": ([FK("p_fk", "Node", "restrict")], [[a, a]])})
                self.assertTrue(self.delete(lang, m, "Node", a))
                self.assertEqual(self.rows(d, "Node"), [])

    def test_h1_unreadable_child_blocks_delete(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                a = u()
                d, m = self.db({"User": ([F("n")], [[a, "x"]]),
                                "Order": ([FK("user_fk", "User", "restrict")], [[u(), a]])})
                with open(f"{d}/data/order.bejson", "a") as fh:
                    fh.write("garbage")
                self.assertFalse(self.delete(lang, m, "User", a))
                self.assertEqual(len(self.rows(d, "User")), 1)

    def test_h2_symlink_escape_is_invalid(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                d, m = self.db({"A": ([F("n")], [])})
                outside = self.tmp() + "/a.bejson"
                shutil.move(f"{d}/data/a.bejson", outside)
                os.symlink(outside, f"{d}/data/a.bejson")
                self.assertFalse(self.valid(lang, m))

    def test_invalid_on_delete_blocks_delete(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                a = u()
                d, m = self.db({"User": ([F("n")], [[a, "x"]]),
                                "Order": ([FK("user_fk", "User", "bogus")], [[u(), a]])})
                self.assertFalse(self.delete(lang, m, "User", a))
                self.assertEqual(len(self.rows(d, "User")), 1)


class Journal(Base):
    def crashed(self):
        a, o = u(), u()
        d, m = self.db({"User": ([F("n")], [[a, "x"]]), "Order": ([FK("user_fk", "User")], [[o, a]])})
        paths = [m, f"{d}/data/user.bejson", f"{d}/data/order.bejson"]
        snap = M._mfdb_snapshot_files(paths)
        doc = json.loads(Path(paths[2]).read_text())
        doc["Values"] = []
        write(paths[2], doc)
        return d, m, snap, a

    def test_c2_recover(self):
        d, m, _, _ = self.crashed()
        self.assertTrue(M.mfdb_core_recover_journal(m))
        self.assertEqual(len(self.rows(d, "Order")), 1)
        self.assertFalse(os.path.exists(m + ".mfdb_tx_journal.json"))

    def test_c2_next_write_recovers_first(self):
        d, m, _, a = self.crashed()
        M.mfdb_core_add_entity_record_105(m, "Order", [a])
        self.assertEqual(len(self.rows(d, "Order")), 2)

    def test_h3_failed_restore_keeps_journal(self):
        d, m, snap, _ = self.crashed()
        with mock.patch("os.replace", side_effect=OSError("disk full")):
            self.assertFalse(M._mfdb_restore_files(snap, [m]))
        self.assertTrue(os.path.exists(m + ".mfdb_tx_journal.json"))
        self.assertTrue(M.mfdb_core_recover_journal(m))


class Shape(Base):
    def test_m2_m3_values_shape(self):
        for bad in ({}, "", ["ab"]):
            path = self.tmp() + "/x.bejson"
            write(path, dict(BASE, Format_Version="105", Records_Type=["A"], Fields=[F("x")], Values=bad))
            with self.subTest(lang="py", values=bad):
                self.assertFalse(V.validate_bejson(path, is_file=True).valid)
            if "sh" in LANGS:
                with self.subTest(lang="sh", values=bad):
                    self.assertFalse(self.sh("bash", "-c", f'source "{CORE_SH}/lib_bejson_Core_bejson_validator.sh"; '
                                             'bejson_validator_validate_file "$1"', "_", path))


class Locks(Base):
    def test_m4_batch_update_locks_fk_target(self):
        a, o = u(), u()
        d, m = self.db({"User": ([F("n")], [[a, "x"]]), "Order": ([FK("user_fk", "User")], [[o, a]])})
        seen, real = [], M._mfdb_acquire_sorted_locks
        def spy(paths, **kw):
            seen.extend(paths)
            return real(paths, **kw)
        with mock.patch.object(M, "_mfdb_acquire_sorted_locks", spy):
            M.mfdb_core_update_entity_record_batch_105(m, "Order", o, {"user_fk": a})
        self.assertTrue(any(str(p).endswith("user.bejson") for p in seen))


class TypeScript(Base):
    @unittest.skipUnless(shutil.which("tsc") and shutil.which("node"), "tsc/node missing")
    def test_invalid_on_delete_throws(self):
        out = self.tmp()
        subprocess.run(["tsc", "-p", "tsconfig.json", "--outDir", out], cwd=CORE_TS, check=True,
                       capture_output=True, timeout=120)
        code = f"""
        const C=require('{out}/lib_bejson_Core_mfdb_core.js'), d=(n,f,v)=>({{Format:'BEJSON',Format_Version:'105',
          Format_Creator:'Elton Boehnen',Records_Type:[n],Fields:f,Values:v}});
        const a='{u()}', docs=new Map([['User',d('User',[{json.dumps(F('n'))}],[[a,'x']])],
          ['Order',d('Order',[{json.dumps(FK('user_fk', 'User', 'bogus'))}],[['{u()}',a]])]]);
        try{{C.deleteRecord105WithIntegrity({{Ref_Integrity:'true'}},'User',a,docs);process.exit(1)}}
        catch(e){{process.exit(/fk_on_delete/.test(e.message)?0:2)}}"""
        self.assertTrue(self.sh("node", "-e", code))


if __name__ == "__main__":
    unittest.main()
