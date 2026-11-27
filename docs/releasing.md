# Releasing Bygone

Use this procedure to validate, build, and publish Bygone's release artifacts:

- VS Code extension package (`.vsix`)
- npm standalone package
- desktop artifacts
- Homebrew formula and cask

The commands use the repository's release scripts. Check the prerequisites below
before publishing.

## Quick Start

Validate without publishing:

```bash
npm run release:check
npm run standalone:smoke
npm run release:build
```

Publish GitHub, npm, and Homebrew releases:

```bash
export BYGONE_HOMEBREW_TAP=/path/to/homebrew-tap
gh auth status
npm run release:publish
```

Run this only after committing the version and release changes. The command
aborts unless the worktree is clean and the current branch is `main`, pushes
`main`, waits for that commit's GitHub Release Check workflow, rebuilds and
installs the artifacts locally, then publishes npm, GitHub, and Homebrew.
The Homebrew tap defaults to the sibling `homebrew-bygone` checkout; set
`BYGONE_HOMEBREW_TAP` only when the tap is elsewhere.
Creating the GitHub release pushes the version tag. That tag starts the
protected Release workflow, which waits for approval and publishes npm through
OIDC trusted publishing without a long-lived npm token.

Upload `bygone-<version>.vsix` from the Visual Studio Marketplace publisher
page. GitHub OIDC support has merged into `vsce`, but Marketplace has not yet
exposed the trusted-publisher policy needed to authorize a workflow.

## What Exists Today

The main scripts are:

- `npm run release:check`
  - runs tests
  - packages the VSIX
  - stages the npm package
  - dry-runs the npm package
- `npm run release:build`
  - runs the full local artifact build without publishing
  - installs the built CLI, shell completions, VSIX, and current-platform desktop app locally
  - gracefully restarts the macOS desktop app and stops if unsaved work prevents it from quitting
- `npm run reinstall`
  - reinstalls the existing CLI, shell completions, VSIX, and desktop artifacts without rebuilding
- `npm run release:publish`
  - requires a clean `main` worktree
  - pushes `main` and waits for that commit's GitHub Release Check workflow
  - rebuilds and installs the release locally, including a graceful desktop restart
  - creates a GitHub release with desktop artifacts
  - triggers the protected GitHub Actions workflow that publishes npm through OIDC
  - updates and pushes the Homebrew tap
- `npm run release:publish:npm`
  - manual fallback that publishes only the staged npm package

Related packaging commands:

- `npm run package:vsix`
- `npm run package:npm`
- `npm run package:npm:dry-run`
- `npm run package:desktop`
- `npm run package:desktop:mac`
- `npm run package:desktop:mac:zip`
- `npm run package:desktop:linux`
- `npm run package:desktop:win`
- `npm run standalone:smoke`

## Prerequisites

Before publishing, verify:

### Packaging dependency override

