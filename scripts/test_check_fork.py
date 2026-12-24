import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class CheckForkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copy2(Path(__file__).with_name("check-fork.sh"), scripts)
        (self.root / "VERSION").write_text("0.1.0\n")
        (self.root / ".build/SourcePackages").mkdir(parents=True)
        (self.root / ".build/SourcePackages/workspace-state.json").touch()
        (self.root / "firefox-ios/bin").mkdir(parents=True)
        (self.root / "firefox-ios/bin/nimbus-fml.sh").touch()
        for name in ("pnpm", "python3", "node", "xcrun", "xcodebuild", "git"):
            tool = scripts / name
            tool.write_text("""#!/bin/bash
echo "${0##*/} $* ${DOWN_CMARK_INTEGRATION:-} ${APPSERVICES_SQLITE_INTEGRATION:-} ${GITHUB_SHA:-}" >> calls
if [[ "$1" == "rev-parse" ]]; then echo "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"; fi
if [[ "$1" == "swiftc" ]]; then
    printf '#!/bin/bash\\necho "webkit $*" >> calls\\nexit ${WEBKIT_EXIT:-0}\\n' > .build/check-youtube-blocking
    chmod +x .build/check-youtube-blocking
fi
""")
            tool.chmod(0o755)

    def check(self, *args, webkit_exit=0):
        env = {"PATH": f"{self.root}/scripts:/usr/bin:/bin", "WEBKIT_EXIT": str(webkit_exit)}
        result = subprocess.run(["./scripts/check-fork.sh", *args], cwd=self.root, env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, webkit_exit, result.stderr)
        return (self.root / "calls").read_text()

    def test_fast_checks_need_no_apple_tools(self):
        calls = self.check()
        self.assertIn("node --test", calls)
        self.assertNotIn("xcrun", calls)
        self.assertNotIn("release-ios.py", calls)

    def test_webkit_only_skips_archive(self):
        calls = self.check("--webkit")
        self.assertIn("webkit --unrelated", calls)
        self.assertNotIn("release-ios.py", calls)

    def test_native_runs_integrations_webkit_then_unsigned_archive(self):
        calls = self.check("--native")
        self.assertIn("pnpm install --frozen-lockfile", calls)
        self.assertRegex(calls, r"python3 -m unittest .* 1 1")
        self.assertLess(calls.index("webkit --unrelated"), calls.index("release-ios.py"))
        self.assertIn("--unsigned", calls)
        self.assertIn("a" * 40, calls)
        self.assertNotIn("--upload", calls)

    def test_webkit_failure_stops_archive(self):
        calls = self.check("--native", webkit_exit=3)
        self.assertNotIn("release-ios.py", calls)
