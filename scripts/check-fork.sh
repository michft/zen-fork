#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

mode=${1:-}
if [[ $# -gt 1 || ($mode != "" && $mode != --webkit && $mode != --native) ]]; then
    echo "Usage: $0 [--webkit|--native]" >&2
    exit 2
fi

if [[ $mode == --native ]]; then
    if [[ ! -f .build/SourcePackages/workspace-state.json || ! -f firefox-ios/bin/nimbus-fml.sh ]]; then
        echo "Prepare the Mac dependencies first. See docs/github-releases.md." >&2
        exit 1
    fi
    commit=$(git rev-parse HEAD)
    changes=$(git status --porcelain)
    xcodebuild -version
    pnpm install --frozen-lockfile
    export DOWN_CMARK_INTEGRATION=1 APPSERVICES_SQLITE_INTEGRATION=1
fi

python3 -m unittest scripts.test_check_fork scripts.test_deploy_device scripts.test_prepare_personal_device \
    scripts.test_release_ios scripts.test_prepare_ci_dependencies \
    scripts.test_prepare_down_security scripts.test_prepare_appservices_sqlite
node --test scripts/test-fast-uri-security.mjs scripts/test-youtube-blocking.mjs scripts/test-webpack-entries.mjs

if [[ -n $mode ]]; then
    node scripts/build-youtube-blocking.mjs
    mkdir -p .build
    xcrun swiftc -framework Cocoa -framework WebKit scripts/check-youtube-blocking.swift -o .build/check-youtube-blocking
    .build/check-youtube-blocking
    .build/check-youtube-blocking --disabled
    .build/check-youtube-blocking --unrelated
fi

if [[ $mode == --native ]]; then
    output=$(mktemp -d .build/native-check.XXXXXX)
    if [[ -n $changes ]]; then
        echo "Working copy has local changes. Omitting sourceCommit." >&2
        commit=""
    fi
    GITHUB_SHA="$commit" python3 scripts/release-ios.py --unsigned \
        --version "$(cat VERSION)" --build-number "$(date -u +%Y%m%d%H%M)" --output "$output"
    if [[ -n $commit && ( $(git rev-parse HEAD) != "$commit" || -n $(git status --porcelain) ) ]]; then
        echo "Checkout changed during validation. Discard $output and rerun." >&2
        exit 1
    fi
fi
