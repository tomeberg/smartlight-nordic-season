"""Local protocol for Nordic Season SmartLight."""

import asyncio

from .const import DEFAULT_PORT, COMMAND_TIMEOUT

PORT = DEFAULT_PORT
TIMEOUT = COMMAND_TIMEOUT

CMD_IDENTITY = 0x0A01
CMD_EFFECT = 0x0107
CMD_BRIGHTNESS = 0x0103
CMD_SPEED = 0x0104

EFFECTS = {
    "Combination": 1,
    "Fade-in/Fade-out": 2,
    "Steady-on": 3,
    "Twinkle-Flash": 4,
}


class SmartLightError(Exception):
    """SmartLight communication error."""


def build_command(command, *parameters):
    """Build a SmartLight protocol frame."""
    frame = bytearray(b"\x55\xAA")
    frame.extend(command.to_bytes(2, "big"))

    for parameter in parameters:
        if isinstance(parameter, int):
            if not 0 <= parameter <= 255:
                raise ValueError("Parameter outside 0-255")
            parameter = bytes([parameter])

        if not isinstance(parameter, bytes):
            raise TypeError("Invalid parameter type")

        if len(parameter) > 254:
            raise ValueError("Parameter too long")

        frame.append(len(parameter))
        frame.extend(parameter)

    frame.append(0xFF)
    return bytes(frame)


async def read_response(reader, expected_command):
    """Read and validate a complete response frame."""
    header = await reader.readexactly(4)

    if header[:2] != b"\x55\xAA":
        raise SmartLightError("Invalid response header")

    command = int.from_bytes(header[2:4], "big")

    if command != expected_command:
        raise SmartLightError(
            f"Unexpected response command: {command:04X}"
        )

    parameters = []
    total = 4

    while True:
        length = (await reader.readexactly(1))[0]
        total += 1

        if length == 0xFF:
            return parameters

        total += length

        if total > 1024:
            raise SmartLightError("Response too large")

        parameters.append(
            await reader.readexactly(length)
        )


class SmartLightClient:
    """Asynchronous local SmartLight client."""

    def __init__(self, host, port=PORT):
        self.host = host
        self.port = port
        self._lock = asyncio.Lock()

    async def _exchange(self, command, *parameters):
        writer = None

        try:
            async with asyncio.timeout(TIMEOUT):
                reader, writer = await asyncio.open_connection(
                    self.host, self.port
                )

                writer.write(
                    build_command(command, *parameters)
                )
                await writer.drain()

                return await read_response(reader, command)

        finally:
            if writer is not None:
                try:
                    writer.close()
                    await asyncio.wait_for(
                        writer.wait_closed(),
                        timeout=1.0,
                    )
                except asyncio.CancelledError:
                    self._abort_transport(writer)
                    raise
                except (OSError, asyncio.TimeoutError):
                    self._abort_transport(writer)

    @staticmethod
    def _abort_transport(writer):
        """Abort transport without masking the original result."""
        try:
            writer.transport.abort()
        except Exception:
            pass

    async def request(self, command, *parameters):
        """Send one serialized request."""
        async with self._lock:
            try:
                return await self._exchange(
                    command, *parameters
                )

            except asyncio.TimeoutError as error:
                raise SmartLightError(
                    f"Communication failed: Timeout after {TIMEOUT} seconds "
                    f"({self.host}:{self.port}, command {command:04X})"
                ) from error

            except asyncio.IncompleteReadError as error:
                raise SmartLightError(
                    f"Communication failed: Incomplete response "
                    f"({len(error.partial)}/{error.expected} bytes, "
                    f"{self.host}:{self.port}, command {command:04X})"
                ) from error

            except ConnectionRefusedError as error:
                raise SmartLightError(
                    f"Communication failed: Connection refused "
                    f"({self.host}:{self.port}, command {command:04X})"
                ) from error

            except OSError as error:
                detail = str(error) or type(error).__name__
                raise SmartLightError(
                    f"Communication failed: {detail} "
                    f"({self.host}:{self.port}, command {command:04X})"
                ) from error

    async def identify(self):
        """Read device identity."""
        response = await self.request(CMD_IDENTITY)

        if len(response) != 2:
            raise SmartLightError(
                "Invalid identity response"
            )

        try:
            mac = response[0].decode("ascii")
            name = response[1].decode("utf-8")
        except UnicodeError as error:
            raise SmartLightError(
                "Invalid identity encoding"
            ) from error

        return {
            "mac": mac,
            "name": name,
        }

    async def _set_value(self, command, value):
        """Send a command and validate acknowledgement."""
        response = await self.request(
            command, 255, value
        )

        if response != [b"\x01"]:
            raise SmartLightError(
                f"Command {command:04X} not acknowledged"
            )

    async def turn_off(self):
        await self._set_value(CMD_EFFECT, 0)

    async def set_effect(self, effect):
        if effect not in EFFECTS:
            raise ValueError(f"Unknown effect: {effect}")

        await self._set_value(
            CMD_EFFECT, EFFECTS[effect]
        )

    async def set_brightness(self, brightness):
        await self._set_value(
            CMD_BRIGHTNESS, brightness
        )

    async def set_speed(self, speed):
        await self._set_value(CMD_SPEED, speed)
