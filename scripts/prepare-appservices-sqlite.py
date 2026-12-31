#!/usr/bin/env python3
"""Rebuild SQLite inside the pinned App Services xcframework from reviewed source, offline."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "patches/sqlite/sqlite-amalgamation-3550000.zip"
SOURCE_SHA3_256 = "d1ae05ff834bde94ce8d795034d3727ea12fae09711b96703539ba580b824214"
PATCH_DIRECTORY = ROOT / "patches/sqlite"
PATCHES = (
    "CVE-2026-154739.patch", "CVE-2026-154740.patch", "CVE-2026-161338.patch", "CVE-2026-161339.patch",
    "CVE-2026-162305.patch", "CVE-2026-162306.patch", "CVE-2026-162307.patch", "CVE-2026-162312.patch",
)
SOURCE_DIRECTORY = "sqlite-amalgamation-3550000"
OLD_SOURCE_ID = b"2025-06-28 14:00:48 2af157d77fb1304a74176eaee7fbc7c7e932d946bf25325e9c26c91db19e3079"
RELEASE_SOURCE_ID = b"2026-12-07 14:18:39 c63252be05c68d554991a6c822b67595ea358916c16f2c27d1c611000e56a985"
PREVIOUS_SOURCE_ID = b"2026-10-16 14:45:20 555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76"
PREVIOUS_BACKPORT_ID = RELEASE_SOURCE_ID + b"+fts5-20261217"
NEW_SOURCE_ID = RELEASE_SOURCE_ID + b"+security-20261231"
PATCHED_SOURCE_HASHES = {
    "sqlite3.c": "fae4732678991b74aadcd83d51d231b7d765fdd5d9fac643b3c33460c225d413",
    "sqlite3.h": "e4451fab4cd4f6e328e92d793fa3f68b79d1406155b9d8661cc05a0c01f78153",
}
XCFRAMEWORK = Path(".build/SourcePackages/artifacts/mozillarustcomponents/MozillaRustComponents/"
                   "MozillaRustComponents.xcframework")
WORKSPACE_STATE = Path(".build/SourcePackages/workspace-state.json")
ARTIFACT_CHECKSUM = "c023ad32145fd89fc819fef4e0aa78a5e7a927d2f40f7719db07ad229473f76b"
ARTIFACT_PACKAGE_IDENTITY = "mozillarustcomponents"
MEMBER = "c877a2978823c39d-sqlite3.o"
NON_SQLITE_DIGESTS = {
    "ios-arm64": "ad99ff41e5866c6d78b1ab767d1cf3c5308a4001a3a31dfd0419fd87689da9b7",
    "ios-arm64_x86_64-simulator": "6c7757fb266d98d0cdf5393457c3b04f97f2bc6b733df5e3bced2142964ba011",
}
PATCHED_OPTIONS = frozenset({
    "ATOMIC_INTRINSICS=1", "DEFAULT_AUTOVACUUM", "DEFAULT_CACHE_SIZE=-2000", "DEFAULT_FILE_FORMAT=4",
    "DEFAULT_FOREIGN_KEYS", "DEFAULT_JOURNAL_SIZE_LIMIT=-1", "DEFAULT_MMAP_SIZE=0", "DEFAULT_PAGE_SIZE=4096",
    "DEFAULT_PCACHE_INITSZ=20", "DEFAULT_RECURSIVE_TRIGGERS", "DEFAULT_SECTOR_SIZE=4096", "DEFAULT_SYNCHRONOUS=2",
    "DEFAULT_WAL_AUTOCHECKPOINT=1000", "DEFAULT_WAL_SYNCHRONOUS=2", "DEFAULT_WORKER_THREADS=0", "ENABLE_API_ARMOR",
    "ENABLE_COLUMN_METADATA", "ENABLE_DBSTAT_VTAB", "ENABLE_FTS3", "ENABLE_FTS3_PARENTHESIS", "ENABLE_FTS5",
    "ENABLE_LOAD_EXTENSION", "ENABLE_MEMORY_MANAGEMENT", "ENABLE_RTREE", "ENABLE_STAT4", "ENABLE_UNLOCK_NOTIFY",
    "HAVE_ISNAN", "MALLOC_SOFT_LIMIT=1024", "MAX_ATTACHED=10", "MAX_COLUMN=2000", "MAX_COMPOUND_SELECT=500",
    "MAX_DEFAULT_PAGE_SIZE=8192", "MAX_EXPR_DEPTH=1000", "MAX_FUNCTION_ARG=1000", "MAX_LENGTH=1000000000",
    "MAX_LIKE_PATTERN_LENGTH=50000", "MAX_MMAP_SIZE=0x7fff0000", "MAX_NPREFIX", "MAX_PAGE_COUNT=0xfffffffe",
    "MAX_PAGE_SIZE=65536", "MAX_SCHEMA=10000000", "MAX_SQL_LENGTH=1000000000", "MAX_TRIGGER_DEPTH=1000",
    "MAX_VARIABLE_NUMBER=32766", "MAX_VDBE_OP=250000000", "MAX_WORKER_THREADS=8", "SOUNDEX", "SYSTEM_MALLOC",
    "TEMP_STORE=1", "THREADSAFE=1", "USE_URI",
})
# App Services 164.0.20261203050238 slices: (SDK, architecture targets, original SHA-256).
SLICES = {
    "ios-arm64": (
        "iphoneos", {"arm64": "arm64-apple-ios15.0"},
        "df9539f7f488105c581c59fd7e32b0058ec5443f16e42580304a78646db3f6a8",
    ),
    "ios-arm64_x86_64-simulator": (
        "iphonesimulator",
        {"x86_64": "x86_64-apple-ios15.0-simulator", "arm64": "arm64-apple-ios15.0-simulator"},
        "e7cd6e773b32b9e581bca5451a2e5762e5ba081c9e07a5e352e7e3d4a1953070",
    ),
}
# libsqlite3-sys 0.35.0 bundled build flags plus rusqlite's unlock_notify feature, as App Services uses them.
DEFINES = (
    "SQLITE_CORE", "SQLITE_DEFAULT_FOREIGN_KEYS=1", "SQLITE_ENABLE_API_ARMOR", "SQLITE_ENABLE_COLUMN_METADATA",
    "SQLITE_ENABLE_DBSTAT_VTAB", "SQLITE_ENABLE_FTS3", "SQLITE_ENABLE_FTS3_PARENTHESIS", "SQLITE_ENABLE_FTS5",
    "SQLITE_ENABLE_JSON1", "SQLITE_ENABLE_LOAD_EXTENSION=1", "SQLITE_ENABLE_MEMORY_MANAGEMENT",
    "SQLITE_ENABLE_RTREE", "SQLITE_ENABLE_STAT4", "SQLITE_MAX_MMAP_SIZE=0x7fff0000",
    "SQLITE_SOUNDEX", "SQLITE_THREADSAFE=1", "SQLITE_USE_URI",
    "HAVE_USLEEP=1", "HAVE_ISNAN", "_POSIX_THREAD_SAFE_FUNCTIONS", "HAVE_LOCALTIME_R",
    "SQLITE_ENABLE_UNLOCK_NOTIFY",
)
ADDED_OPTIONS = {"MAX_SCHEMA=10000000"}
OPTION = re.compile(rb"(?<=\x00)((?:ATOMIC_|DEFAULT_|DQS|ENABLE_|HAVE_|MALLOC_|MAX_|OMIT_|SOUNDEX|SYSTEM_|TEMP_|"
                    rb"THREADSAFE|USE_)[A-Z0-9_]*(?:=[0-9A-Za-z_.-]+)?)(?=\x00)")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def options(data):
    return {match.decode() for match in OPTION.findall(data)}


def tool(*command, cwd=None):
    return subprocess.run(["xcrun", *command], cwd=cwd, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, env={**os.environ, "ZERO_AR_DATE": "1"}).stdout


def exports(path):
    return set(tool("nm", "-gUj", str(path)).decode().split())


def unpack_source(stage):
    data = SOURCE.read_bytes()
    if hashlib.sha3_256(data).hexdigest() != SOURCE_SHA3_256:
        raise ValueError("SQLite source archive does not match the reviewed sqlite.org release")
    with zipfile.ZipFile(SOURCE) as archive:
        for name in ("sqlite3.c", "sqlite3.h"):
            (stage / name).write_bytes(archive.read(f"{SOURCE_DIRECTORY}/{name}"))
    raw_c = (stage / "sqlite3.c").read_bytes()
    raw_h = (stage / "sqlite3.h").read_bytes()
    if raw_c.count(RELEASE_SOURCE_ID) != 2 or raw_h.count(RELEASE_SOURCE_ID) != 1:
        raise ValueError("SQLite source archive has an unexpected version")
    if not shutil.which("patch"):
        raise RuntimeError("Missing required tool: patch")
    patch_dir = PATCH_DIRECTORY.resolve()
    for name in PATCHES:
        patch_path = patch_dir / name
        if patch_path.is_symlink() or not patch_path.is_file() or not patch_path.resolve().is_relative_to(patch_dir):
            raise ValueError(f"Unexpected SQLite patch path: {name}")
        subprocess.run(
            ["patch", "--batch", "--forward", "-p1", "-i", str(patch_path)],
            cwd=stage, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    for name, expected_hash in PATCHED_SOURCE_HASHES.items():
        target = stage / name
        updated = target.read_bytes().replace(RELEASE_SOURCE_ID, NEW_SOURCE_ID)
        target.write_bytes(updated)
        if hashlib.sha256(updated).hexdigest() != expected_hash:
            raise ValueError("Patched SQLite source does not match the reviewed backports")
    return stage / "sqlite3.c"


def _parse_ar(data):
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("Invalid static archive header")
    pos = 8
    members = []
    while pos < len(data):
        if pos + 60 > len(data):
            raise ValueError("Truncated archive member header")
        hdr = data[pos:pos + 60]
        if hdr[58:60] != b"`\n":
            raise ValueError("Invalid archive member terminator")
        name = hdr[:16].decode("ascii").rstrip()
        size = int(hdr[48:58].decode("ascii").strip())
        if size < 0:
            raise ValueError("Negative archive member size")
        pos += 60
        if pos + size > len(data):
            raise ValueError("Truncated archive member payload")
        payload = data[pos:pos + size]
        pos += size + (size & 1)
        if name.startswith("#1/"):
            nlen = int(name[3:])
            if nlen < 0 or nlen > len(payload):
                raise ValueError("Invalid extended archive member name length")
            name = payload[:nlen].rstrip(b"\x00").decode("ascii")
            payload = payload[nlen:]
        members.append((name, payload))
    if pos != len(data):
        raise ValueError("Trailing bytes in static archive")
    return members


def _arch_archives(data):
    if len(data) < 8:
        raise ValueError("Truncated archive binary")
    if struct.unpack(">I", data[:4])[0] != 0xcafebabe:
        return [(None, data)]
    nfat = struct.unpack(">I", data[4:8])[0]
    min_offset = 8 + nfat * 20
    if nfat == 0 or min_offset > len(data):
        raise ValueError("Invalid universal binary header")
    slices = []
    occupied = []
    for index in range(nfat):
        cputype, _, offset, size, _ = struct.unpack(">IIIII", data[8 + index * 20:28 + index * 20])
        if offset < min_offset or size == 0 or offset + size > len(data):
            raise ValueError("Out-of-bounds universal binary slice")
        for prev_start, prev_end in occupied:
            if offset < prev_end and prev_start < offset + size:
                raise ValueError("Overlapping universal binary slices")
        occupied.append((offset, offset + size))
        slices.append((cputype, data[offset:offset + size]))
    return slices


def _non_sqlite_digest_and_sqlite_members(data):
    archive_digest = hashlib.sha256()
    sqlite_members = []
    for cputype, archive_bytes in _arch_archives(data):
        non_symdef = [(name, payload) for name, payload in _parse_ar(archive_bytes)
                      if not name.startswith("__.SYMDEF")]
        found = [payload for name, payload in non_symdef if name == MEMBER]
        if len(found) != 1:
            raise ValueError("App Services archive does not contain exactly one bundled SQLite object")
        sqlite_members.append(found[0])
        archive_digest.update(f"arch:{cputype}\n".encode())
        for name, payload in non_symdef:
            if name == MEMBER:
                archive_digest.update(f"member:{name}:REPLACED\n".encode())
            else:
                archive_digest.update(f"member:{name}:{len(payload)}\n".encode())
                archive_digest.update(payload)
    return archive_digest.hexdigest(), sqlite_members


def _has_previous_source(payload):
    return PREVIOUS_SOURCE_ID in payload or PREVIOUS_BACKPORT_ID + b"\x00" in payload


def _is_patched_sqlite_member(payload):
    return (
        payload.startswith(b"\xcf\xfa\xed\xfe")
        and OLD_SOURCE_ID not in payload
        and not _has_previous_source(payload)
        and NEW_SOURCE_ID + b"\x00" in payload
        and options(payload) == PATCHED_OPTIONS
    )


def _is_superseded_sqlite_member(payload):
    return (
        payload.startswith(b"\xcf\xfa\xed\xfe")
        and OLD_SOURCE_ID not in payload
        and _has_previous_source(payload)
        and NEW_SOURCE_ID not in payload
        and options(payload) == PATCHED_OPTIONS
    )


def state(path, original, non_sqlite_digest=None):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() == original:
        return "original"
    if non_sqlite_digest is None:
        return "unknown"
    try:
        actual_digest, sqlite_members = _non_sqlite_digest_and_sqlite_members(data)
    except (ValueError, UnicodeDecodeError, struct.error):
        return "unknown"
    if actual_digest == non_sqlite_digest:
        if all(_is_patched_sqlite_member(member) for member in sqlite_members):
            return "patched"
        if all(_is_superseded_sqlite_member(member) for member in sqlite_members):
            return "superseded"
    return "unknown"


def _expected_rebuild_options(old_data):
    is_original = (
        OLD_SOURCE_ID in old_data
        and not _has_previous_source(old_data)
        and NEW_SOURCE_ID not in old_data
    )
    is_superseded = (
        OLD_SOURCE_ID not in old_data
        and _has_previous_source(old_data)
        and NEW_SOURCE_ID not in old_data
    )
    if is_original:
        return options(old_data) | ADDED_OPTIONS
    if is_superseded:
        return options(old_data)
    raise ValueError("Unexpected SQLite source identifiers while rebuilding App Services")


def rebuild_archive(archive, source, sdk, target, work):
    members = tool("ar", "t", str(archive)).decode().splitlines()
    if members.count(MEMBER) != 1:
        raise ValueError("App Services archive does not contain exactly one bundled SQLite object")
    old = work / "old"
    old.mkdir()
    tool("ar", "x", str(archive), MEMBER, cwd=old)
    new = work / "new"
    new.mkdir()
    tool("--sdk", sdk, "clang", "-c", "-Os", "-g", "-ffunction-sections", "-fdata-sections", "-fPIC", "-w",
         f"-ffile-prefix-map={source.parent}=sqlite", "-target", target, *(f"-D{define}" for define in DEFINES), str(source), "-o", str(new / MEMBER))
    old_data = (old / MEMBER).read_bytes()
    new_data = (new / MEMBER).read_bytes()
    expected_options = _expected_rebuild_options(old_data)
    if NEW_SOURCE_ID not in new_data or OLD_SOURCE_ID in new_data:
        raise ValueError("Unexpected SQLite source identifiers while rebuilding App Services")
    if options(new_data) != expected_options or options(new_data) != PATCHED_OPTIONS:
        raise ValueError("Rebuilt SQLite compile options differ from App Services")
    if not exports(old / MEMBER) <= exports(new / MEMBER):
        raise ValueError("Rebuilt SQLite does not export every App Services SQLite symbol")
    tool("ar", "-r", str(archive), MEMBER, cwd=new)
    tool("ranlib", str(archive))
    if tool("ar", "t", str(archive)).decode().splitlines() != members:
        raise ValueError("App Services archive members changed while replacing SQLite")
    check = work / "check"
    check.mkdir()
    tool("ar", "x", str(archive), MEMBER, cwd=check)
    if (check / MEMBER).read_bytes() != new_data:
        raise ValueError("App Services archive did not receive the rebuilt SQLite object")


def rebuild(binary, source, sdk, targets, work):
    if not shutil.which("xcrun"):
        raise RuntimeError("Missing required tool: xcrun")
    output = work / "output"
    if len(targets) == 1:
        shutil.copyfile(binary, output)
        rebuild_archive(output, source, sdk, next(iter(targets.values())), work)
        return output
    thin = []
    for architecture, target in targets.items():
        directory = work / architecture
        directory.mkdir()
        archive = directory / "library.a"
        tool("lipo", str(binary), "-thin", architecture, "-output", str(archive))
        rebuild_archive(archive, source, sdk, target, directory)
        thin += ["-arch", architecture, str(archive)]
    tool("lipo", "-create", *thin, "-output", str(output))
    if set(tool("lipo", "-archs", str(output)).decode().split()) != set(targets):
        raise ValueError("Rebuilt App Services library has unexpected architectures")
    return output


def _validate_pinned_artifact(artifacts, expected_framework):
    if not isinstance(artifacts, list) or not all(isinstance(artifact, dict) for artifact in artifacts):
        raise ValueError("Invalid App Services artifact metadata")
    matches = [artifact for artifact in artifacts if artifact.get("targetName") == "MozillaRustComponents"]
    if len(matches) != 1:
        raise ValueError("App Services artifact metadata does not match the pinned checksum")
    artifact = matches[0]
    package_ref = artifact.get("packageRef")
    source = artifact.get("source")
    raw_path = artifact.get("path")
    if (not isinstance(package_ref, dict)
            or package_ref.get("identity") != ARTIFACT_PACKAGE_IDENTITY
            or not isinstance(source, dict)
            or source.get("checksum") != ARTIFACT_CHECKSUM):
        raise ValueError("App Services artifact metadata does not match the pinned checksum")
    if not isinstance(raw_path, str) or not raw_path:
        raise ValueError("App Services artifact metadata does not match the pinned checksum")
    candidate = Path(raw_path)
    if not candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError("App Services artifact metadata does not match the pinned checksum")
    try:
        resolved = candidate.resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise ValueError("App Services artifact metadata does not match the pinned checksum") from error
    if resolved != expected_framework:
        raise ValueError("App Services artifact metadata does not match the pinned checksum")


def apply(root=ROOT):
    root = Path(root).resolve()
    framework = root / XCFRAMEWORK
    if framework.is_symlink() or not framework.is_dir() or not framework.resolve().is_relative_to(root):
        raise ValueError("Missing App Services xcframework; restore the pinned dependency cache first")
    state_path = root / WORKSPACE_STATE
    if state_path.is_symlink() or not state_path.is_file() or not state_path.resolve().is_relative_to(root):
        raise ValueError("Missing App Services artifact metadata; resolve the pinned dependency first")
    try:
        metadata = json.loads(state_path.read_text())
    except json.JSONDecodeError as error:
        raise ValueError("Invalid App Services artifact metadata") from error
    obj = metadata.get("object") if isinstance(metadata, dict) else None
    artifacts = obj.get("artifacts") if isinstance(obj, dict) else None
    if not isinstance(artifacts, list):
        raise ValueError("Invalid App Services artifact metadata")
    _validate_pinned_artifact(artifacts, framework.resolve())
    binaries = {}
    for name, (_, _, original) in SLICES.items():
        binary = framework / name / "MozillaRustComponents.framework/MozillaRustComponents"
        if binary.is_symlink() or not binary.is_file() or not binary.resolve().is_relative_to(framework.resolve()):
            raise ValueError(f"Unexpected App Services library path: {name}")
        binaries[name] = (binary, state(binary, original, NON_SQLITE_DIGESTS[name]))
    if all(current == "patched" for _, current in binaries.values()):
        return False
    if any(current == "unknown" for _, current in binaries.values()):
        raise ValueError("App Services library changed; review the SQLite replacement before building")
    with tempfile.TemporaryDirectory(prefix="appservices-sqlite-") as directory:
        stage = Path(directory)
        source = unpack_source(stage)
        outputs = {}
        for name, (binary, current) in binaries.items():
            if current == "patched":
                continue
            sdk, targets, _ = SLICES[name]
            work = stage / name
            work.mkdir()
            outputs[name] = rebuild(binary, source, sdk, targets, work)
        for name, output in outputs.items():
            target = binaries[name][0]
            with tempfile.NamedTemporaryFile(prefix=".appservices-sqlite-", dir=target.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(output.read_bytes())
            try:
                temporary.chmod(stat.S_IMODE(target.stat().st_mode))
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        changed = apply(args.root)
    except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        print(f"App Services SQLite preparation failed: {error}", file=sys.stderr)
        return 1
    print("App Services SQLite 3.55.0 (security backports) rebuilt." if changed
          else "App Services SQLite 3.55.0 (security backports) already verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
