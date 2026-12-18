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
- Automatic reconnection without changing lights or timers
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

To install the integration using HACS:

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

We recommend managing schedules in Home Assistant so that
automations can account for daylight, presence and night mode.
An active controller timer can switch the lights back on after
Home Assistant turns them off. To use Home Assistant as the only
scheduler, press the button once. To keep your existing controller
schedules, leave the button untouched.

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

## Reconnecting after an outage

Once the controller responds and its identity is verified, entities
become available again. Home Assistant keeps the last acknowledged
values. A command with a missing acknowledgement may have taken
effect, so the physical state may differ.

Reconnecting leaves power, brightness, effect, speed and timers
untouched. Only clock synchronization resumes automatically.
Disabling timers requires an explicit button press, even after
a connection failure.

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

The integration never automatically replays lighting or timer commands.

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

Automated tests cover:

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

Automated tests simulate outages. Reconnection in this version
has not yet been tested on a physical controller.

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
