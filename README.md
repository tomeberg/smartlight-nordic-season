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

The integration creates a light entity and a number
entity for animation speed.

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

Disable timers configured in the original app if Home
Assistant is intended to manage the lighting schedule.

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

Commands are not automatically retried. A communication
timeout does not necessarily mean that the device
failed to execute the command.

Adjusting brightness also sends the selected lighting
effect, which may restart the animation.

## Compatibility

The integration has been tested with Home Assistant
2026.12.2 and one Nordic Season SmartLight device.

Compatibility with other hardware revisions and older
Home Assistant versions has not been verified.

## Testing

The project includes 83 automated tests covering protocol
handling, configuration, availability, error recovery,
concurrent operations and persistent storage.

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
