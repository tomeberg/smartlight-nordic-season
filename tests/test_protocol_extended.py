import asyncio
import unittest

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightClient,
    SmartLightError,
    build_command,
    read_response,
    CMD_EFFECT,
    CMD_BRIGHTNESS,
    CMD_SPEED,
    CMD_IDENTITY,
)


class ExtendedProtocolTests(unittest.IsolatedAsyncioTestCase):

    async def test_10_fragmented_response(self):
        reader = asyncio.StreamReader()

        async def feed():
            for value in bytes.fromhex("55 AA 01 07 01 01 FF"):
                reader.feed_data(bytes([value]))
                await asyncio.sleep(0.01)
            reader.feed_eof()

        task = asyncio.create_task(feed())
        result = await read_response(reader, CMD_EFFECT)
        await task

        self.assertEqual(result, [b"\x01"])

    async def test_11_ff_parameter(self):
        reader = asyncio.StreamReader()
        reader.feed_data(
            bytes.fromhex("55 AA 01 03 01 FF FF")
        )
        reader.feed_eof()

        result = await read_response(
            reader, CMD_BRIGHTNESS
        )
        self.assertEqual(result, [b"\xFF"])

    async def test_12_command_encoding(self):
        self.assertEqual(
            build_command(CMD_BRIGHTNESS, 255, 255),
            bytes.fromhex("55 AA 01 03 01 FF 01 FF FF"),
        )

        self.assertEqual(
            build_command(CMD_SPEED, 255, 0),
            bytes.fromhex("55 AA 01 04 01 FF 01 00 FF"),
        )

        self.assertEqual(
            build_command(CMD_IDENTITY),
            bytes.fromhex("55 AA 0A 01 FF"),
        )

    async def test_13_invalid_values(self):
        for value in (-1, 256, 1000):
            with self.assertRaises(ValueError):
                build_command(CMD_BRIGHTNESS, 255, value)

    async def test_14_invalid_effect(self):
        client = SmartLightClient("127.0.0.1")

        with self.assertRaises(ValueError):
            await client.set_effect("Invalid effect")

    async def test_15_cancellation_releases_lock(self):
        client = SmartLightClient("127.0.0.1")
        started = asyncio.Event()

        async def exchange(*args):
            started.set()
            await asyncio.sleep(60)

        client._exchange = exchange

        task = asyncio.create_task(
            client.set_effect("Steady-on")
        )

        await asyncio.wait_for(started.wait(), 1)
        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertFalse(client._lock.locked())

        async def successful_exchange(*args):
            return [b"\x01"]

        client._exchange = successful_exchange

        await asyncio.wait_for(
            client.set_effect("Steady-on"), 1
        )

    async def test_16_timeout_releases_lock(self):
        from unittest.mock import AsyncMock, patch

        client = SmartLightClient("127.0.0.1")

        async def stalled_connection(*args, **kwargs):
            await asyncio.sleep(60)

        with patch(
            "custom_components.nordic_season_smartlight.protocol.TIMEOUT",
            0.1,
        ), patch(
            "asyncio.open_connection",
            side_effect=stalled_connection,
        ):
            with self.assertRaisesRegex(
                SmartLightError, "Timeout after"
            ):
                await asyncio.wait_for(
                    client.set_effect("Steady-on"),
                    timeout=2,
                )

        self.assertFalse(client._lock.locked())

        with patch.object(
            client,
            "_exchange",
            new=AsyncMock(return_value=[bytes([1])]),
        ):
            await asyncio.wait_for(
                client.set_effect("Steady-on"),
                timeout=1,
            )

        self.assertFalse(client._lock.locked())



if __name__ == "__main__":
    unittest.main(verbosity=2)
