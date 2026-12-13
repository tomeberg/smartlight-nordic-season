"""Test SmartLight timer and clock protocol."""

import asyncio
import unittest

from unittest.mock import AsyncMock, patch

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightClient,
    SmartLightError,
)


class TestTimerProtocol(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.frames = []
        self.response = None
        self.handlers = set()

        self.server = await asyncio.start_server(
            self.handle_client, "127.0.0.1", 0
        )

        self.client = SmartLightClient(
            "127.0.0.1",
            self.server.sockets[0].getsockname()[1],
        )

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

        tasks = tuple(self.handlers)

        for task in tasks:
            task.cancel()

        if tasks:
            await asyncio.gather(
                *tasks, return_exceptions=True
            )

    async def handle_client(self, reader, writer):
        task = asyncio.current_task()
        self.handlers.add(task)

        try:
            header = await reader.readexactly(4)
            frame = bytearray(header)

            while True:
                length = await reader.readexactly(1)
                frame.extend(length)

                if length == b"\xff":
                    break

                frame.extend(
                    await reader.readexactly(length[0])
                )

            self.frames.append(bytes(frame))

            response = self.response

            if response is None:
                response = header + b"\x01\x01\xff"

            writer.write(response)
            await writer.drain()

        finally:
            writer.close()

            try:
                await writer.wait_closed()
            finally:
                self.handlers.discard(task)

    async def test_timer_1_enable(self):
        await self.client.set_timer(
            1, True, 6, 0, 23, 0
        )

        self.assertEqual(self.frames, [
            bytes.fromhex(
                "55 AA 01 02 01 01 01 01 "
                "02 06 00 02 17 00 FF"
            )
        ])

    async def test_timer_2_enable(self):
        await self.client.set_timer(
            2, True, 15, 30, 23, 55
        )

        self.assertEqual(self.frames, [
            bytes.fromhex(
                "55 AA 01 02 01 02 01 01 "
                "02 0F 1E 02 17 37 FF"
            )
        ])

    async def test_timer_1_disable(self):
        await self.client.disable_timer(1)

        self.assertEqual(self.frames, [
            bytes.fromhex(
                "55 AA 01 02 01 01 01 00 "
                "02 12 00 02 06 00 FF"
            )
        ])

    async def test_timer_2_disable(self):
        await self.client.disable_timer(2)

        self.assertEqual(self.frames, [
            bytes.fromhex(
                "55 AA 01 02 01 02 01 00 "
                "02 12 00 02 06 00 FF"
            )
        ])

    async def test_timer_boundary_values(self):
        await self.client.set_timer(
            1, True, 0, 0, 23, 59
        )

        self.assertEqual(self.frames, [
            bytes.fromhex(
                "55 AA 01 02 01 01 01 01 "
                "02 00 00 02 17 3B FF"
            )
        ])

    async def test_clock_sync(self):
        await self.client.sync_time(23, 7)

        self.assertEqual(self.frames, [
            bytes.fromhex(
                "55 AA 01 0E 02 17 07 FF"
            )
        ])

    async def test_clock_boundary_values(self):
        await self.client.sync_time(0, 0)
        await self.client.sync_time(23, 59)

        self.assertEqual(self.frames, [
            bytes.fromhex(
                "55 AA 01 0E 02 00 00 FF"
            ),
            bytes.fromhex(
                "55 AA 01 0E 02 17 3B FF"
            ),
        ])

    async def test_invalid_timer_number(self):
        with patch.object(
            self.client, "request", new=AsyncMock()
        ) as request:

            for timer in (0, 3, -1, True, 1.0, "1"):
                with self.subTest(timer=timer):
                    with self.assertRaises(ValueError):
                        await self.client.set_timer(
                            timer, True, 6, 0, 23, 0
                        )

            request.assert_not_awaited()

    async def test_invalid_enabled_value(self):
        with patch.object(
            self.client, "request", new=AsyncMock()
        ) as request:

            for enabled in (0, 1, None, "true", 1.0):
                with self.subTest(enabled=enabled):
                    with self.assertRaises(ValueError):
                        await self.client.set_timer(
                            1, enabled, 6, 0, 23, 0
                        )

            request.assert_not_awaited()

    async def test_invalid_timer_hours(self):
        with patch.object(
            self.client, "request", new=AsyncMock()
        ) as request:

            for value in (-1, 24, True, 6.5, "6"):
                for index in (2, 4):
                    args = [1, True, 6, 0, 23, 0]
                    args[index] = value

                    with self.subTest(
                        value=value, index=index
                    ):
                        with self.assertRaises(ValueError):
                            await self.client.set_timer(*args)

            request.assert_not_awaited()

    async def test_invalid_timer_minutes(self):
        with patch.object(
            self.client, "request", new=AsyncMock()
        ) as request:

            for value in (-1, 60, False, 1.5, "30"):
                for index in (3, 5):
                    args = [1, True, 6, 0, 23, 0]
                    args[index] = value

                    with self.subTest(
                        value=value, index=index
                    ):
                        with self.assertRaises(ValueError):
                            await self.client.set_timer(*args)

            request.assert_not_awaited()

    async def test_invalid_clock_values(self):
        with patch.object(
            self.client, "request", new=AsyncMock()
        ) as request:

            for args in (
                (-1, 0),
                (24, 0),
                (0, -1),
                (0, 60),
                (True, 0),
                (0, False),
                (1.5, 0),
                (0, 1.5),
                ("12", 0),
                (12, "30"),
            ):
                with self.subTest(args=args):
                    with self.assertRaises(ValueError):
                        await self.client.sync_time(*args)

            request.assert_not_awaited()

    async def test_timer_invalid_ack(self):
        for response in (
            "55 AA 01 02 01 00 FF",
            "55 AA 01 02 FF",
            "55 AA 01 02 01 01 01 01 FF",
            "55 AA 01 02 01",
            "55 AA 01 0E 01 01 FF",
            "00 AA 01 02 01 01 FF",
        ):
            with self.subTest(response=response):
                self.response = bytes.fromhex(response)

                with self.assertRaises(SmartLightError):
                    await self.client.disable_timer(1)

                self.assertFalse(self.client._lock.locked())

        self.response = None
        await self.client.disable_timer(1)

    async def test_clock_invalid_ack(self):
        for response in (
            "55 AA 01 0E 01 00 FF",
            "55 AA 01 0E FF",
            "55 AA 01 0E 01 01 01 01 FF",
            "55 AA 01 0E 01",
            "55 AA 01 02 01 01 FF",
            "00 AA 01 0E 01 01 FF",
        ):
            with self.subTest(response=response):
                self.response = bytes.fromhex(response)

                with self.assertRaises(SmartLightError):
                    await self.client.sync_time(12, 30)

                self.assertFalse(self.client._lock.locked())

        self.response = None
        await self.client.sync_time(12, 30)


if __name__ == "__main__":
    unittest.main(verbosity=2)
