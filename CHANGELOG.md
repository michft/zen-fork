# Changelog

## Unreleased

- Backport six SQLite fixes to the App Services copy of SQLite 3.55.0 for FTS3/4, FTS5, R-Tree and JSON (CVE-2026-161338, CVE-2026-161339, CVE-2026-162305, CVE-2026-162306, CVE-2026-162307, CVE-2026-162312).
- Upgrade App Services SQLite to 3.55.0 for CVE-2026-159452 and retain both December FTS5 backports.
- Share one YouTube fetch wrapper per matching frame while keeping player and prefetch filters separate.
- Run PR tests and the JS build on Ubuntu. Move WebKit, native dependency tests and the unsigned universal archive to `./scripts/check-fork.sh --native` on a Mac.
- Use the blue Firefox developer icon for Bilby Dev on iPhone and iPad, matching Release and TestFlight.
- Update DOMPurify to 3.5.2 (CVE-2026-155438) and build-only semver to 6.3.2 (CVE-2026-137201).
- Use `net.mich431.ffoxfork.dev` for Bilby Dev and `net.mich431.bilbybrowser` for Release and TestFlight.
- For device builds, reuse unchanged build inputs and build once for both devices.
- Check Release branding and app symbols before TestFlight export. Run fast fork tests on stacked PRs.
- Include the fork-only GitHub Issues triage skill and collect the affected channel in bug reports.

- Add GitHub Actions internal TestFlight upload workflow (`.github/workflows/testflight.yml`), `scripts/release-ios.py --method app-store-connect [--upload]`, and [docs/testflight.md](docs/testflight.md).
- Backport SQLite FTS5 fixes for CVE-2026-154739 and CVE-2026-154740 onto the bundled 3.54.1 App Services replacement (`3.54.1+fts5-20261217`).
- Rebase the fork to Firefox for iOS 162.1.
- Gate developer-channel VPN and Browser Data Transfer features off on personal-team builds and strip the Browser Data Transfer build phase.
- Align popup `BlockOpeningExternalApps` default to `true` when the preference is unset.
- Adapt the uBlock Origin uAssets YouTube prefetch rule for the existing WebKit blocker, deduplicate shared scriptlets, and cache the compiled `WKUserScript` per safelist.
- Update DOMPurify to 3.5.1 and build-only cross-spawn to 7.1.1 and Terser to 5.51.3.
- Pin CI and release builds to Node 24.24.0 for the December security fixes, and publish the reviewed 162.1 CI dependency snapshot (`build-deps-2026-12-16`).
- Remove unused build-only Zod from the YouTube rule compiler dependency graph (GHSA-mrhx-c7xc-m3w5).
- Update Python certifi locks to 2026.10.18 to remove compromised emSign CA trust (CVE-2026-144304).
- Validate Firefox Account pairing URL schemes before entering Rust (GHSA-hrj5-67jp-wqp9).
- Update build-only pnpm to 11.28.13.

- Record the 16 November weekly security review.
- Backport Firefox for iOS 160 fixes for the Reader View CSP (CVE-2026-121842) and download/document filename traversal (CVE-2026-121843, CVE-2026-121841).
- Remove the build-only sprintf-js patch now that its advisory (GHSA-hp3w-g68c-fv3c) is withdrawn.
- Drop build-only glob/minimatch (GHSA-g3hv-75wg-m249) from the webpack config and record the 2 and 9 November weekly security reviews.
- Override build-only fast-uri to 3.1.9 and record the 26 October weekly security review.
- Rebuild App Services' bundled SQLite as 3.54.1 to fix FTS5 heap overflows (CVE-2026-11822, CVE-2026-119373, CVE-2026-119374).
- Continue updates across locked-device launch refusals; keep Lois-iPad an explicit target.
- Bind translation language arguments safely, backport formatter precision limits, and require weekly patch/build/device deployment.
- Update reviewed JavaScript and Swift security dependencies; apply guarded cmark backports during dependency preparation.
- Add michft-only public CI and universal unsigned iPhone/iPad build artifacts.
- Add paid-team manual signing and `ffox-vMAJOR.MINOR.PATCH` GitHub Releases.
- Restore pinned build dependencies from michft assets without upstream build downloads.
- Remove inherited Mozilla workflow automation and review ownership.
- Add isolated optimized Release configuration while retaining Debug device deployment.
- Use Node 24 for CI build tools and pinned JavaScript actions.

The initial fork release version is tracked in `VERSION`; no app release has been
published by this change. Upstream Firefox version history remains separate.
