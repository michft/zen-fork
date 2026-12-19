import importlib.util
import json
import os
import plistlib
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from pathlib import Path


SCRIPT = Path(__file__).with_name("prepare-personal-device.py")


def load_generator(path: Path):
    spec = importlib.util.spec_from_file_location("prepare_personal_device", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PreparePersonalDeviceTests(unittest.TestCase):
    def test_unreviewed_and_duplicate_script_phases_stop_generation(self):
        generator = load_generator(SCRIPT)
        for name, phases in (("New Upstream Script", ["script"]), ("Swiftlint", ["script", "script"])):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "unexpected Client build phase"):
                generator.validate_client_phases(
                    {"script": {"isa": "PBXShellScriptBuildPhase", "name": name}}, {"buildPhases": phases}
                )

    def test_prepare_removes_all_extensions_and_rewrites_app_only_project(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scripts = root / "scripts"
            scripts.mkdir()
            shutil.copy2(SCRIPT, scripts / SCRIPT.name)
            app_root = root / "firefox-ios"
            source = app_root / "Client.xcodeproj"
            scheme_dir = source / "xcshareddata" / "xcschemes"
            scheme_dir.mkdir(parents=True)
            for icon in ("AppIcon_Beta", "AppIcon_Developer"):
                folder = app_root / "Client/Assets/LiquidGlassAppIcons" / f"{icon}.icon"
                (folder / "Assets").mkdir(parents=True)
                (folder / "Assets/icon.svg").touch()
                (folder / "icon.json").write_text(json.dumps({"groups": [{"layers": [{"image-name": "icon.svg"}]}]}))

            extension_types = [
                "com.apple.product-type.app-extension",
                "com.apple.product-type.app-extension.messages-sticker-pack",
                "com.apple.product-type.app-extension.messages",
            ]
            objects = {
                "PROJECT": {
                    "isa": "PBXProject",
                    "rootObject": "PROJECT",
                    "projectDirPath": "original",
                },
                "CLIENT": {
                    "isa": "PBXNativeTarget",
                    "name": "Client",
                    "buildConfigurationList": "CONFIGS",
                    "dependencies": ["DEP_EXT", "DEP_STICKER", "DEP_MESSAGES"],
                    "buildPhases": ["APP_PHASE", "EXT_PHASE", "DATA_PHASE", "LINT_PHASE"],
                },
                "EXT": {"isa": "PBXNativeTarget", "name": "Extension", "productType": extension_types[0]},
                "STICKER": {"isa": "PBXNativeTarget", "name": "Sticker", "productType": extension_types[1]},
                "MESSAGES": {"isa": "PBXNativeTarget", "name": "Messages", "productType": extension_types[2]},
                "DEP_EXT": {"isa": "PBXTargetDependency", "target": "EXT"},
                "DEP_STICKER": {"isa": "PBXTargetDependency", "target": "STICKER"},
                "DEP_MESSAGES": {"isa": "PBXTargetDependency", "target": "MESSAGES"},
                "APP_PHASE": {"isa": "PBXResourcesBuildPhase", "name": "Resources"},
                "EXT_PHASE": {"isa": "PBXCopyFilesBuildPhase", "name": "Embed App Extensions"},
                "DATA_PHASE": {"isa": "PBXShellScriptBuildPhase", "name": "Add Browser Data Transfer Activities"},
                "LINT_PHASE": {"isa": "PBXShellScriptBuildPhase", "name": "Swiftlint"},
                "CONFIGS": {"isa": "XCConfigurationList", "buildConfigurations": ["DEBUG", "RELEASE"]},
                "DEBUG": {"isa": "XCBuildConfiguration", "name": "Debug", "buildSettings": {}},
                "RELEASE": {"isa": "XCBuildConfiguration", "name": "Firefox", "buildSettings": {
                    "SWIFT_ACTIVE_COMPILATION_CONDITIONS": "MOZ_CHANNEL_RELEASE",
                }},
            }
            (source / "project.pbxproj").write_bytes(
                plistlib.dumps({"objects": objects, "rootObject": "PROJECT"})
            )
            (app_root / "Client" / "Info.plist").write_bytes(
                plistlib.dumps({"CFBundleIdentifier": "org.mozilla.ios.Fennec"})
            )
            scheme = """<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<Scheme><BuildableReference ReferencedContainer=\"container:Client.xcodeproj\"/><BuildableReference ReferencedContainer=\"container:../BrowserKit.xcodeproj\"/><ArchiveAction buildConfiguration=\"Debug\"><PreActions><ExecutionAction/></PreActions></ArchiveAction></Scheme>
"""
            (scheme_dir / "Fennec.xcscheme").write_text(scheme)
            original_project = (source / "project.pbxproj").read_bytes()

            generator = load_generator(scripts / SCRIPT.name)
            if sys.platform != "darwin":
                plutil = patch.object(generator.subprocess, "check_output",
                                      return_value=json.dumps(plistlib.loads(original_project)).encode())
                plutil.start()
                self.addCleanup(plutil.stop)
            security_patches = patch.object(generator, "apply_security_patches")
            apply_patches = security_patches.start()
            self.addCleanup(security_patches.stop)
            project = generator.prepare("ABCDE12345", "com.example.ffox.dev")
            apply_patches.assert_called_once_with(root.resolve())

            self.assertEqual(original_project, (source / "project.pbxproj").read_bytes())

            generated = plistlib.loads((project / "project.pbxproj").read_bytes())
            objects = generated["objects"]
            client = next(obj for obj in objects.values() if obj.get("name") == "Client")
            self.assertEqual(client["dependencies"], [])
            self.assertEqual(client["buildPhases"], ["APP_PHASE", "LINT_PHASE"])
            self.assertEqual(objects["DEBUG"]["buildSettings"]["MOZ_BUNDLE_DISPLAY_NAME"], "Bilby Dev")
            self.assertEqual(objects["DEBUG"]["buildSettings"]["ASSETCATALOG_COMPILER_APPICON_NAME"], "AppIcon_Beta")
            self.assertEqual(objects["DEBUG"]["buildSettings"]["MOZ_PUBLIC_URL_SCHEME"], "bilby-dev")
            self.assertEqual(objects["DEBUG"]["buildSettings"]["PRODUCT_BUNDLE_IDENTIFIER"], "com.example.ffox.dev")
            self.assertEqual(plistlib.loads((project.parent / "Info.plist").read_bytes())["ZenPersonalTeam"], True)
            self.assertTrue((project.parent / "PersonalTeam.entitlements").exists())
            rewritten_scheme = (project / "xcshareddata" / "xcschemes" / "Fennec.xcscheme").read_text()
            self.assertIn(f"container:{project}", rewritten_scheme)
            self.assertIn(f"container:{(root / 'BrowserKit.xcodeproj').resolve()}", rewritten_scheme)

            generated_files = [path for path in project.parent.rglob("*") if path.is_file()]
            for path in generated_files:
                os.utime(path, (1000, 1000))
            generator.prepare("ABCDE12345", "com.example.ffox.dev")
            self.assertEqual(apply_patches.call_count, 2)
            for path in generated_files:
                self.assertEqual(path.stat().st_mtime, 1000, path)

            debug_project = project / "project.pbxproj"
            project = generator.prepare("ABCDE12345", "com.example.ffox.dev", configuration="Release")
            self.assertEqual(debug_project.stat().st_mtime, 1000)
            objects = plistlib.loads((project / "project.pbxproj").read_bytes())["objects"]
            self.assertEqual(objects["CLIENT"]["buildPhases"], ["APP_PHASE"])
            release = next(obj for obj in objects.values()
                           if obj.get("isa") == "XCBuildConfiguration" and obj.get("name") == "Release")
            settings = release["buildSettings"]
            self.assertEqual(settings["PRODUCT_BUNDLE_IDENTIFIER"], "com.example.ffox.dev")
            self.assertEqual(settings["MOZ_BUNDLE_DISPLAY_NAME"], "BilbyBrowser")
            self.assertEqual(settings["ASSETCATALOG_COMPILER_APPICON_NAME"], "AppIcon_Developer")
            self.assertNotIn("MOZ_PUBLIC_URL_SCHEME", settings)
            self.assertEqual(settings["SWIFT_OPTIMIZATION_LEVEL"], "-O")
            self.assertEqual(settings["SWIFT_ACTIVE_COMPILATION_CONDITIONS"], "MOZ_CHANNEL_RELEASE")
            self.assertEqual(settings["ENABLE_TESTABILITY"], "NO")
            archive = ET.parse(project / "xcshareddata/xcschemes/Fennec.xcscheme").find("ArchiveAction")
            self.assertEqual(archive.get("buildConfiguration"), "Release")
            self.assertIsNone(archive.find("PreActions"))
            self.assertEqual(original_project, (source / "project.pbxproj").read_bytes())

            (folder / "Assets/icon.svg").unlink()
            with self.assertRaisesRegex(ValueError, "Missing image in AppIcon_Developer"):
                generator.prepare("ABCDE12345", "com.example.ffox.dev", configuration="Release")

            apply_patches.side_effect = ValueError("Unexpected dependency source")
            with self.assertRaisesRegex(ValueError, "Unexpected dependency source"):
                generator.prepare("ABCDE12345", "com.example.ffox.dev")


if __name__ == "__main__":
    unittest.main()
