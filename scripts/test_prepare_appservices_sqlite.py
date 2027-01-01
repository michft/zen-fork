import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parent.parent


def load_helper():
    spec = importlib.util.spec_from_file_location("prepare_appservices_sqlite",
                                                  ROOT / "scripts/prepare-appservices-sqlite.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


CACHE = ROOT / load_helper().XCFRAMEWORK


def make_ar(members):
    out = bytearray(b"!<arch>\n")
    for name, payload in members:
        encoded = name.encode("ascii")
        if len(encoded) > 16 or " " in name:
            body = encoded + payload
            field = f"#1/{len(encoded)}".ljust(16).encode("ascii")
        else:
            body = payload
            field = name.ljust(16).encode("ascii")
        header = field + b"0           0     0     100644  " + f"{len(body):<10}".encode("ascii") + b"`\n"
        out.extend(header)
        out.extend(body)
        if len(body) & 1:
            out.append(0x0A)
    return bytes(out)


def write_artifact_metadata(root, helper, checksum, path=None, identity="mozillarustcomponents"):
    path_value = str((root / helper.XCFRAMEWORK).resolve()) if path is None else path
    metadata_path = root / helper.WORKSPACE_STATE
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    artifact = {
        "packageRef": {"identity": identity},
        "targetName": "MozillaRustComponents",
        "source": {"checksum": checksum},
        "path": path_value,
    }
    metadata_path.write_text(json.dumps({"object": {"artifacts": [artifact]}}))


class AppServicesSQLitePreparationTests(unittest.TestCase):
    def setUp(self):
        self.helper = load_helper()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.binaries = {}
        slices = {}
        digests = {}
        for name, (sdk, targets, _) in self.helper.SLICES.items():
            binary = self.root / self.helper.XCFRAMEWORK / name / "MozillaRustComponents.framework/MozillaRustComponents"
            binary.parent.mkdir(parents=True)
            other = b"other object " + name.encode()
            sqlite = b"\xcf\xfa\xed\xfe" + self.helper.OLD_SOURCE_ID
            binary.write_bytes(make_ar([("other.o", other), (self.helper.MEMBER, sqlite)]))
            self.binaries[name] = binary
            slices[name] = (sdk, targets, hashlib.sha256(binary.read_bytes()).hexdigest())
            digests[name] = self.helper._non_sqlite_digest_and_sqlite_members(binary.read_bytes())[0]
        write_artifact_metadata(self.root, self.helper, self.helper.ARTIFACT_CHECKSUM)
        self.helper.SLICES = slices
        self.helper.NON_SQLITE_DIGESTS = digests

    def contents(self):
        return {name: binary.read_bytes() for name, binary in self.binaries.items()}

    def write_patched(self, extra_other=b"", option_set=None, source_id=None):
        options = sorted(self.helper.PATCHED_OPTIONS if option_set is None else option_set)
        options_bytes = b"\x00" + "\x00".join(options).encode() + b"\x00"
        marker = self.helper.NEW_SOURCE_ID if source_id is None else source_id
        for name, binary in self.binaries.items():
            other = b"other object " + name.encode() + extra_other
            sqlite = b"\xcf\xfa\xed\xfe" + marker + options_bytes
            binary.write_bytes(make_ar([("other.o", other), (self.helper.MEMBER, sqlite)]))

    def test_patched_libraries_are_verified_without_tools(self):
        self.write_patched()
        with patch.object(self.helper, "tool", side_effect=AssertionError("unexpected tool use")):
            self.assertFalse(self.helper.apply(self.root))

    def test_old_artifact_metadata_rejects_already_patched_libraries(self):
        self.write_patched()
        write_artifact_metadata(self.root, self.helper, "3b6ba6137e00e94bbb68ca61bd948bb99b79e2e5417c1cb9d20ac44dc3daa551")
        with self.assertRaisesRegex(ValueError, "metadata does not match"):
            self.helper.apply(self.root)

    def test_changed_app_services_library_is_rejected_without_edits(self):
        self.binaries["ios-arm64"].write_bytes(b"different App Services release")
        before = self.contents()
        with self.assertRaisesRegex(ValueError, "review the SQLite replacement"):
            self.helper.apply(self.root)
        self.assertEqual(self.contents(), before)

    def test_unreviewed_sqlite_source_is_rejected_without_edits(self):
        source = self.root / "sqlite.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr(f"{self.helper.SOURCE_DIRECTORY}/sqlite3.c", "int tampered;")
            archive.writestr(f"{self.helper.SOURCE_DIRECTORY}/sqlite3.h", self.helper.NEW_SOURCE_ID.decode())
        self.helper.SOURCE = source
        before = self.contents()
        with patch.object(self.helper.shutil, "which", return_value="/usr/bin/xcrun"), \
                self.assertRaisesRegex(ValueError, "reviewed sqlite.org release"):
            self.helper.apply(self.root)
        self.assertEqual(self.contents(), before)

    def test_missing_cache_is_an_actionable_error(self):
        shutil.rmtree(self.root / ".build")
        with self.assertRaisesRegex(ValueError, "restore the pinned dependency cache"):
            self.helper.apply(self.root)

    def test_library_symlink_is_rejected(self):
        binary = self.binaries["ios-arm64"]
        outside = self.root / "outside"
        outside.write_bytes(binary.read_bytes())
        binary.unlink()
        binary.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "Unexpected App Services library path"):
            self.helper.apply(self.root)

    def test_tracked_source_matches_reviewed_release(self):
        data = self.helper.SOURCE.read_bytes()
        self.assertEqual(hashlib.sha3_256(data).hexdigest(), self.helper.SOURCE_SHA3_256)
        with zipfile.ZipFile(self.helper.SOURCE) as archive:
            header = archive.read(f"{self.helper.SOURCE_DIRECTORY}/sqlite3.h")
        self.assertIn(b'#define SQLITE_VERSION        "3.55.0"', header)
        self.assertIn(self.helper.RELEASE_SOURCE_ID, header)
        stage = self.root / "unpacked"
        stage.mkdir()
        source = self.helper.unpack_source(stage)
        for name, expected_hash in self.helper.PATCHED_SOURCE_HASHES.items():
            self.assertEqual(self.helper.digest(stage / name), expected_hash)
        self.assertEqual(source.read_bytes().count(self.helper.NEW_SOURCE_ID), 2)
        self.assertEqual((stage / "sqlite3.h").read_bytes().count(self.helper.NEW_SOURCE_ID), 1)

    def test_compile_options_parse_adjacent_strings(self):
        data = b"\x00ENABLE_FTS5\x00MAX_SCHEMA=10000000\x00THREADSAFE=1\x00COMPILER=clang\x00"
        self.assertEqual(self.helper.options(data), {"ENABLE_FTS5", "MAX_SCHEMA=10000000", "THREADSAFE=1"})

    def test_device_and_ci_preparation_apply_both_security_patches(self):
        for script in ("prepare-personal-device.py", "prepare-ci-dependencies.py"):
            spec = importlib.util.spec_from_file_location(script[:-3].replace("-", "_"), ROOT / "scripts" / script)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            names, roots = [], []

            def spec_for(name, path):
                names.append(Path(path).name)
                return SimpleNamespace(loader=SimpleNamespace(
                    exec_module=lambda loaded: setattr(loaded, "apply", roots.append)))

            with patch.object(module.importlib.util, "spec_from_file_location", side_effect=spec_for), \
                    patch.object(module.importlib.util, "module_from_spec", side_effect=lambda _: SimpleNamespace()):
                module.apply_security_patches(self.root)
            self.assertEqual(names, ["prepare-down-security.py", "prepare-appservices-sqlite.py"], script)
            self.assertEqual(roots, [self.root, self.root], script)

    def test_symlinked_framework_is_rejected(self):
        real_framework = self.root / "outside-framework"
        link = self.root / self.helper.XCFRAMEWORK
        shutil.move(link, real_framework)
        link.symlink_to(real_framework)
        with self.assertRaises(ValueError):
            self.helper.apply(self.root)

    def test_metadata_symlink_is_rejected(self):
        target = self.root / "real-workspace-state.json"
        link = self.root / self.helper.WORKSPACE_STATE
        shutil.move(link, target)
        link.symlink_to(target)
        with self.assertRaises(ValueError):
            self.helper.apply(self.root)

    def test_malformed_metadata_is_rejected_cleanly(self):
        metadata = self.root / self.helper.WORKSPACE_STATE
        for payload in (
            "{not json",
            "[]",
            json.dumps({"object": []}),
            json.dumps({"object": {"artifacts": "bad"}}),
            json.dumps({"object": {"artifacts": [None, {"targetName": "MozillaRustComponents", "source": "bad"}]}}),
        ):
            metadata.write_text(payload)
            with self.assertRaises(ValueError):
                self.helper.apply(self.root)
            self.assertEqual(self.helper.main(["--root", str(self.root)]), 1)

    def test_mismatched_artifact_path_is_rejected(self):
        wrong_framework = self.root / "other/MozillaRustComponents.xcframework"
        wrong_framework.mkdir(parents=True)
        write_artifact_metadata(self.root, self.helper, self.helper.ARTIFACT_CHECKSUM, path=str(wrong_framework.resolve()))
        with self.assertRaises(ValueError):
            self.helper.apply(self.root)

    def test_modified_patched_library_is_rejected(self):
        for binary in self.binaries.values():
            binary.write_bytes(b"library " + self.helper.NEW_SOURCE_ID)
        before = self.contents()
        with self.assertRaisesRegex(ValueError, "review the SQLite replacement"):
            self.helper.apply(self.root)
        self.assertEqual(self.contents(), before)

        self.write_patched(extra_other=b"tampered")
        before = self.contents()
        with self.assertRaisesRegex(ValueError, "review the SQLite replacement"):
            self.helper.apply(self.root)
        self.assertEqual(self.contents(), before)

        self.write_patched(option_set=set(self.helper.PATCHED_OPTIONS) - {"ENABLE_FTS5"})
        before = self.contents()
        with self.assertRaisesRegex(ValueError, "review the SQLite replacement"):
            self.helper.apply(self.root)
        self.assertEqual(self.contents(), before)

    def test_invalid_artifact_paths_and_identities_are_rejected(self):
        metadata = self.root / self.helper.WORKSPACE_STATE
        framework_resolved = (self.root / self.helper.XCFRAMEWORK).resolve()
        bad_dotdot = f"{framework_resolved.parent}/missing/../MozillaRustComponents.xcframework"
        for path_value, identity in (
            ("MozillaRustComponents.xcframework", "mozillarustcomponents"),
            (bad_dotdot, "mozillarustcomponents"),
            (str(framework_resolved), "wrong-package"),
        ):
            write_artifact_metadata(self.root, self.helper, self.helper.ARTIFACT_CHECKSUM,
                                    path=path_value, identity=identity)
            with self.assertRaises(ValueError):
                self.helper.apply(self.root)

        valid_record = {
            "packageRef": {"identity": "mozillarustcomponents"},
            "targetName": "MozillaRustComponents",
            "source": {"checksum": self.helper.ARTIFACT_CHECKSUM},
            "path": str(framework_resolved),
        }
        conflicting_record = {
            "packageRef": {"identity": "other"},
            "targetName": "MozillaRustComponents",
            "source": {"checksum": "0" * 64},
            "path": str(self.root / "other"),
        }
        metadata.write_text(json.dumps({"object": {"artifacts": [valid_record, conflicting_record]}}))
        with self.assertRaises(ValueError):
            self.helper.apply(self.root)

    def test_previous_355_backports_require_rebuild(self):
        previous = self.helper.RELEASE_SOURCE_ID + b"+fts5-20261217"
        self.write_patched(source_id=previous)
        for name, (_, _, digest) in self.helper.SLICES.items():
            binary = self.binaries[name]
            self.assertEqual(self.helper.state(binary, digest, self.helper.NON_SQLITE_DIGESTS[name]), "superseded")
            self.assertEqual(self.helper._expected_rebuild_options(binary.read_bytes()), self.helper.PATCHED_OPTIONS)

    def test_unknown_backport_suffix_is_rejected(self):
        for marker in (self.helper.PREVIOUS_BACKPORT_ID, self.helper.NEW_SOURCE_ID):
            self.write_patched(source_id=marker + b"-unknown")
            with self.assertRaisesRegex(ValueError, "review the SQLite replacement"):
                self.helper.apply(self.root)

    def test_superseded_sqlite_libraries_rebuild_and_reject_tampered(self):
        self.write_patched(source_id=self.helper.PREVIOUS_SOURCE_ID + b"+fts5-20261217")
        for name, (_, _, digest) in self.helper.SLICES.items():
            actual_state = self.helper.state(self.binaries[name], digest, self.helper.NON_SQLITE_DIGESTS[name])
            self.assertEqual(actual_state, "superseded")
        with patch.object(self.helper, "unpack_source", return_value=self.root / "sqlite3.c") as unpack, \
                patch.object(self.helper, "rebuild", side_effect=lambda binary, *_: binary) as rebuild:
            self.assertTrue(self.helper.apply(self.root))
        unpack.assert_called_once()
        self.assertEqual(rebuild.call_count, len(self.binaries))

        self.write_patched(extra_other=b"tampered", source_id=self.helper.PREVIOUS_SOURCE_ID)
        before = self.contents()
        with self.assertRaisesRegex(ValueError, "review the SQLite replacement"):
            self.helper.apply(self.root)
        self.assertEqual(self.contents(), before)

    def test_tampered_sqlite_patch_is_rejected_without_edits(self):
        patch_dir = self.root / "patches"
        shutil.copytree(self.helper.PATCH_DIRECTORY, patch_dir, ignore=shutil.ignore_patterns("*.zip"))
        patch_file = patch_dir / self.helper.PATCHES[0]
        patch_file.write_text(patch_file.read_text().replace("FTS5_DATA_PADDING 20", "FTS5_DATA_PADDING 21"))
        self.helper.PATCH_DIRECTORY = patch_dir
        before = self.contents()
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            self.helper.apply(self.root)
        self.assertEqual(self.contents(), before)

