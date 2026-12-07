# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [v2.0.0] - 2026-12-07

### Added

- Connectivity check with automatic rollback. Before a rebuild the role
  saves the UFW configuration; after the rebuild a watchdog on the host
  enables UFW, and Ansible reconnects over a new connection. Without that
  confirmation within `ufw_confirm_timeout` (7) seconds, the watchdog
  restores the saved configuration after `ufw_watchdog_timeout` (10)
  seconds. New variables: `ufw_watchdog_timeout`, `ufw_confirm_timeout`,
  `ufw_recover_timeout`, `ufw_switch_confirm`, `ufw_run_dir`,
  `ufw_watchdog_path`.

### Removed

- SSH guard and its variables `ufw_ssh_guard` and
  `ufw_ssh_guard_connection`. The static analysis of the rules is replaced
  by the connectivity check, which tests the real connection. Setting the
  removed variables has no effect.

## [v1.1.0] - 2026-12-01

### Added

- SSH guard: before changing anything, the role fails if the declared
  rules would block the SSH connection Ansible uses to reach the host.
  Enabled by default; disable with `ufw_ssh_guard: false`.

## [v1.0.2] - 2026-11-23

### Changed

- README: removed the testing, releasing, license and author sections,
  which are aimed at maintainers rather than users of the role.

## [v1.0.1] - 2026-11-23

### Changed

- README: installation from Ansible Galaxy (`Maksym-Ototiuk.ufw`), under a
  local role name, and from GitHub.

## [v1.0.0] - 2026-11-20

Initial release.

### Added

- Declarative UFW rule management: rules are declared per service in
  `ufw_common`, `ufw_group` and `ufw_host` (merged per service), or in
  `ufw` (complete rule set for a host).
- Support for every `community.general.ufw` rule parameter. List-valued
  fields expand into one rule per combination.
- Reconciliation: missing, changed and undeclared rules are detected, and
  the rule set is rebuilt only when needed.
- Check mode support.
- Validation of rule comments and detection of duplicate rule definitions.
- Molecule tests for Ubuntu 24.04 and 26.04, and GitHub Actions workflows
  for CI and releases.

[v2.0.0]: https://github.com/Maksym-Ototiuk/ansible-role-ufw/compare/v1.1.0...v2.0.0
[v1.1.0]: https://github.com/Maksym-Ototiuk/ansible-role-ufw/compare/v1.0.2...v1.1.0
[v1.0.2]: https://github.com/Maksym-Ototiuk/ansible-role-ufw/compare/v1.0.1...v1.0.2
[v1.0.1]: https://github.com/Maksym-Ototiuk/ansible-role-ufw/compare/v1.0.0...v1.0.1
[v1.0.0]: https://github.com/Maksym-Ototiuk/ansible-role-ufw/releases/tag/v1.0.0
