# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Lock ETHOS `0.3.0-beta.4` instead of `0.3.0-beta.3` and rebind the hook runtime to it. No
  specification requirement changes (`skip_specs`).
- Lock ETHOS `0.3.0-beta.3` instead of `0.3.0-beta.2` and rebind the hook runtime to it. No
  specification requirement changes (`skip_specs`).
- Lock ETHOS `0.3.0-beta.2` instead of `0.3.0-beta.1` and rebind the hook runtime to it. No
  specification requirement changes (`skip_specs`).
- The repository runs ETHOS 0.3.0-beta.1: `.config/mise/config.toml` declares it in place of
  0.2.0, and native `mise lock` holds it for macos-arm64. `openspec/config.yaml` gains the
  paradigm's shared design rule on derived measures and protected outcomes. `uv.lock` moves
  pygments to 2.21.1. No requirement of a specification changes (`skip_specs`).

## [0.1.0] - 2026-12-21

### Added

- Adopt the ETHOS repository paradigm, declare the GitHub publication peer and release policy, and add the MIT license.
