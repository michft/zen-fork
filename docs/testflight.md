# Internal TestFlight updates

`testflight.yml` builds one universal iPhone/iPad Release app from `main`, reads
`APP_VERSION` from `firefox-ios/Client/Configuration/version.xcconfig`, signs it
manually with an Apple Distribution identity and explicit App Store Connect
provisioning profile, and uploads directly via `xcodebuild -exportArchive` with
`destination: upload`, `uploadSymbols: true`, and
`testFlightInternalTestingOnly: true`.

Dispatching this workflow authorizes that internal-only upload. It checks for
all six secrets before downloading dependencies and verifies the profile and
signing identity before archiving. It uses a
read-only `GITHUB_TOKEN`, runs with `-allowProvisioningUpdates` disabled so
stateless runners never burn Apple certificate limits, and creates no GitHub
tags, releases, or uploaded build artifacts. Apple processing and tester
distribution follow the upload separately.

This is separate from the registered-device signing described in
[paid device signing](paid-device-signing.md). Each TestFlight build expires
after 90 days. Upload a replacement with a higher build number before expiry;
builds default `CFBundleVersion` to UTC `YYYYMMDDHHMM` and never go to external
TestFlight testing or App Store review.

Release uses **BilbyBrowser**, the blue developer icon and
`net.mich431.bilbybrowser` (registered as **Bilby Browser**). Its generated Xcode project lives
in `.build/release-project`. Export requires the app executable's own nonempty
dSYM. [Local Debug installs](command-line-deploy.md) use a separate ID by default.

## Apple setup

1. Use paid Apple Developer team `PP97C35JA7` (or override `IOS_TEAM_ID`). Accept
   current Apple agreements in App Store Connect.
2. Select or create the iOS app record for `net.mich431.bilbybrowser` in
   App Store Connect. The previous TestFlight record uses `net.mich431.ffoxfork.dev`,
   now the Debug ID. [Apple fixes the bundle ID after the first upload](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/).
   The new app has separate data and needs its own tester assignments.
3. Create an Apple Distribution certificate and an explicit App Store Connect
   provisioning profile for the new ID (`beta-reports-active: true`, no device list or wildcard).
   Export exactly one matching identity with its private key as a
   password-protected P12. Development, ad hoc, wildcard, and enterprise profiles
   are rejected.
4. In App Store Connect, create a dedicated **team** API key (Developer role)
   for uploads. Record its 10-character key ID and team issuer UUID, and keep
   the `.p8` file private.
5. Complete beta test info and export compliance in App Store Connect.

## GitHub environment

The `ios-testflight` environment in `michft/zen-fork` restricts deployments to
`main`. Store all credentials as environment secrets, never in repository files,
PRs, logs, or workflow inputs.

| Environment secret | Value |
| --- | --- |
| `TESTFLIGHT_CERTIFICATE_P12_BASE64` | Base64 of the Apple Distribution P12 including private key |
| `TESTFLIGHT_CERTIFICATE_PASSWORD` | Password protecting that P12 |
| `TESTFLIGHT_PROVISION_PROFILE_BASE64` | Base64 of the matching explicit App Store Connect `.mobileprovision` |
| `ASC_PRIVATE_KEY_P8_BASE64` | Base64 of the App Store Connect team API `.p8` private key |
| `ASC_KEY_ID` | 10-character App Store Connect key ID |
| `ASC_ISSUER_ID` | App Store Connect team issuer UUID |

| Optional environment variable | Default |
| --- | --- |
| `IOS_TEAM_ID` | `PP97C35JA7` |
| `IOS_BUNDLE_ID` | `net.mich431.bilbybrowser` |

Example upload commands:

```sh
base64 -i /private/path/distribution.p12 | gh secret set TESTFLIGHT_CERTIFICATE_P12_BASE64 --env ios-testflight --repo michft/zen-fork
gh secret set TESTFLIGHT_CERTIFICATE_PASSWORD --env ios-testflight --repo michft/zen-fork
base64 -i /private/path/appstore.mobileprovision | gh secret set TESTFLIGHT_PROVISION_PROFILE_BASE64 --env ios-testflight --repo michft/zen-fork
base64 -i /private/path/AuthKey_XXXXXXXXXX.p8 | gh secret set ASC_PRIVATE_KEY_P8_BASE64 --env ios-testflight --repo michft/zen-fork
gh secret set ASC_KEY_ID --env ios-testflight --repo michft/zen-fork
gh secret set ASC_ISSUER_ID --env ios-testflight --repo michft/zen-fork
```

Signing credentials and the `.p8` key live only inside `$RUNNER_TEMP`. The
`if: always()` cleanup restores the original keychain search list, removes
installed profiles and the temporary keychain, and deletes credentials and
`.build/testflight` even on failure.

## Dispatching uploads

After merging to `main`, populating `ios-testflight` secrets, and ensuring the
pinned snapshot in `ci/dependencies.json` is published:

```sh
gh workflow run testflight.yml --ref main --repo michft/zen-fork
# Optional CFBundleVersion override (1-18 digit positive integer):
gh workflow run testflight.yml --ref main -f build_number=202612191200 --repo michft/zen-fork
```

For local verification without uploading, run:

```sh
python3 -m unittest scripts/test_release_ios.py
python3 scripts/release-ios.py --version 162.1 --build-number 202612191200 \
  --profile /private/path/appstore.mobileprovision --identity <CERT_SHA1> \
  --method app-store-connect --output .build/testflight-export
```

Upload acceptance does not prove Apple processing, internal group distribution,
or installation succeeded. Verify processed builds on both iPhone and iPad.
