# SmartLight Nordic Season

[🇳🇴 Norsk dokumentasjon](README.nb.md)

An unofficial Home Assistant integration for Nordic Season
SmartLight Christmas trees.

Control your Christmas tree directly from Home Assistant
over your local network, without cloud services or
modifications to the original firmware.

## Features

- Local on/off control
- Brightness adjustment
- Adjustable animation speed
- Four lighting effects:
  - Combination
  - Fade-in/Fade-out
  - Steady-on
  - Twinkle-Flash
- Disable both internal device timers
- Automatic device clock synchronization
- Automatic recovery synchronization
- Automatic availability monitoring
- Persistent last-known settings
- Network address reconfiguration
- English and Norwegian translations
- No cloud account required

## Requirements

- Home Assistant 2026.12.2 or newer
- A compatible Nordic Season SmartLight Christmas tree
- The tree must already be connected to your Wi-Fi network
- Home Assistant must be able to reach the tree on TCP port 8899

A DHCP reservation is recommended.

## Installation using HACS

Once the repository is publicly available:

1. Open HACS in Home Assistant.
2. Open the three-dot menu.
3. Select Custom repositories.
4. Add the following repository:

   https://github.com/tomeberg/smartlight-nordic-season

5. Select Integration as the category.
6. Download SmartLight Nordic Season.
7. Restart Home Assistant.

## Manual installation

1. Download the ZIP package from GitHub Releases.
2. Extract the archive into your Home Assistant
   configuration directory.
3. Verify that the integration is located at:

   custom_components/nordic_season_smartlight/

4. Restart Home Assistant.

## Configuration

1. Open Settings > Devices & services.
2. Select Add integration.
3. Search for SmartLight Nordic Season.
4. Enter the IP address of your Christmas tree.
5. Leave the port at 8899 unless otherwise required.
6. Choose a device name.
7. Submit the configuration.

The integration creates three entities:

- Light: on/off, brightness and lighting effects.
- Number: animation speed from 0 to 100%.
- Button: Disable internal timers.

## Important limitations

The device acknowledges control commands but does not
provide verified feedback about its current lighting state.

Home Assistant therefore displays the last acknowledged
settings. Changes made using the original SmartLight app
are not automatically synchronized.

Availability is checked every 30 seconds.

Animation speed can only be adjusted when the integration
considers the light to be on.

The integration does not modify the device firmware
or send lighting commands during startup.

## Internal timers

Use the Disable internal timers button to disable both
timers stored in the device.

This replaces both timer schedules with disabled default
schedules (18:00 to 06:00). Previous timer settings are
not preserved.

Use Home Assistant automations to manage lighting schedules.
Timers enabled again through the original app may operate
independently of Home Assistant.

## Automatic clock synchronization

The device clock is synchronized:

- At the first scheduled opportunity after integration startup.
- Every ten minutes, at second 30.
- After successful recovery from a communication failure.
- Regardless of whether the light is on or off.

Clock synchronization is attempted within seconds 25 to 35
of the scheduled minute. Failed attempts are retried at
a subsequent eligible minute.

The device acknowledges the hour and minute command but
does not provide direct clock readback. Exact second-level
clock accuracy cannot be guaranteed.

## Recovery synchronization

After an observed communication failure following successful
device identification, the integration performs recovery
when communication becomes available again.

The recovery sequence:

1. Verify device identity.
2. Disable internal timer 1.
3. Disable internal timer 2.
4. Select Steady-on.
5. Set brightness to 100%.
6. Update and persist the acknowledged lighting state.
7. Schedule clock synchronization.

**Important:** Recovery deliberately turns the light on,
even if it was previously off. This also applies to a
network interruption without a device power interruption.

Animation speed is not changed during recovery.

If recovery fails, the entire recovery sequence is retried.
Automatic recovery attempts have a 30-second cooldown
following a failed attempt. Manual commands may initiate
recovery sooner.

An ordinary Home Assistant restart does not trigger recovery.

## Persistent state

The integration stores the last acknowledged on/off state,
brightness, lighting effect and animation speed.

These values are restored when Home Assistant restarts,
without reapplying lighting commands to the device.

Failed storage writes are retried during subsequent
successful operations or availability checks. If Home
Assistant stops before a successful write, the latest
settings may not be preserved.

Stored settings are assumed state, not verified physical
device state.

## Network security

The integration communicates directly with the device
using unencrypted TCP on the local network.

Do not expose TCP port 8899 to the internet or configure
port forwarding to the device.

Device identity verification helps prevent accidental
control of an unexpected device. It is not cryptographic
authentication.

## Communication and device identity

The integration verifies both the reported device
identifier and its internal device name.

Renaming the device in the original SmartLight app
may cause the integration to reject the device.
Changing its display name in Home Assistant is safe.

Each TCP request has a five-second timeout.
Connection cleanup may require one additional second.

Individual manual control commands are not automatically
replayed. Recovery and clock synchronization have their own
retry mechanisms.

A communication timeout does not necessarily mean that the
device failed to execute the command.

Adjusting brightness also sends the selected lighting
effect, which may restart the animation.

## Compatibility

The integration has been tested with Home Assistant
2026.12.2 and one Nordic Season SmartLight device.

Compatibility with other hardware revisions and older
Home Assistant versions has not been verified.

## Testing

The project includes 188 automated tests covering:

- TCP protocol and acknowledgement validation.
- Configuration and device identity verification.
- Availability monitoring and recovery.
- Internal timer commands.
- Clock synchronization and daylight-saving transitions.
- Concurrent operations and cancellation.
- Persistent storage and storage failure recovery.
- Entity behavior and translation consistency.
- Integration lifecycle and scheduler behavior.

Physical testing on one compatible device has verified:

- All 13 planned lighting control checks.
- Disabling both internal timers.
- Periodic clock synchronization acknowledgements.
- Clock synchronization after Home Assistant restart.
- Persistent state restoration after restart.
- Unchanged physical lighting during restart.

The final recovery implementation was tested automatically,
but its dedicated physical interruption test was omitted.
Clock scheduling under extreme event-loop delays has not
been fully verified.

## Support

Report issues at:

https://github.com/tomeberg/smartlight-nordic-season/issues

## Disclaimer

This is an independent, unofficial integration.
It is not affiliated with or endorsed by Nordic Season.
Original product names and trademarks belong to their
respective owners.

## License

The integration's original source code and documentation
are licensed under the [MIT License](LICENSE).

Third-party trademarks, logos, applications and firmware
are not covered by this license.