@unittest.skipUnless(os.environ.get("APPSERVICES_SQLITE_INTEGRATION") == "1" and shutil.which("xcrun"),
                     "set APPSERVICES_SQLITE_INTEGRATION=1 with Xcode installed")
class AppServicesSQLiteIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.helper = load_helper()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def sqlite(self, source_directory, program, *args, sanitize=True):
        executable = self.root / "sqlite-test"
        flags = [f"-D{define}" for define in self.helper.DEFINES]
        if sanitize:
            flags.append("-fsanitize=address")
        subprocess.run(["xcrun", "clang", "-g", "-O1", "-w", *flags, "-I", str(source_directory),
                        str(program), str(source_directory / "sqlite3.c"), "-o", str(executable)], check=True)
        return subprocess.run([str(executable), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def test_fts5_regressions_and_app_services_tables(self):
        source = self.root / "source"
        source.mkdir()
        self.helper.unpack_source(source)
        n = 216
        cols = ",".join(f"c{i}" for i in range(n))
        rows = ",".join(f"({5 + i * (i + 1) // 2},'ab')" for i in range(n))
        extra = ",".join(
            f"CASE WHEN dr.i=2 AND vv.term='aa' THEN replace(hex(zeroblob(126)),'00','x ')"
            f"||replace(hex(zeroblob({64 + (1 if i == n - 1 else 0)})),'00','aa ') END"
            for i in range(1, n)
        )
        sql_154740 = (
            f"CREATE VIRTUAL TABLE ft_p USING fts5({cols},pad,last,content='');"
            f"INSERT INTO ft_p(rowid,c0) VALUES(3,'aa'),(4,'zz');"
            f"INSERT INTO ft_p(rowid,last) VALUES {rows};"
            f"INSERT INTO ft_p(rowid,c0) VALUES(1000000,replace(hex(zeroblob(270)),'00','ab '));"
            f"CREATE VIRTUAL TABLE vv USING fts5vocab(ft_p,instance);"
            f"CREATE TABLE dr(i INTEGER PRIMARY KEY,low TEXT);"
            f"INSERT INTO dr VALUES(1,'zz'),(2,'a');"
            f"BEGIN;"
            f"INSERT INTO ft_p(rowid,ft_p,{cols}) "
            f"SELECT CASE WHEN dr.i=1 THEN 2 ELSE 3 END,"
            f" CASE WHEN dr.i=2 AND vv.term='a0' THEN 'delete' END,"
            f" CASE WHEN dr.i=1 THEN 'a0 aa' WHEN vv.term='a0' THEN 'aa'"
            f" ELSE 'aa '||replace(hex(zeroblob(125)),'00','x ')||'aa '||replace(hex(zeroblob(63)),'00','aa ') END,"
            f" {extra} "
            f"FROM dr CROSS JOIN vv WHERE vv.term>=dr.low LIMIT 3;"
            f"COMMIT;"
            f"SELECT count(*) FROM ft_p('a*');"
        )
        sql_file = self.root / "fts5_154740.sql"
        sql_file.write_text(sql_154740)
        program = self.root / "fts5.c"
        program.write_text(r"""
#include <stdio.h>
#include <stdlib.h>
#include "sqlite3.h"
static int row(void *p, int n, char **v, char **c) { printf("%s\n", v[0] ? v[0] : "NULL"); return 0; }
int main(int argc, char **argv) {
  sqlite3 *db;
  char *error = 0;
  sqlite3_open(":memory:", &db);
  int rc = sqlite3_exec(db,
    "CREATE VIRTUAL TABLE t1 USING fts5(x, detail=none);"
    "WITH RECURSIVE c(x) AS (VALUES(1) UNION ALL SELECT x+1 FROM c WHERE x<55)"
    " INSERT INTO t1(rowid, x) SELECT x, 'ab' FROM c;"
    "INSERT INTO t1(rowid, x) VALUES(-9223372036854775808, 'abc');"
    "SELECT count(*) FROM t1('a*');"
    "CREATE VIRTUAL TABLE amp_fts USING fts5(full_keywords, title, content='', contentless_delete=1,"
    " tokenize=\"porter unicode61 remove_diacritics 2 tokenchars '''-'\");"
    "INSERT INTO amp_fts(rowid, full_keywords, title) VALUES(1, 'running shoes', 'Shoe Shop'),"
    " (2, 'caf\xC3\xA9 menu', 'Caf\xC3\xA9'), (3, 'run-club', 'Clubs');"
    "DELETE FROM amp_fts WHERE rowid = 1;"
    "SELECT group_concat(rowid) FROM (SELECT rowid FROM amp_fts WHERE amp_fts MATCH 'run* OR cafe' ORDER BY rowid);"
    "SELECT rowid FROM amp_fts WHERE amp_fts MATCH 'title: cafe';"
    "SELECT count(*) FROM amp_fts WHERE amp_fts MATCH 'title: menu';"
    "CREATE VIRTUAL TABLE ft_near USING fts5(body, tokenize=ascii);"
    "INSERT INTO ft_near(ft_near, rank) VALUES('pgsz', 65536);"
    "INSERT INTO ft_near(rowid, body) VALUES"
    "  (1, replace(hex(zeroblob(16350)), '00', 'a ')"
    "      || replace(hex(zeroblob(45)), '00', 'x ') || 'a '"
    "      || replace(hex(zeroblob(94)), '00', 'x ') || 'a '"
    "      || replace(hex(zeroblob(94)), '00', 'x ') || 'a '"
    "      || replace(hex(zeroblob(49171)), '00', 'a ')),"
    "  (9223372036854775807, 'a ' || printf('%.62c','c')"
    "      || CAST(x'81' AS TEXT) || printf('%.64c','e'));"
    "SELECT rowid FROM ft_near('NEAR(aa aa, 2147483600)') LIMIT 1;"
    "INSERT INTO ft_near(ft_near) VALUES('integrity-check');"
    "CREATE VIRTUAL TABLE docs USING fts5(body);"
    "BEGIN;"
    "INSERT INTO docs VALUES('red fox');"
    "SAVEPOINT edit;"
    "INSERT INTO docs VALUES('red bird');"
    "ROLLBACK TO edit;"
    "RELEASE edit;"
    "COMMIT;"
    "SELECT highlight(docs,0,'[',']') FROM docs('red') ORDER BY rank;"
    "CREATE VIRTUAL TABLE words USING fts5vocab(docs,row);"
    "SELECT group_concat(term) FROM (SELECT term FROM words ORDER BY term);"
    "SELECT typeof(docs) FROM docs('*id');"
    "CREATE VIRTUAL TABLE boxes USING rtree(id,x1,x2,+label);"
    "INSERT INTO boxes VALUES(1,0,4,'park');"
    "SELECT label FROM boxes WHERE x1<=1 AND x2>=1;"
    "CREATE VIRTUAL TABLE history USING fts4(title);"
    "INSERT INTO history VALUES('red fox');"
    "INSERT INTO history VALUES('red bird');"
    "INSERT INTO history(history) VALUES('merge=8,2');"
    "SELECT count(*) FROM history WHERE title MATCH 'red';"
    "WITH paths(k) AS (SELECT printf('%0300d',1) UNION ALL SELECT 'short')"
    " SELECT value FROM paths,json_each(json_object(k,7),'$.'||k);"
    "SELECT sqlite_version();"
    "SELECT sqlite_source_id();", row, 0, &error);
  if (rc != SQLITE_OK) { fprintf(stderr, "%s\n", error); return 1; }
  sqlite3_close(db);

  FILE *f = fopen(argv[1], "rb");
  if (!f) { fprintf(stderr, "missing sql file\n"); return 1; }
  fseek(f, 0, SEEK_END);
  long sz = ftell(f);
  fseek(f, 0, SEEK_SET);
  char *sql = malloc((size_t)sz + 1);
  fread(sql, 1, (size_t)sz, f);
  sql[sz] = '\0';
  fclose(f);
  sqlite3_open(":memory:", &db);
  rc = sqlite3_exec(db, sql, row, 0, &error);
  free(sql);
  if (rc != SQLITE_OK) { fprintf(stderr, "%s\n", error); return 1; }
  sqlite3_close(db);
  return 0;
}
""")
        result = self.sqlite(source, program, str(sql_file))
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertEqual(lines, [
            "56", "2,3", "2", "0", "[red] fox", "fox,red", "null", "park", "2", "7", "7",
            "3.55.0", self.helper.NEW_SOURCE_ID.decode(), "219",
        ])
        self.assertNotIn("AddressSanitizer", result.stderr)

    @unittest.skipUnless(CACHE.is_dir(), "restore the App Services dependency cache")
    def test_real_libraries_are_rebuilt_once_and_keep_architectures(self):
        metadata = self.root / self.helper.WORKSPACE_STATE
        metadata.parent.mkdir(parents=True)
        text = (ROOT / self.helper.WORKSPACE_STATE).read_text()
        metadata.write_text(text.replace(str(ROOT), str(self.root)))
        members = {}
        needs_rebuild = False
        for name, (_, _, digest) in self.helper.SLICES.items():
            relative = self.helper.XCFRAMEWORK / name / "MozillaRustComponents.framework/MozillaRustComponents"
            target = self.root / relative
            target.parent.mkdir(parents=True)
            shutil.copyfile(ROOT / relative, target)
            slice_state = self.helper.state(target, digest, self.helper.NON_SQLITE_DIGESTS[name])
            self.assertIn(slice_state, ("original", "superseded", "patched"))
            needs_rebuild = needs_rebuild or slice_state != "patched"
            members[name] = subprocess.run(["xcrun", "lipo", "-archs", str(target)], check=True,
                                           stdout=subprocess.PIPE, text=True).stdout.split()
        self.assertEqual(self.helper.apply(self.root), needs_rebuild)
        self.assertFalse(self.helper.apply(self.root))
        for name, architectures in members.items():
            target = self.root / self.helper.XCFRAMEWORK / name / "MozillaRustComponents.framework/MozillaRustComponents"
            data = target.read_bytes()
            self.assertNotIn(self.helper.OLD_SOURCE_ID, data)
            self.assertIn(self.helper.NEW_SOURCE_ID, data)
            self.assertEqual(subprocess.run(["xcrun", "lipo", "-archs", str(target)], check=True,
                                            stdout=subprocess.PIPE, text=True).stdout.split(), architectures)


if __name__ == "__main__":
    unittest.main()
