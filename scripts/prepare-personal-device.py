#!/usr/bin/env python3
"""Prepare an isolated, app-only Xcode project for Personal Team device builds."""

import argparse
import copy
import hashlib
import importlib.util
import json
import plistlib
import re
import shutil
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET


def apply_security_patches(root):
    for name in ("prepare-down-security.py", "prepare-appservices-sqlite.py"):
        spec = importlib.util.spec_from_file_location(name[:-3].replace("-", "_"), Path(__file__).with_name(name))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.apply(root)


def write_if_changed(path, data):
    if not path.is_file() or path.read_bytes() != data:
        path.write_bytes(data)


def validate_client_phases(objects, client):
    allowed = {
        "PBXCopyFilesBuildPhase": {"Copy Frameworks", "Embed App Extensions"},
        "PBXShellScriptBuildPhase": {
            "Swiftlint", "Populate test-fixtures script", "Populate reader-mode script",
            "Glean SDK Generator Script", "Nimbus Feature Manifest Generator Script",
            "Conditionally Add Optional Resources", "Strip Symbols",
            "Add Browser Data Transfer Activities", "4368F81027955AE80013419B",
        },
    }
    for key in client["buildPhases"]:
        phase = objects[key]
        kind = phase["isa"]
        if kind in ("PBXSourcesBuildPhase", "PBXResourcesBuildPhase", "PBXFrameworksBuildPhase"):
            continue
        name = phase.get("name", key)
        if name not in allowed.get(kind, set()):
            raise ValueError(f"Review unexpected Client build phase before building: {kind} {name}")
        allowed[kind].remove(name)


def validate_icon(app_root, icon):
    folder = app_root / "Client/Assets/LiquidGlassAppIcons" / f"{icon}.icon"
    manifest = json.loads((folder / "icon.json").read_text())
    images = [layer["image-name"] for group in manifest["groups"] for layer in group["layers"]
              if "image-name" in layer]
    if not images or any(not (folder / "Assets" / name).is_file() for name in images):
        raise ValueError(f"Missing image in {icon}")


def prepare(team: str, bundle_id: str, configuration: str = "Debug") -> Path:
    if not re.fullmatch(r"[A-Z0-9]{10}", team):
        raise ValueError("Expected a 10-character Apple development team ID")
    if not re.fullmatch(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", bundle_id):
        raise ValueError("Expected a reverse-domain bundle identifier")
    if configuration not in ("Debug", "Release"):
        raise ValueError("Expected Debug or Release configuration")

    root = Path(__file__).resolve().parent.parent
    apply_security_patches(root)
    app_root = root / "firefox-ios"
    source = app_root / "Client.xcodeproj"
    debug = configuration == "Debug"
    output = root / ".build" / ("personal-device" if debug else "release-project")
    project = output / "Client.xcodeproj"
    shutil.copytree(source, project, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("xcuserdata", "project.pbxproj", "Fennec.xcscheme"),
                    copy_function=lambda src, dst: write_if_changed(Path(dst), Path(src).read_bytes()))
    data = json.loads(subprocess.check_output([
        "plutil", "-convert", "json", "-o", "-", str(source / "project.pbxproj")
    ]))
    objects = data["objects"]
    if configuration == "Release":
        for key, obj in list(objects.items()):
            if obj["isa"] != "XCConfigurationList":
                continue
            configs = obj["buildConfigurations"]
            if any(objects[config]["name"] == "Release" for config in configs):
                continue
            base = next((config for config in configs if objects[config]["name"] == "Firefox"),
                        next(config for config in configs if objects[config]["name"] == "Debug"))
            release_key = hashlib.sha256(f"fork-release-{key}".encode()).hexdigest()[:24].upper()
            objects[release_key] = copy.deepcopy(objects[base])
            objects[release_key]["name"] = "Release"
            objects[release_key]["buildSettings"].update({
                "SWIFT_OPTIMIZATION_LEVEL": "-O",
                "SWIFT_COMPILATION_MODE": "wholemodule",
                "ENABLE_TESTABILITY": "NO",
            })
            configs.append(release_key)
    objects[data["rootObject"]]["projectDirPath"] = str(app_root)
    client = next(obj for obj in objects.values()
                  if obj["isa"] == "PBXNativeTarget" and obj["name"] == "Client")
    validate_client_phases(objects, client)
    icon = "AppIcon_Beta" if debug else "AppIcon_Developer"
    validate_icon(app_root, icon)
    extensions = {key for key, obj in objects.items()
                  if ".app-extension" in obj.get("productType", "")}
    stripped_phases = {"Embed App Extensions", "Add Browser Data Transfer Activities"}
    if configuration == "Release":
        stripped_phases.add("Swiftlint")
    client["dependencies"] = [key for key in client["dependencies"]
                              if objects[key].get("target") not in extensions]
    client["buildPhases"] = [key for key in client["buildPhases"]
                             if objects[key].get("name") not in stripped_phases]

    info = plistlib.loads((app_root / "Client" / "Info.plist").read_bytes())
    info["ZenPersonalTeam"] = True
    info_path = output / "Info.plist"
    write_if_changed(info_path, plistlib.dumps(info))
    entitlements = output / "PersonalTeam.entitlements"
    write_if_changed(entitlements, plistlib.dumps({
        "keychain-access-groups": ["$(AppIdentifierPrefix)$(PRODUCT_BUNDLE_IDENTIFIER)"]
    }))
    configurations = objects[client["buildConfigurationList"]]["buildConfigurations"]
    selected = [objects[key]["buildSettings"] for key in configurations if objects[key]["name"] == configuration]
    if len(selected) != 1:
        raise ValueError(f"Expected one Client {configuration} configuration")
    settings = selected[0]
    settings.update({
        "CODE_SIGN_ENTITLEMENTS": str(entitlements),
        "CODE_SIGN_STYLE": "Automatic",
        "DEVELOPMENT_TEAM": team,
        "INFOPLIST_FILE": str(info_path),
        "MOZ_BUNDLE_ID": bundle_id,
        "MOZ_BUNDLE_DISPLAY_NAME": "Bilby Dev" if debug else "BilbyBrowser",
        "ASSETCATALOG_COMPILER_APPICON_NAME": icon,
        "PRODUCT_BUNDLE_IDENTIFIER": bundle_id,
        "PROVISIONING_PROFILE_SPECIFIER": "",
    })
    if debug:
        settings["MOZ_PUBLIC_URL_SCHEME"] = "bilby-dev"
    write_if_changed(project / "project.pbxproj", plistlib.dumps(data))

    scheme_path = project / "xcshareddata" / "xcschemes" / "Fennec.xcscheme"
    scheme = ET.parse(source / scheme_path.relative_to(project))
    if configuration == "Release":
        archive = scheme.find("ArchiveAction")
        if archive is not None:
            archive.set("buildConfiguration", "Release")
            for actions in archive.findall("PreActions"):
                archive.remove(actions)
    for reference in scheme.findall(".//BuildableReference"):
        container = reference.get("ReferencedContainer", "")
        if container == "container:Client.xcodeproj":
            reference.set("ReferencedContainer", "container:" + str(project))
        elif container.startswith("container:../"):
            reference.set("ReferencedContainer", "container:" + str((app_root / container[10:]).resolve()))
    write_if_changed(scheme_path, ET.tostring(scheme.getroot(), encoding="utf-8", xml_declaration=True))
    return project


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", required=True)
    parser.add_argument("--bundle-id", required=True)
    parser.add_argument("--configuration", choices=("Debug", "Release"), default="Debug")
    args = parser.parse_args()
    print(prepare(args.team, args.bundle_id, args.configuration))