The development toolchain scopes an `@azure/msal-node` 7.1.0 override to
`@azure/identity`, which is used by `@vscode/vsce`. The version requested by
Azure Identity is affected by
[GHSA-xcx6-jx8p-x3h5](https://github.com/advisories/GHSA-xcx6-jx8p-x3h5).
Remove the override once Azure Identity requests a patched version. Local
credential construction and VSIX packaging are checked; interactive Azure
authentication still requires a separate authenticated check before publishing
through that flow. This dependency is not bundled into the shipped extension.

## Accounts You Need

You need accounts on three services:

### 1. npm

This is required for publishing the standalone package. Routine releases use
npm trusted publishing from GitHub Actions, so no npm token is stored in the
repository.

- Sign up: [npm signup](https://www.npmjs.com/signup)
- Docs: [npm getting started](https://docs.npmjs.com/getting-started)

Configure `@davmash/bygone` with a trusted publisher for the
`davidmashburn/bygone` repository, the `release.yml` workflow, and the
`npm-publish` environment.

### 2. GitHub

This is required because the release script creates a GitHub release and uploads desktop artifacts with `gh`.

- Sign up: [GitHub signup](https://github.com/signup)
- Docs: [Creating an account on GitHub](https://docs.github.com/en/get-started/start-your-journey/creating-an-account-on-github)

After creating the account, authenticate the CLI:

```bash
gh auth login
gh auth status
```

### 3. Visual Studio Marketplace publisher access

This is required for publishing the VS Code extension.

This is a little different from npm and GitHub. Global Azure DevOps Personal
Access Tokens are being retired, while GitHub OIDC support is not yet usable
because Marketplace has not exposed its trusted-publisher policy UI. Until
that rollout completes, publish the packaged VSIX through the Marketplace
publisher page.

Publisher/admin surface:

- Marketplace management: [Visual Studio Marketplace manage](https://marketplace.visualstudio.com/manage)

Current practical flow:

1. Sign in to the Marketplace manage page with your Microsoft account.
2. Confirm the publisher that matches `package.json`:
   - current publisher: `davidmashburn`
3. Open the existing extension's **More Actions** menu and choose **Update**.
4. Upload `bygone-<version>.vsix` on the update page. Do not use
   **New extension** for a listing that already exists.

OIDC support is merged into `microsoft/vscode-vsce` but is not present in its
latest npm release, 3.9.2. Once Marketplace exposes trusted-publisher policies,
add a workflow scoped to `davidmashburn/bygone` and use the first stable
`@vscode/vsce` release that contains `publish --oidc`.

### 4. Homebrew tap repo access

There is no separate Homebrew account for this flow.

What you need is:

- a local checkout of the tap repository
- git push access to that repository

Set:

```bash
export BYGONE_HOMEBREW_TAP=/path/to/homebrew-tap
```

This repository should contain the tap structure used by the release script:

- `Formula/`
- `Casks/`

### 1. npm trusted publishing

The npm package must trust `.github/workflows/release.yml` in
`davidmashburn/bygone`, scoped to the `npm-publish` environment. The GitHub
environment should require a reviewer so pushing a tag does not publish by
itself.

### 2. GitHub authentication

```bash
gh auth status
```

This is required because `release:publish` uses `gh release create`.

### 3. VS Code Marketplace publishing

Package the extension:

```bash
npm run package:vsix
```

Then upload the resulting VSIX through the publisher page. Do not add a new
long-lived PAT merely to automate this temporary gap.

### 4. Homebrew tap checkout

Set:

```bash
export BYGONE_HOMEBREW_TAP=/path/to/homebrew-tap
```

That path must point at a local git checkout of the tap repo. The script writes:

- `Formula/bygone.rb`
- `Casks/bygone-desktop.rb`

and then commits and pushes that tap repo.

## Linux AppImage prerequisites

The ARM64 AppImage needs FUSE 2 and the unversioned `libz.so` library. On Ubuntu
24.04, install them with:

```bash
sudo apt-get install libfuse2t64 zlib1g-dev
chmod +x "Bygone-<version>-arm64.AppImage"
./"Bygone-<version>-arm64.AppImage"
```

A desktop display is required; automated renderer tests can use `xvfb-run`.
When unprivileged user namespaces are unavailable, the generated AppImage
launcher automatically passes `--no-sandbox`, disabling Chromium's sandbox for
that launch. Bygone ignores this Electron switch when parsing its own commands.

## macOS Unsigned Desktop Builds

Published macOS desktop builds are currently **unsigned and not notarized**. After download, Gatekeeper often shows a misleading **“Bygone is damaged”** dialog.

### End-user workaround

The Homebrew desktop cask removes only `com.apple.quarantine` from the installed
Bygone app bundle and displays an unsigned-app caveat. For a manual DMG install,
the equivalent explicit workaround is:

```bash
xattr -dr com.apple.quarantine /Applications/Bygone.app
open /Applications/Bygone.app
```

Or right-click the app → **Open** once, or allow it under **System Settings → Privacy & Security**.

Document this for users in release notes when shipping desktop updates.

### Future signing (not enabled)

Signing helpers are shelved until Apple Developer Program membership is active. They are **not** wired into `release:publish` today.

When ready to enable:

- Config: `packaging/macos/electron-builder.signing.json`
- Optional manual builds: `npm run package:desktop:mac:release`
- Verification: `npm run release:verify-macos` or `node scripts/verify-macos-signing.mjs`
- Re-enable checks in `scripts/release.mjs` (see git history)

Credentials needed later: Developer ID Application cert (`CSC_NAME` / `CSC_LINK`) plus notarization (`APPLE_API_KEY` trio, or `APPLE_ID` + app-specific password + team ID).

## Recommended Release Flow

### Step 1. Confirm the version

```bash
node -p "require('./package.json').version"
```

### Step 2. Run the validation gate

```bash
npm run release:check
npm run standalone:smoke
```

This is the closest thing the repo currently has to a release doctor.

It does **not** check credentials or required environment variables. It only validates the build/package pipeline.

### Step 3. Build all artifacts locally

```bash
npm run release:build
```

This builds:

- VSIX
- staged npm package
- dry-run npm package check
- macOS desktop artifacts
- Linux AppImage
- Windows artifacts

After building, the script installs the CLI, shell completions, VSIX, and
current-platform desktop app locally. On macOS it asks a running Bygone app to
quit normally, stops before replacement if unsaved work keeps the app open,
and restarts the installed app.

If local packaging is partially unavailable, use the lower-level script:

```bash
node ./scripts/release.mjs --skip-dmg
node ./scripts/release.mjs --skip-windows
```

### Step 4. Inspect expected outputs

Expected outputs include:

- `bygone-<version>.vsix`
- `dist/npm-package/`
- `dist/davidmashburn-bygone-<version>.tgz` after pack
- `dist/Bygone-<version>-arm64.dmg`
- `dist/Bygone-<version>-arm64-mac.zip`
- `dist/Bygone-<version>-arm64.AppImage`
- `dist/Bygone Setup <version>.exe`

### Step 5. Publish

```bash
npm run release:publish
```

This runs the full publish path:

1. `gh release create v<version> ... --notes-file CHANGELOG.md`
2. the pushed tag starts `.github/workflows/release.yml`
3. after environment approval, Actions validates the tag and package metadata,
   runs `npm run release:check`, and publishes `dist/npm-package` through OIDC
4. update, commit, and push the Homebrew tap

Publish the VS Code extension separately by uploading the already-built
`bygone-<version>.vsix` through the Marketplace publisher page.

## Homebrew Notes

Homebrew staging files live in:

- `packaging/homebrew/bygone.rb`
- `packaging/homebrew/bygone-desktop.rb`

The publish script will:

- pack the staged npm package into `dist/`
- compute SHA256 for the npm tarball and DMG
- rewrite the formula and cask in the tap checkout
- run `brew style`
- commit and push the tap

If you want a manual audit step from a tap checkout:

```bash
brew audit --new --formula Formula/bygone.rb
brew audit --new --cask Casks/bygone-desktop.rb
```

The repository-local packaging notes are also in:

- [packaging/homebrew/README.md](../packaging/homebrew/README.md)

## Troubleshooting

### `npm run release:publish` fails immediately

Check:

- `gh auth status`
- `echo $BYGONE_HOMEBREW_TAP`

If the GitHub release succeeds but npm publishing does not, inspect the Release
workflow and confirm that both the GitHub `npm-publish` environment and npm
trusted-publisher configuration match `.github/workflows/release.yml`.

### VS Code publishing is not automated

This is currently intentional. `vsce` has merged GitHub OIDC support, but the
Marketplace policy required to authorize the workflow is not publicly
configurable. Upload the VSIX manually and revisit the workflow when both the
Marketplace UI and a stable OIDC-enabled `vsce` release are available.

### DMG build fails on macOS

Use:

```bash
node ./scripts/release.mjs --skip-dmg
```

Then fix the local DMG toolchain before attempting a full publish.

### macOS says the app is damaged after install

This is expected for unsigned desktop builds. See [macOS Unsigned Desktop Builds](#macos-unsigned-desktop-builds).

### Windows packaging fails locally

Use:

```bash
node ./scripts/release.mjs --skip-windows
```

### Homebrew publish fails

Check:

- `BYGONE_HOMEBREW_TAP` points at a real git checkout
- the tap checkout has `Formula/` and `Casks/`
- `brew style` runs successfully

## Current Gap

There is no dedicated `doctor` command yet.

If we add one later, it should check:

- npm auth
- GitHub auth
- Marketplace publisher-page access
- `BYGONE_HOMEBREW_TAP`
- presence of required build tools
- expected artifacts after `release:build`
