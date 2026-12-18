# Changelog

All notable changes to SmartLight Nordic Season
will be documented in this file.

This project follows Semantic Versioning.

## [1.0.1] - Unreleased

### Fixed

- Reconnection now checks identity and restores availability without
  turning lights on, changing effects or brightness, or resetting timers.
- Preserve the last acknowledged settings after failed or cancelled
  commands. Keep successful parts of a multi-command operation.
- Only the explicit Disable internal timers button clears both schedules.
  Clock synchronization resumes independently after reconnection.

## [1.0.0]

### Added

- Native Home Assistant light entity.
- Animation speed control using a number entity.
- Configuration button to disable both internal timers.
- Automatic clock synchronization at startup and every
  ten minutes, including when the light is off.
- Clock synchronization retry handling.
- Automatic recovery synchronization after communication
  failures.
- Recovery disables both timers, selects Steady-on and
  sets brightness to 100%.
- Persistent state restoration without lighting commands
  during ordinary Home Assistant restarts.
- Local TCP communication on port 8899.
- On/off control and brightness adjustment.
- Support for all four original lighting effects.
- Configuration through the Home Assistant UI.
- Network address reconfiguration.
- Automatic availability monitoring.
- Persistent storage of last acknowledged settings.
- Device identity verification before control commands.
- English and Norwegian translations.
- HACS repository configuration.
- Manual installation support.
- Automated GitHub Actions testing.
- Home Assistant Hassfest validation.
- HACS repository validation workflow.
- Automated release packaging with SHA256 checksums.
- English and Norwegian documentation.
- 188 automated tests.

### Security and reliability

- Serialized device communication.
- Command acknowledgement validation.
- Network timeout handling.
- Recovery after communication failures.
- Protection against controlling an unexpected device.
- Handling of incomplete and invalid responses.
- No cloud services or external runtime dependencies.
- No firmware modifications.
- No lighting commands during Home Assistant startup.
- Anonymized test data.
- Bounded TCP connection cleanup.
- Forced transport closure on cleanup failure.
- Dedicated TCP cleanup and cancellation tests.
- Separate communication and TCP cleanup timeouts.
- Preserve acknowledged responses during cleanup.
- Handle cancellation during connection closure.
- Preserve original errors if transport abort fails.
- Improved timeout and connection recovery tests.
- Serialized manual commands, recovery and clock synchronization.
- Full recovery retry after incomplete recovery.
- Automatic recovery cooldown following failed attempts.
- Duplicate clock synchronization attempt protection.
- Clock synchronization task cancellation during shutdown.
- Daylight-saving transition tests.
- Persistent storage failure handling and retry.
- Improved entity and translation consistency tests.
- Physical lighting, timer disable, clock acknowledgement
  and restart persistence verification.

### Known limitations

- The device does not provide verified lighting state.
- Changes made in the original app are not synchronized.
- Animation speed requires the light to be considered on.
- Compatibility with other hardware revisions is unverified.
- Home Assistant versions older than 2026.12.2 are untested.
- Recovery deliberately turns the light on after an observed
  communication failure, including network-only interruptions.
- Recovery does not change animation speed.
- Disabling internal timers overwrites previous timer schedules.
- The device does not provide direct clock readback.
- Exact second-level clock accuracy is not guaranteed.
- The final dedicated physical recovery test was omitted.
- Extreme event-loop delays affecting clock scheduling
  have not been fully verified.

### Distribution status

- An independent integration icon is included.
- The original Nordic Season logo is excluded pending permission.
- HACS validation requires a public repository.
