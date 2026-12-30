# Changelog

All notable changes to this project are recorded in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This project does not yet have a released version; entries below are
unreleased work recorded against the architecture baseline
[Technical Specification v2.14](docs/spec/v2_14.md).

## [Unreleased]

### Added

- Technical Specification v2.14 placed in `docs/spec/v2_14.md` (task 1.1-02).
  The specification is the architecture baseline; it is not superseded by
  this changelog, the sprint plan, or any ADR except where an accepted ADR
  explicitly refines it.
- `CHANGELOG.md` at the repository root (task 1.1-02), referenced by
  `docs/spec/v2_14.md` §0.
- Documentation skeleton directories `docs/{spec,architecture,adr,diagrams,
  events,runbooks,templates}` (task 1.1-01).

### Changed

- `README.md` now links to the Technical Specification v2.14 in
  `docs/spec/v2_14.md` (task 1.1-02).

## How to update this file

- Add one entry per merged change under `[Unreleased]`, grouped under
  `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, or `Security`.
- Link the relevant specification section or accepted ADR; do not record a
  decision here that is not also recorded in its ADR.
- Do not invent release dates, version numbers, or completion claims. Move
  `[Unreleased]` entries under a version heading only when a release is
  actually cut, with the release owner and verification evidence recorded
  in the same change.
