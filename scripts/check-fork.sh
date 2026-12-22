#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ $# -gt 1 || (${1:-} != "" && $1 != --webkit) ]]; then
    echo "Usage: $0 [--webkit]" >&2
    exit 2
fi

python3 -m unittest scripts.test_deploy_device scripts.test_prepare_personal_device \
    scripts.test_release_ios scripts.test_prepare_ci_dependencies \
    scripts.test_prepare_down_security scripts.test_prepare_appservices_sqlite
node --test scripts/test-fast-uri-security.mjs scripts/test-youtube-blocking.mjs scripts/test-webpack-entries.mjs

if [[ ${1:-} == --webkit ]]; then
    node scripts/build-youtube-blocking.mjs
    mkdir -p .build
    xcrun swiftc -framework Cocoa -framework WebKit scripts/check-youtube-blocking.swift -o .build/check-youtube-blocking
    .build/check-youtube-blocking
    .build/check-youtube-blocking --disabled
    .build/check-youtube-blocking --unrelated
fi
