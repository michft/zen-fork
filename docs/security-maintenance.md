# Dependency security maintenance

Reviewed 19–20 October 2026 against the 12 October baseline. Version matches,
reachable code, and demonstrated exploitation are different findings. This change
updates reviewed dependencies and backports parser fixes; it is not a complete SBOM
or a guarantee that the app has no vulnerabilities.

## Applied fixes

Translation Services also binds page-controlled language strings through
`callAsyncJavaScript(arguments:)`, retaining the isolated `.defaultClient` world.
This closes the source pattern in High
[CVE-2026-103418](https://www.mozilla.org/en-US/security/advisories/mfsa2026-105/);
the upstream 157.1 version label alone did not establish that the fork contained
the fix. The existing service test exercises a real WKWebView with quoted,
backslash-containing and injection-shaped language values.

| Component | Change | Evidence |
| --- | --- | --- |
| Swift Crypto | 3.15.1 → exact 4.5.1, commit `47d3869a7291f085c1fb9fb1e6d3b97a793f45c6`; retain Certificates 1.19.3 and ASN.1 1.7.0 | Critical [CVE-2026-43823 / GHSA-8q93-f6xh-4f6f](https://github.com/apple/swift-crypto/security/advisories/GHSA-8q93-f6xh-4f6f), affected 3.2.0–4.5.0. Certificate decoding uses X509 and the affected RSA implementation. |
| DOMPurify | 3.4.15 bundled / 3.4.14 stale npm lock → 3.4.17 | Low [GHSA-6688-9rhm-gjv2](https://github.com/advisories/GHSA-6688-9rhm-gjv2) and [GHSA-p98j-92pf-mc4p](https://github.com/advisories/GHSA-p98j-92pf-mc4p), fixed 3.4.16. Current string-sanitizing callers lack the `IN_PLACE` precondition. |
| DarkReader | 4.9.89 → 4.9.133 | Low [CVE-2025-68467 / GHSA-x369-mcw8-8rvj](https://github.com/darkreader/darkreader/security/advisories/GHSA-x369-mcw8-8rvj), extension fix 4.9.117. Ordinary npm integration is excluded; this browser integration uses `window.fetch`, with no identified privileged extension fetch path. |
| Build-time js-yaml | 3.14.1 → 3.15.2 through a scoped Scriptlets override | Clears [CVE-2026-84375](https://github.com/advisories/GHSA-2883-xcg3-v3hh), [CVE-2026-59869](https://github.com/advisories/GHSA-52cp-r559-cp3m), [GHSA-5p4m-2wfm-xmqj](https://github.com/advisories/GHSA-5p4m-2wfm-xmqj), [CVE-2026-53550](https://github.com/advisories/GHSA-h67p-54hq-rp68), and [CVE-2025-64718](https://github.com/advisories/GHSA-mh29-5h37-fv8m). Scriptlets 2.5.1 and agtree 4.2.1 remain pinned. |
| Down 0.11.0 / cmark 0.29.0 | Retain Down revision; apply reviewed cmark backports before compilation | [CVE-2023-22486](https://securitylab.github.com/advisories/GHSL-2022-128_cmark/) and [CVE-2023-24824](https://securitylab.github.com/advisories/GHSL-2023-031_cmark/). Patches cover link-openers, emphasis node reparenting, nested-list blank lines, and the required private inline append optimization. |

`pnpm-lock.yaml` is canonical. The stale npm lockfile was removed: its additional
brace-expansion and fast-uri findings were already fixed in the pnpm/installed
graph. Generated JavaScript remains ignored by Git and must be regenerated with
`pnpm run build`; builds must use the frozen pnpm lockfile.

## Weekly review 26 October 2026

| Finding | Component | Classification |
| --- | --- | --- |
| [GHSA-w74x-v6f9-j3xg](https://github.com/advisories/GHSA-w74x-v6f9-j3xg) (Medium 6.1), [GHSA-wjr9-j795-jxcr](https://github.com/advisories/GHSA-wjr9-j795-jxcr) (Medium 4.8), [GHSA-xhq7-xmqj-769h](https://github.com/advisories/GHSA-xhq7-xmqj-769h), [GHSA-333x-w4r6-6crp](https://github.com/advisories/GHSA-333x-w4r6-6crp) (Low 3.7) | Build-only `fast-uri` 3.1.8 via webpack schema-utils → ajv 8 | Fixed: pnpm override to 3.1.9. `scripts/test-fast-uri-security.mjs` resolves the webpack path and fails on 3.1.8. |
| [GHSA-cg2g-xh64-v4q7](https://github.com/advisories/GHSA-cg2g-xh64-v4q7) (Critical, CVSS 4.0 9.2), [GHSA-mrv2-3pqr-j5jr](https://github.com/advisories/GHSA-mrv2-3pqr-j5jr) (High 7.6) | Shipped DOMPurify | Fixed by the existing 3.4.17 pin; callers also lack the `SAFE_FOR_TEMPLATES`, DOM-return, `IN_PLACE` and hook preconditions. |
| CVE-2026-103417, [MFSA 2026-105](https://www.mozilla.org/en-US/security/advisories/mfsa2026-105/) (Moderate) | Firefox for iOS saved-login autofill | Fixed in inherited source: `CredentialAutofillCoordinator` rechecks the selected tab's origin before filling. |
| [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) (High, CVSS 4.0 8.2) | Build-only `zod` 3.24.4 via agtree 4.2.1 | Unfixed; fix is zod 4.6.6 and agtree 4.3.0 still pins 3.24.4. Only parses this repository's YouTube rules at build time; not shipped. |
| [GHSA-hp3w-g68c-fv3c](https://github.com/advisories/GHSA-hp3w-g68c-fv3c) | Build-only `sprintf-js` | Advisory withdrawn because handling the exception is the application's responsibility; no upstream release. The local precision patch has since been removed: format strings are not attacker-controlled, and the worst case is a failed local build. |

Firefox 158/ESR advisories (MFSA 2026-106 to 2026-116) target Gecko, the desktop PDF
viewer, or Firefox's own OneCRL store; this iOS app uses WebKit and Apple trust
evaluation. Zen Browser's five 2026 advisories affect its desktop updater and UI.
`taskcluster/requirements.txt` certifi/urllib3 advisories apply only to unused
upstream CI tooling. iOS/iPadOS 27.0.1 remains the latest release for both devices.

## App Services SQLite, 31 October 2026

| Finding | Component | Classification |
| --- | --- | --- |
| [CVE-2026-11822 / GHSA-6qj8-gw6p-hc5p](https://github.com/advisories/GHSA-6qj8-gw6p-hc5p) (High, CVSS 4.0 8.5), [CVE-2026-119374 / GHSA-gr85-mf7f-6pq7](https://github.com/advisories/GHSA-gr85-mf7f-6pq7) (8.5), [CVE-2026-119373 / GHSA-mw7g-h5m4-mrxh](https://github.com/advisories/GHSA-mw7g-h5m4-mrxh) (8.5) | SQLite 3.50.2 with FTS5, statically linked into App Services 158.0.20260911050252; Suggest uses FTS5 (`amp_fts`, `fakespot_fts`) | Fixed in fork: SQLite rebuilt as 3.54.1. Exploitation needed a crafted database or `detail=none` table; the Suggest database is app-private. |
| [CVE-2026-119379 / GHSA-6w9f-4x4x-x559](https://github.com/advisories/GHSA-6w9f-4x4x-x559), [CVE-2026-119586 / GHSA-2h5x-4qp8-353h](https://github.com/advisories/GHSA-2h5x-4qp8-353h) (8.5) | SQLite session extension / command-line shell | Not applicable: neither is compiled into or shipped with the app; also fixed by 3.54.1. |
| Same FTS5 CVEs | Glean 69.0.0 dynamic framework, separate SQLite 3.50.2 | Unfixed, not reachable: Glean only creates its `telemetry` table and issues no FTS5 SQL. Needs a glean-swift release with SQLite ≥3.54.0. |

Application Services main still pins `libsqlite3-sys` 0.35.0 (SQLite 3.50.x), so no
upstream release fixes this. `scripts/prepare-appservices-sqlite.py` verifies the
pinned xcframework's per-slice SHA-256, the tracked sqlite.org 3.54.1 amalgamation's
published SHA3-256, and the exact App Services SQLite archive member. It compiles
the amalgamation with libsqlite3-sys 0.35.0's bundled flags plus `unlock_notify`
for each architecture, requires identical compile options (except 3.54's new
`MAX_SCHEMA` default) and a superset of exported symbols, replaces only that
member, and verifies every other archive member is retained. Rebuilding 3.50.2
with the same flags reproduced the shipped object's compile options and exports.
Unknown libraries fail closed; already-patched libraries are accepted.

Device and CI preparation run it with the cmark backports. Run it directly after
resolving or restoring packages for other builds:

```sh
python3 scripts/prepare-appservices-sqlite.py
python3 -m unittest scripts/test_prepare_appservices_sqlite.py
APPSERVICES_SQLITE_INTEGRATION=1 python3 -m unittest scripts/test_prepare_appservices_sqlite.py
```

The integration tests rebuild copies of the real libraries and run SQLite's own
FTS5 negative-rowid regression plus App Services-style `amp_fts` operations under
AddressSanitizer. The same regression overflows the heap on 3.50.2 and returns 56
rows cleanly on 3.54.1. A full App Services source rebuild was not used: its NSS
build step was not permitted in this environment. Retire this replacement when
an App Services release bundles SQLite ≥3.54.0.

## Firefox for iOS 160 backports, 10 November 2026

[MFSA 2026-124](https://www.mozilla.org/en-US/security/advisories/mfsa2026-124/)
fixed three Firefox for iOS bugs in 160. This fork's 157.1 snapshot (6 October)
predates both upstream fixes, and both applied to unchanged fork code.

| Finding | Component | Classification |
| --- | --- | --- |
| [CVE-2026-121842 / GHSA-347w-cc86-vh56](https://github.com/advisories/GHSA-347w-cc86-vh56) (High, CVSS 3.1 8.8, `AV:N/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:H`) | Reader View Content Security Policy | Fixed in fork: backport of upstream [a5b76b0](https://github.com/mozilla-mobile/firefox-ios/commit/a5b76b0f04348bf8dcf15c054d29e6ce7299b27c). The localhost Reader View handlers sent a multi-line CSP, which CFNetwork drops, so readerized pages had no CSP. `ReaderModeUtils.contentSecurityPolicy` now builds one single-line policy for all three handlers. |
| [CVE-2026-121843 / GHSA-cpfc-xvc3-69fq](https://github.com/advisories/GHSA-cpfc-xvc3-69fq) (High, CVSS 3.1 8.8, same vector), CVE-2026-121841 (Moderate, unscored) | Download, temporary document and share-file names | Fixed in fork: backport of upstream [55f7093](https://github.com/mozilla-mobile/firefox-ios/commit/55f7093a7d980bdada80d0297cc1319f84d18491). Server-suggested names, blob names and URL path components (including decoded `%2F`) could contain `../`, writing or removing files outside Downloads or the temporary directory. `FilenameSanitizer` keeps one safe path component, and each write site checks containment. |

Upstream tests came across unchanged, except that the HTTP download test was moved
into the fork's `DownloadTests`, whose `HTTPDownloadTests` class does not exist.
iOS/iPadOS 27.2.1 (9 November) has no WebKit fixes.
[CVE-2026-119375 / RUSTSEC-2026-0459](https://rustsec.org/advisories/RUSTSEC-2026-0459.html)
(SQLite WAL page-size disclosure, CVSS 4.0 6.8) is fixed by the SQLite 3.54.1
replacement; the `openssl` crate advisory RUSTSEC-2026-0463 is outside the
`megazord_ios` runtime graph.

## Weekly review 2 November 2026

OSV was queried for every pinned npm, Swift and App Services crate version, not only
advisories changed since the previous run.

| Finding | Component | Classification |
| --- | --- | --- |
| [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) (CVE-2026-118764, Moderate, CVSS 4.0 6.9) | Build-only `minimatch` 5.1.9 via `glob` 8.1.0, used only by `webpack.config.js` | Fixed: `glob` removed. The config lists each user-script directory with `fs.readdirSync` using glob 8's `en` locale ordering; entry lists and generated bundles are byte-identical. `scripts/test-webpack-entries.mjs` checks ordering, entries and the absent packages. Patterns were repository-controlled, so it was not exploitable. |
| [RUSTSEC-2026-0258](https://rustsec.org/advisories/RUSTSEC-2026-0258.html) (empty DATA frames) | Shipped `h2` 0.3.26 via hyper 0.14.27 / viaduct-hyper | Not applicable: `Viaduct.initialize` selects the hyper backend, but hyper-tls 0.5.0 negotiates no ALPN and viaduct-hyper never forces HTTP/2, so connections stay HTTP/1.1. Fixed only in h2 0.4.16. |
| [CVE-2026-44983 / GHSA-97wc-2hqc-cjgr](https://github.com/advisories/GHSA-97wc-2hqc-cjgr) (High, no fix) | Shipped `smallbitvec` 2.5.1 via dogear 0.5.0 | Not applicable: dogear sizes vectors by bookmark count (`from_elem(entries.len())`); the overflow needs a length near `usize::MAX`. |
| [RUSTSEC-2026-0386](https://rustsec.org/advisories/RUSTSEC-2026-0386.html), [GHSA-rr8g-9fpq-6wmg](https://github.com/advisories/GHSA-rr8g-9fpq-6wmg) (Low) | Shipped `tokio` 1.29.1 | Not applicable: hyper, h2, hyper-tls and viaduct-hyper use neither `AsyncFd` nor broadcast channels. |
| [GHSA-cq8v-f236-94qc](https://github.com/advisories/GHSA-cq8v-f236-94qc) (Low) | Shipped `rand` 0.8.5 | Not applicable: rand's `log` feature is disabled in the iOS graph. |
| [CVE-2024-43806 / GHSA-c827-hfw6-qwvm](https://github.com/advisories/GHSA-c827-hfw6-qwvm) (Moderate) | Shipped `rustix` 0.36.7 | Not applicable: only the `linux_raw` backend is affected; the iOS binary contains the libc backend. |
| [RUSTSEC-2026-0190](https://rustsec.org/advisories/RUSTSEC-2026-0190.html) (Informational) | Shipped `anyhow` 1.0.58 in App Services | Unverified: App Services sources never call `downcast_mut`; other compiled crates were not audited. |

Other matched App Services crates (openssl, zip, zstd, unsafe-libyaml, yaml-rust,
oneshot, cxx, memmap2, instant, number_prefix, basic-toml) are outside the
`megazord_ios` aarch64-apple-ios runtime graph. `zod` 3.24.4 remains unfixed and
build-only (agtree 4.3.0 still pins it). No new Mozilla, Zen or RustSec items; both
default devices run iOS/iPadOS 27.2 (24B119), covering the 27.2 WebKit fixes.

## Weekly review 16 November 2026

OSV was queried for 805 pins (npm 263, shipped and App Services source-lock Rust
crates, versioned Swift 25), with GitHub advisories for npm, Rust, Swift and Actions,
RustSec, MFSA 2026-124 to 129, Zen 1.24.2b, Apple and NVD. No new advisory applies to
shipped code.

| Finding | Component | Classification |
| --- | --- | --- |
| CVE-2026-121842, CVE-2026-121843, CVE-2026-121841 (NVD now 7.3) | Firefox for iOS 160 | Fixed in fork (see the 10 November backports); installed on both default devices on 16 November. |
| CVE-2026-124854 and others, [MFSA 2026-125](https://www.mozilla.org/en-US/security/advisories/mfsa2026-125/) to 129 (High, CVSS 8.8) | Firefox 160, ESR 153.7/115.45, Thunderbird | Not applicable: Gecko only. |
| [RUSTSEC-2026-0463](https://rustsec.org/advisories/RUSTSEC-2026-0463.html), RUSTSEC-2026-0473 to 0479 | `openssl` 0.10.72 in the App Services source lock (fixed in 0.10.80) | Not applicable: outside the `megazord_ios` runtime graph. |
| [RUSTSEC-2026-0486](https://rustsec.org/advisories/RUSTSEC-2026-0486.html) (unsound) | `rustix` 0.36.7 shipped, 0.37.11 source lock | Not applicable: only 1.0.0 to 1.1.5 are affected. |
| [CVE-2026-113970](https://github.com/advisories/GHSA-rjw6-fgjr-4cxr) (CVSS 3.1 8.8, `AV:A`) | iOS Bluetooth (device OS, not WebKit) | Fixed in iOS/iPadOS 27.2.1; both default devices run 27.2 (24B119). Update the devices. 27.2.1 has no WebKit fixes. |
| Node 24.22.3 security release (CVE-2026-123863 to 123874, CVE-2026-126051, High) | Local build Node v24.13.1 | Build-only, applies: mostly HTTP/2 and TLS server bugs. CI's `node-version: '24'` resolves to the fixed release; update local Node. |

The Down cmark backports and SQLite 3.54.1 replacement still verify; Down has had
no upstream release and SQLite 3.54.1 is current. `zod` 3.24.4 remains build-only
and unfixed (agtree still requires zod 3).

## Weekly review 9 November 2026

OSV was queried for all 775 current pins (npm 263, Rust 482, versioned Swift 25).
SnapKit 5.7.0 and Focus-only SwiftDraw 0.18.3 were added to the reviewed pin list;
neither has an advisory. No new finding applies.

| Finding | Component | Classification |
| --- | --- | --- |
| [RUSTSEC-2026-0441](https://rustsec.org/advisories/RUSTSEC-2026-0441.html) (Informational, unmaintained) | Shipped `pin-utils` 0.1.0 via futures-util in App Services | Not applicable: no vulnerability or affected functions. |
| [CVE-2026-115909 / RUSTSEC-2026-0429](https://rustsec.org/advisories/RUSTSEC-2026-0429.html) | `zip` 2.3.0 in the App Services source lock | Not applicable: outside the `megazord_ios` runtime graph. |
| CVE-2026-120572, [MFSA 2026-123](https://www.mozilla.org/en-US/security/advisories/mfsa2026-123/) (High) | Firefox 159.0.1 Gecko layout | Not applicable: the app uses WebKit. |
| CVE-2026-83596, CVE-2026-78376 (CVSS 8.8) | WebKitGTK | Unverified: no Apple mapping. WebKit comes from the device OS; iOS/iPadOS 27.2 (29 October) is the latest release. |

Zen Browser 1.24.1b added no advisories. The Down cmark backports and SQLite 3.54.1
replacement still verify; Down has no upstream release since 0.11.0, so the cmark
patches stay. `zod` 3.24.4 remains build-only and unfixed.

## Weekly review 30 November 2026

- **Shipped, mitigated:** [GHSA-hrj5-67jp-wqp9 / RUSTSEC-2026-0592](https://rustsec.org/advisories/RUSTSEC-2026-0592.html)
  (Moderate, unscored) matches App Services' Rust `url` 2.5.4. The Swift account
  manager requires an HTTP(S) URL with a host before handing pairing input to Rust.
  This covers the hidden paste setting and QR entry point. The bundled crate remains
  2.5.4. An artifact built with `url` 2.5.9 or later supplies the library fix.
- **Build-only, fixed:** pnpm 11.28.13 covers [GHSA-vhr2-359g-qgjm](https://github.com/pnpm/pnpm/security/advisories/GHSA-vhr2-359g-qgjm)
  (High 7.5) and [GHSA-8phr-vrxr-cgqc](https://github.com/pnpm/pnpm/security/advisories/GHSA-8phr-vrxr-cgqc)
  (Moderate 4.3). Frozen lockfile unchanged. CI pins [Node 24.22.3](https://nodejs.org/en/blog/release/v24.22.3)
  and the device build uses the same checked Node release.
- **Still open:** Build-only Zod 3.24.4 parses repository-controlled rules.
  Glean and App Services prebuilt dependency coverage remains incomplete.
  [Apple 27.2](https://support.apple.com/en-us/149230) contains the current WebKit
  fixes. [27.2.1](https://support.apple.com/en-us/149715) also fixes OS Brotli
  CVE-2026-111497 and Bluetooth CVE-2026-113970.

## Weekly review 7 December 2026

The report-only scan checked 917 version/commit pins against OSV and paginated
347 reviewed and 6,057 unreviewed changed GitHub advisories. Local source,
package-cache hashes and embedded binary strings were inspected.

- Critical 9.1 [CVE-2026-144304 / GHSA-6q48-6c7w-9gw2](https://github.com/advisories/GHSA-6q48-6c7w-9gw2)
  is fixed in the three Python certifi locks with 2026.10.18. Wheel and source
  artifacts matched PyPI SHA-256 values; the wheel CA bundle contains no emSign
  certificates. These dependencies serve Python tests and inherited CI.
- Moderate, unscored [RUSTSEC-2026-0592](https://rustsec.org/advisories/RUSTSEC-2026-0592.html)
  is mitigated at the Swift pairing entry point by the 30 November change.
  Its regression input now contains 10,000 nested blob schemes.
  App Services still embeds url 2.5.4; a full library fix needs 2.5.9 or later.
- DOMPurify 3.4.17 matches CVE-2026-144292 and CVE-2026-140391, fixed in 3.5.0
  and 3.4.18. Inspected Reader/Summarizer callers omit SAFE_FOR_TEMPLATES and
  template compilation. The advisory trigger is absent from those paths.
- Build-only cross-spawn 7.0.6 matches CVE-2026-137197/137198/137199, fixed in
  7.1.1 collectively. Their cmd.exe paths are inactive on current macOS/Linux builds.
  Build-only Terser 5.51.2 matches CVE-2026-140012, fixed in 5.51.3; production
  webpack does not generate the source maps needed for the disclosure.
- Build-only Zod 3.24.4 remains a match for GHSA-mrhx-c7xc-m3w5 with
  repository-controlled input. Glean anyhow 1.0.95 and App Services anyhow 1.0.58
  remain unverified for RUSTSEC-2026-0190. Other legacy Python test-tool matches
  require reachability review. Full Glean/App Services binary SBOMs remain absent.
- Mozilla lists no newer Firefox iOS advisory after 160. Apple still lists
  iOS/iPadOS 27.2.1, observed on both default devices on 6 December.
  Node announced another High-severity security release for 9 December.

## Weekly review 14 December 2026

- **Build-only, fixed in CI:** Both workflows pin [Node 24.24.0](https://nodejs.org/en/blog/release/v24.24.0/)
  for the December release, including High CVE-2026-143941, CVE-2026-143942,
  CVE-2026-143943 and CVE-2026-143948. Local device build used the available
  Node 24.22.3 cache with pnpm 11.28.13 and offline dependencies.
- **Build-only, removed:** [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5)
  (High 8.2) matched Zod 3.24.4. The YouTube compiler uses AGTree's public parser and
  utilities subpaths, so the workspace omits AGTree 4.2.1's unused Zod dependency.
  The frozen offline install and YouTube tests pass without Zod. All 13 generated
  JavaScript files are byte-identical before and after removing it.
- **Potentially affected:** Cached iOS App Services and Glean binaries contain
  `serde_json` 1.0.142 and 1.0.138, respectively. These match unscored
  [RUSTSEC-2026-0649](https://osv.dev/vulnerability/RUSTSEC-2026-0649),
  [0650](https://rustsec.org/advisories/RUSTSEC-2026-0650.html) and
  [0659](https://rustsec.org/advisories/RUSTSEC-2026-0659.html). Version 1.0.157
  covers all three. The local App Services `megazord_ios` ARM64 Cargo feature graph
  omits `raw_value`, and the inspected App Services callers lack typed boolean-map
  decoding. Cached binary features and reachability remain unverified. Build-only
  Nimbus also embeds 1.0.142, and vendored Sentry CLI 1.73.0 embeds 1.0.78, which
  matches 0650. Refresh the binaries from reproducible, versioned inputs.
- The cmark and App Services SQLite source/artifact hashes still verify. The old
  `sprintf-js` patch stays retired after the advisory withdrawal. Mozilla lists no
  Firefox iOS security release newer than 160. Apple lists iOS/iPadOS 27.2.1 as
  current. WebKit comes from the device OS.

## Firefox iOS 162.1 update, 15 December 2026

- Mozilla's released [Firefox iOS 162.1](https://github.com/mozilla-mobile/firefox-ios/releases)
  is pinned at `336c73ae4e14582f94a6bfad5203dab19a62a14c`. The fork retains the
  Firefox Account pairing URL guard and the reviewed Down cmark backports.
- DOMPurify moves to 3.5.1 for [GHSA-hrxw-jjj6-2g2j](https://github.com/advisories/GHSA-hrxw-jjj6-2g2j)
  and [GHSA-qm7q-q8h9-jg8q](https://github.com/advisories/GHSA-qm7q-q8h9-jg8q).
  The build graph pins cross-spawn 7.1.1 and Terser 5.51.3 for
  [GHSA-w3gc-668g-rf8f](https://github.com/advisories/GHSA-w3gc-668g-rf8f) and
  [GHSA-6jpm-p5cq-9q44](https://github.com/advisories/GHSA-6jpm-p5cq-9q44).
  Node 24.24.0 and pnpm 11.28.13 were used locally.
- Mozilla's checksum-verified App Services `164.0.20261203050238` binary still
  embeds SQLite 3.50.2. Its iOS device and simulator slices are now accepted by
  exact original hashes before the reviewed SQLite 3.54.1 replacement is applied.
  Cached patched slices require the App Services 164 artifact checksum in SwiftPM
  metadata. The Firefox application and simulator slices are covered.
- The App Services 164 and Glean 71 device binaries still embed `serde_json`
  1.0.142 and 1.0.150, respectively. Advisory feature use and reachability remain
  unverified for the complete binaries. Glean's device binary now embeds `anyhow`
  1.0.103. No first-party Swift caller of the affected `CryptoExtras` VOPRF or
  scrypt APIs was found.
- Apple shipped WebKit security fixes in [iOS and iPadOS 27.3](https://support.apple.com/en-us/150141).
  Those fixes are supplied by the device OS.
- Native GitHub CI uses the reviewed `build-deps-2026-12-16` dependency snapshot
  matching the 162.1 Swift pins, Nimbus generator `164.20261203050238`, and SwiftLint.

## App Services SQLite FTS5 backports, 18 December 2026

Two FTS5 heap buffer overflows affecting SQLite through `3.55.0` (the latest
sqlite.org release, with no tarball containing the fixes yet) were disclosed on
17 December 2026:

| Finding | Component | Classification |
| --- | --- | --- |
| [CVE-2026-154739](https://nvd.nist.gov/vuln/detail/CVE-2026-154739) (High, CVSS 4.0 8.5, `CVSS:4.0/AV:L/AC:L/AT:N/PR:L/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N`; CVSS 3.1 7.8) | SQLite `3.54.1` with `SQLITE_ENABLE_FTS5` in App Services `164.0.20261203050238` | Fixed in fork: backport of upstream [2f98790](https://github.com/sqlite/sqlite/commit/2f98790dd224128726c92a5771334d50fbab5f3a) (`bbbd431a20`). Clamps FTS5 `pgsz` to `0xFFFF - FTS5_DATA_PADDING` and zero-pads `NEAR` phrase position lists. |
| [CVE-2026-154740](https://nvd.nist.gov/vuln/detail/CVE-2026-154740) (High, CVSS 4.0 8.5, `CVSS:4.0/AV:L/AC:L/AT:N/PR:N/UI:P/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N`; CVSS 3.1 7.8) | SQLite `3.54.1` with `SQLITE_ENABLE_FTS5` in App Services `164.0.20261203050238` (`fts5MergePrefixLists()` on prefix `MATCH` queries) | Fixed in fork: backport of upstream [2e21a28](https://github.com/sqlite/sqlite/commit/2e21a28e8d6f579abceae3e995797a866e83356e) (`89c3edfb3a`). Stops `sqlite3Fts5PoslistNext64` on trailing column markers (`i>n`) and clears `p->bDelete` on hash scan advance. |
| Same FTS5 CVEs | Glean 71 dynamic framework, separate SQLite copy | Unfixed opaque binary, not reachable: Glean issues no FTS5 SQL. |

`scripts/prepare-appservices-sqlite.py` applies `patches/sqlite/CVE-2026-154739.patch`
and `patches/sqlite/CVE-2026-154740.patch` to the verified `3.54.1` amalgamation,
stamps `SQLITE_SOURCE_ID` with `+fts5-20261217`, verifies exact patched file
SHA-256 hashes before compilation, and upgrades both original `3.50.2` and
superseded unpatched `3.54.1` slices while checking the exact `NON_SQLITE_DIGESTS`.
AddressSanitizer runs against the `3.54.1` amalgamation crash on both
reproducers before patching and exit cleanly after applying both patches.
Lower-severity SQLite FTS5 advisories ([CVE-2026-154741](https://nvd.nist.gov/vuln/detail/CVE-2026-154741),
[CVE-2026-154742](https://nvd.nist.gov/vuln/detail/CVE-2026-154742), and
[CVE-2026-152923](https://nvd.nist.gov/vuln/detail/CVE-2026-152923), CVSS 4.0 4.8)
and Gecko-only [MFSA 2026-142 / CVE-2026-151049](https://www.mozilla.org/en-US/security/advisories/mfsa2026-142/)
do not apply or stay below the build threshold. Retire these SQLite FTS5 patches
once sqlite.org releases a fixed version above `3.55.0` and Application Services
bundles it.

## Weekly review 21 December 2026

- DOMPurify 3.5.2 contains the fix for [CVE-2026-155438](https://github.com/advisories/GHSA-mqg5-6mgp-fw4h)
  (High 7.6). Reader and Summarizer use `WHOLE_DOCUMENT` and omit the affected
  `SAFE_FOR_TEMPLATES` mode. The release-age exception is scoped to this exact
  security release.
- Build-only semver 6.3.2 fixes [CVE-2026-137201](https://github.com/advisories/GHSA-rfgr-cjwv-66j6)
  (Moderate 6.2) in Babel's dependency graph. The inspected ranges come from
  local build configuration and plugins.
- The prepared App Services 164 device binary must contain the SQLite
  `+fts5-20261217` source ID for CVE-2026-154739 and CVE-2026-154740. The
  prior BilbyBrowser TestFlight build predates that backport.
- The two default devices were on 27.2.1 at scan time. Apple's
  [iOS/iPadOS 27.3 update](https://support.apple.com/en-us/150141) supplies the
  WebKit fixes. Glean's separate SQLite copy and prebuilt Rust coverage gaps
  remain as documented below.

## Weekly review 28–30 December 2026

App Services 164 now uses [SQLite 3.55.0](https://sqlite.org/releaselog/3_55_0.html)
for [CVE-2026-159452](https://github.com/advisories/GHSA-phgp-jprc-6x53)
(High, CVSS 4.0 8.5). The release adds a bounds check for column-filtered
FTS5 queries. The inspected iOS Suggest caller omits the alternative matching
strategy. No path to a malformed index or attacker-written shadow table was
confirmed. The update also covers the December SQLite fixes released in 3.55.0.

Keep the CVE-2026-154739 and CVE-2026-154740 backports and the previous
`SQLITE_MAX_MMAP_SIZE=0x7fff0000` limit. Preparation upgrades original and
previously prepared 3.54.1 slices. Glean 71 still embeds SQLite 3.50.2 with
FTS5 enabled. No Glean FTS5 caller was found. Its prebuilt dependencies and
feature coverage remain incomplete.

## 31 December 2026 — SQLite 3.55.0 backports

App Services 164 ships SQLite with FTS3/4, FTS5, R-Tree and JSON enabled.
The following fixes apply to that copy. All six records include 3.55.0.
No attacker-controlled path to the required SQL or database state was confirmed.

| Advisory | CVSS 4.0 | SQLite change |
|---|---|---|
| [CVE-2026-161338](https://www.cve.org/CVERecord?id=CVE-2026-161338) | 6.9 | [Guard nested FTS5 flushes and totals writes](https://sqlite.org/src/info/fbc3da7601) |
| [CVE-2026-161339](https://www.cve.org/CVERecord?id=CVE-2026-161339) | 4.8 | [Reseek ranked FTS5 source cursors](https://sqlite.org/src/info/a8ebd42853) |
| [CVE-2026-162305](https://www.cve.org/CVERecord?id=CVE-2026-162305) | 6.9 | [Bound R-Tree auxiliary column reads](https://sqlite.org/src/info/d85cc64f4e5de60c) |
| [CVE-2026-162306](https://www.cve.org/CVERecord?id=CVE-2026-162306) | 4.8 | [Use typed table pointers for fts5vocab](https://sqlite.org/src/info/3a2b8b0a09) |
| [CVE-2026-162307](https://www.cve.org/CVERecord?id=CVE-2026-162307) | 6.9 | [Pad FTS3/4 merge roots and validate node offsets](https://sqlite.org/src/info/36e9fb5730) |
| [CVE-2026-162312](https://www.cve.org/CVERecord?id=CVE-2026-162312) | 4.8 | [Handle JSON root path allocation failures](https://sqlite.org/src/info/338ac7843fa075d3d) |

The six patches in `patches/sqlite` follow the two existing FTS5 fixes.
The 3.55.0 port keeps cursor IDs for ordinary FTS5 auxiliary functions and
omits a later FTS3 height read absent from this release. Preparation rebuilds
cached `3.55.0+fts5-20261217` slices and verifies the resulting source hashes
and `+security-20261231` marker. Retire each patch when its fix ships in the
pinned release. Glean 71 is a separate prelinked framework. These patches
do not change its SQLite 3.50.2 copy or the system SQLite library.

## cmark backports

`scripts/prepare-down-security.py` checks the exact Down Git revision and SHA-256
of each affected source file, stages the two tracked patches, verifies output
hashes, then replaces the three files. Already-patched sources are accepted;
unknown or partially patched sources fail closed. Patches retain upstream
commit links and existing dependency licensing.

CI cache restoration and `prepare-personal-device.py` apply this preparation
before compiling dependencies. A direct original-project or BrowserKit package
build must run it explicitly after restoring/resolving the pinned cache:

```sh
python3 scripts/prepare-down-security.py
python3 -m unittest scripts/test_prepare_down_security.py
DOWN_CMARK_INTEGRATION=1 python3 -m unittest scripts/test_prepare_down_security.py
```

The helper's unit tests run without a native cache. The opt-in integration command
requires Down sources and a C compiler; it compiles the real parser, compares
ordinary Markdown output before/after, and checks bounded regression inputs.
The final backports preserve 11 ordinary Markdown outputs, including Down's own
examples and binding snapshot. Three 20,000-repetition regression cases complete
in under 0.03 seconds each locally; the unpatched blockquote/emphasis case exceeds
the three-second bound. AddressSanitizer and UndefinedBehaviorSanitizer report no
diagnostics on these cases. Apple's two malformed RSA public-key regression tests
also pass with Swift Crypto 4.5.1. These are bounded checks, not exhaustive fuzzing.
Re-review patches and hashes when updating Down; do not bypass a hash failure.

## Remaining findings and coverage gaps

- Glean 71's source graph still contains `idna` 0.3.0 through `rkv` → `url` 2.3.1
  ([CVE-2024-12224](https://rustsec.org/advisories/RUSTSEC-2024-0421.html), Moderate;
  recommend idna ≥1.0.3 / url ≥2.5.4). The inspected
  [rkv helper](https://github.com/mozilla/rkv/blob/v0.20.0/src/helpers.rs)
  converts canonical filesystem paths through URL only inside a Windows branch;
  that branch is inactive on iOS and performs no network-origin privilege check.
  The CVE trigger is absent from this inspected iOS path. This is a scoped
  reachability conclusion, not a whole-binary safety claim.
- The cached iOS Glean 71 device binary now embeds `anyhow` 1.0.103 (which fixes
  informational [RUSTSEC-2026-0190](https://rustsec.org/advisories/RUSTSEC-2026-0190.html))
  and `serde_json` 1.0.150 (fixed in 1.0.157 for
  [RUSTSEC-2026-0649](https://osv.dev/vulnerability/RUSTSEC-2026-0649),
  [0650](https://rustsec.org/advisories/RUSTSEC-2026-0650.html), and
  [0659](https://rustsec.org/advisories/RUSTSEC-2026-0659.html)). Advisory feature
  reachability across the complete prebuilt binary remains unverified. Unmaintained
  `bincode` and other opaque transitive versions remain coverage gaps.
- Mozilla Application Services `164.0.20261203050238` contains Rust/NSS/NSPR
  components without a binary-specific version/feature SBOM; only its SQLite object
  is replaced with patched `3.55.0+security-20261231` (see above). Its binary embeds
  `serde_json` 1.0.142, and Glean 71 keeps its own SQLite copy outside `MozillaRustComponents`.
- Nested Glean locks and GCDWebServer pins differ across projects. Vendored code,
  Sentry CLI 1.73.0 transitives, and separately vendored BoringSSL remain partly
  unverified. Fuzi's system libxml2 and WKWebView/WebKit depend on device OS updates.
- Native CI uses the reviewed `build-deps-2026-12-16` snapshot pinned in
  `ci/dependencies.json` and rejects mismatched manifests, lockfiles, symlinks, or
  artifact paths.

Deployment evidence must identify the patched build and each device install/launch
result; source fixes alone do not establish that installed apps received them. This PR does not establish the version currently installed on a
device or close the opaque-binary coverage gaps.
