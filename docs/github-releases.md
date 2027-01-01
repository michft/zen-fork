# michft GitHub builds and releases

Public repository: [michft/zen-fork](https://github.com/michft/zen-fork).
This repository is independent of Mozilla's GitHub fork network and CI services.
Its initial public commit is a source snapshot with existing licenses and attribution;
the original local JJ history remains available in the local checkout.

## CI scope and runner limits

Only `fork-ci.yml`, `release-ios.yml`, and `testflight.yml` run here. Inherited Mozilla workflow
automation is removed and disabled in GitHub. CODEOWNERS is `@michft`; issue and
PR templates address this fork. CI opens no upstream PRs, comments, review requests,
or tickets and invokes no Mozilla Taskcluster/Bitrise jobs.

Pull requests into `main` and `sync-firefox-*`, pushes to `main` and manual
fork CI runs use one Ubuntu job, `scripts`. It installs the frozen JS dependencies,
runs Python and Node tests and builds the bundled scripts. Superseded runs cancel
automatically. The job uses a read-only token and receives no Apple signing secrets.

Run the [local native PR check](#local-native-pr-check) before merging. A green
GitHub check covers the Ubuntu job only. GitHub does not collect or enforce the
Mac result. Only tagged or manual releases and manual TestFlight uploads still
request the hosted `xcode-27` runner.

JavaScript builds use Node 24.24.0 with pnpm 11.28.13. Checkout, Node setup, pnpm setup,
and artifact upload actions are pinned to releases using the Node 24 runtime.
Automatic package-manager caching is disabled; the dependency snapshot remains
the explicit native build cache.

`pnpm-lock.yaml` is the sole JavaScript lockfile. Use `pnpm install --frozen-lockfile`;
`pnpm-workspace.yaml` carries the scoped build-tool security override. The stale
npm lockfile was removed to avoid reporting or installing a different dependency graph.

See [GitHub's supported runner labels](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run)
and [Xcode 27 preview announcement](https://github.com/actions/runner-images/issues/14404).

## Dependencies without upstream build downloads

`ci/dependencies.json` pins a public asset in this repository's
`build-deps-2026-12-16` dependency release, including its SHA-256. It contains existing
public Swift package sources/binary caches, Nimbus generator, and SwiftLint. License
notices remain with their packages. It contains no application archive, provisioning
profile, P12, signing key, or keychain. The snapshot is 1,675,139,125 bytes compressed (approximately 1.68GB).

Release automation downloads the michft snapshot, checks its SHA-256, verifies manifest hashes
and checkout commits, then relocates cached paths. Swift package automatic resolution
and updates are disabled. Nimbus generation runs locally with the cached binary;
there is no Mozilla bootstrap/download step. JavaScript packages and Glean parser
dependencies use their ordinary npm/PyPI registries; GitHub Actions and Node tooling
come from GitHub. These steps do not use Mozilla-hosted resources.

The release workflows require the published dependency asset. They fail clearly
when it is absent or mismatched and never fall back to upstream downloads.
Refresh the snapshot deliberately when changing any pinned Swift manifest/lock:

```sh
python3 scripts/package-ci-dependencies.py --output /tmp/ffox-ci-dependencies-YYYYMMDD.tar.gz
```

Audit the exact payload before public upload. Preserve licenses, publish under a
new `build-deps-YYYY-MM-DD` tag in michft/zen-fork, and update `ci/dependencies.json`
with the new name/hash. Cache archives stay outside tracked source. Restoration
requires Python 3.12+ and empty cache destinations.

Restoration and app-only project preparation apply the tracked Down/cmark security
backports and App Services SQLite 3.55.0 security backports before compilation. Unexpected
dependency revisions, artifact metadata, or source hashes stop preparation. When
building the original Xcode project directly, run
`python3 scripts/prepare-down-security.py` and
`python3 scripts/prepare-appservices-sqlite.py` after resolving the pinned packages
and before building. See [security maintenance](security-maintenance.md) for patches,
validation, and remaining coverage gaps.

## Local native PR check

Review changes before running them on a trusted Mac. Use Xcode 27.1 or newer,
Python 3.12+ and the pinned Node and pnpm versions above. A prepared checkout
with the pinned Swift packages and offline Nimbus generator can go straight to
the check. For a fresh checkout, restore the snapshot once from the repo root:

```sh
(
  set -eu
  mkdir -p .build
  asset=$(plutil -extract asset raw ci/dependencies.json)
  tag=$(plutil -extract release raw ci/dependencies.json)
  hash=$(plutil -extract sha256 raw ci/dependencies.json)
  curl -fL --proto '=https' "https://github.com/michft/zen-fork/releases/download/$tag/$asset" -o ".build/$asset"
  echo "$hash  .build/$asset" | shasum -a 256 -c -
  python3 scripts/prepare-ci-dependencies.py --archive ".build/$asset"
  cp scripts/nimbus-fml-offline.sh firefox-ios/bin/nimbus-fml.sh
)
```

Run this from the PR checkout:

```sh
./scripts/check-fork.sh --native
```

This installs the frozen JS dependencies, enables the Down/cmark and App Services
SQLite integration tests, runs the Python and Node suites and exercises three
macOS WebKit fixtures. It then builds the JS bundles and archives a single
unsigned Release app for iPhone and iPad. Project generation rejects missing
icon assets and unexpected Client build phases. No signing, upload or device
installation occurs.

Each run writes the unsigned ZIP, `SHA256SUMS` and `build-info.json` to a new
`.build/native-check.*` directory. Record the result and `sourceCommit` in the PR
evidence. Local edits omit the commit ID. Use a clean checkout matching the PR
head for final verification and rerun after changes.

## Signed release setup

The `ios-release` GitHub environment permits `main` and `ffox-v*` tags. Add these
environment secrets through GitHub Settings > Environments > ios-release:

| Secret | Value |
| --- | --- |
| `IOS_CERTIFICATE_P12_BASE64` | Base64 of one exported Apple signing identity, including its private key |
| `IOS_CERTIFICATE_PASSWORD` | Password protecting that P12 |
| `IOS_PROVISION_PROFILE_BASE64` | Base64 of matching development or ad hoc provisioning profile |

Keep files/passwords private. Upload files directly as GitHub environment secrets,
never in an issue, PR, release asset, or tracked source. Example for an existing P12:

```sh
base64 -i /private/path/signing.p12 | gh secret set IOS_CERTIFICATE_P12_BASE64 --env ios-release --repo michft/zen-fork
gh secret set IOS_CERTIFICATE_PASSWORD --env ios-release --repo michft/zen-fork
base64 -i /private/path/profile.mobileprovision | gh secret set IOS_PROVISION_PROFILE_BASE64 --env ios-release --repo michft/zen-fork
```

The workflow creates a temporary keychain, imports one identity, validates profile
team/bundle coverage/expiry/certificate, and signs the app target manually. It makes
no Apple account/provisioning update requests. Its cleanup restores keychain search
paths and removes signing files, installed profiles, and temporary keychain even on
failure. Signing secrets are not populated by this PR.

Optional repository/environment variables:

| Variable | Default |
| --- | --- |
| `IOS_TEAM_ID` | `PP97C35JA7` |
| `IOS_BUNDLE_ID` | `net.mich431.bilbybrowser` |
| `IOS_EXPORT_METHOD` | `debugging` |

`debugging` uses an Apple Development identity/profile, registered devices, and
Developer Mode. `release-testing` requires a matching Apple Distribution identity
and ad hoc profile. Both exports are limited to registered devices. A public GitHub
download does not make an IPA installable on every iPhone/iPad. App Store/TestFlight submission is handled separately by [internal TestFlight updates](testflight.md).

A signed IPA necessarily embeds its provisioning profile, including registered-device
UDIDs and public certificate/account metadata. Publishing the signed release publishes
that metadata. Choose profile devices deliberately. Never include the private key or
P12 in release assets. Actual certificate expiry may be earlier than profile expiry;
re-sign before the earlier date. The helper's metadata reports profile expiry.

## Tagging and publishing

Merge the release CI PR first. Update `VERSION` and `CHANGELOG.md` through a PR for
each fork release. `VERSION` is numeric `MAJOR.MINOR.PATCH`; it is separate from
upstream Firefox version history.

Run **michft iOS and iPadOS release** from `main`, supplying the committed version:

```sh
gh workflow run release-ios.yml --ref main -f version=0.1.0 --repo michft/zen-fork
```

The workflow verifies main ancestry, builds/signs/verifies the universal IPA, then
creates `ffox-vVERSION` at that exact commit and publishes the GitHub Release.
Failed builds do not create a new tag/release. Existing tags must point to the same
commit; they are never retargeted. Pushing an existing main-derived `ffox-vVERSION`
tag triggers the same workflow. Manual runs publish directly because tags made with
`GITHUB_TOKEN` do not trigger a second workflow.

Public app assets are `FFox-VERSION-ios-ipados.ipa`, `SHA256SUMS`, and sanitized
`build-info.json`. One IPA serves both iOS and iPadOS; validate real-device behavior
on both device families before calling a release production-ready.
