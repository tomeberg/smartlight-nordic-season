# Changelog

All notable changes to SmartLight Nordic Season
will be documented in this file.

This project follows Semantic Versioning.

## [1.0.0]

### Added

- Native Home Assistant light entity.
- Animation speed control using a number entity.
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
- 87 automated tests.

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

### Known limitations

- The device does not provide verified lighting state.
- Changes made in the original app are not synchronized.
- Animation speed requires the light to be considered on.
- Compatibility with other hardware revisions is unverified.
- Home Assistant versions older than 2026.12.2 are untested.

### Distribution status

- Public distribution is pending logo permission.
- HACS validation requires a public repository.
- The original logo is excluded from the source repository.
