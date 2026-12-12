import asyncio
import unittest

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightClient,
    SmartLightError,
)

ACK = bytes.fromhex("55 AA 01 07 01 01 FF")


class ProtocolTests(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.response = ACK
        self.delay = 0
        self.active = 0
        self.max_active = 0
        self.handlers = set()

        self.server = await asyncio.start_server(
            self.handle_client, "127.0.0.1", 0
        )

        self.port = self.server.sockets[0].getsockname()[1]
        self.client = SmartLightClient(
            "127.0.0.1", self.port
        )

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

        tasks = list(self.handlers)
        for task in tasks:
            task.cancel()

        await asyncio.gather(
            *tasks, return_exceptions=True
        )

    async def handle_client(self, reader, writer):
        task = asyncio.current_task()
        self.handlers.add(task)

        self.active += 1
        self.max_active = max(
            self.max_active, self.active
        )

        try:
            await reader.readexactly(9)
            await asyncio.sleep(self.delay)

            if self.response is not None:
                writer.write(self.response)
                await writer.drain()

        finally:
            self.active -= 1
            writer.close()
            try:
                await writer.wait_closed()
            finally:
                self.handlers.discard(task)

    async def test_01_valid_response(self):
        await self.client.set_effect("Steady-on")

    async def test_02_invalid_header(self):
        self.response = bytes.fromhex(
            "00 AA 01 07 01 01 FF"
        )
        with self.assertRaises(SmartLightError):
            await self.client.set_effect("Steady-on")

    async def test_03_wrong_command(self):
        self.response = bytes.fromhex(
            "55 AA 01 04 01 01 FF"
        )
        with self.assertRaises(SmartLightError):
            await self.client.set_effect("Steady-on")

    async def test_04_negative_ack(self):
        self.response = bytes.fromhex(
            "55 AA 01 07 01 00 FF"
        )
        with self.assertRaises(SmartLightError):
            await self.client.set_effect("Steady-on")

    async def test_05_incomplete_response(self):
        self.response = bytes.fromhex(
            "55 AA 01 07 01"
        )
        with self.assertRaises(SmartLightError):
            await self.client.set_effect("Steady-on")

    async def test_06_timeout(self):
        self.delay = 10
        with self.assertRaises(SmartLightError):
            await self.client.set_effect("Steady-on")

    async def test_07_disconnected(self):
        self.server.close()
        await self.server.wait_closed()

        with self.assertRaises(SmartLightError):
            await self.client.set_effect("Steady-on")

    async def test_08_concurrent_commands(self):
        self.delay = 0.2

        await asyncio.gather(
            *[
                self.client.set_effect("Steady-on")
                for _ in range(10)
            ]
        )

        self.assertEqual(self.max_active, 1)

    async def test_09_recovery_after_error(self):
        self.response = b"\x00"

        with self.assertRaises(SmartLightError):
            await self.client.set_effect("Steady-on")

        self.response = ACK
        await self.client.set_effect("Steady-on")


if __name__ == "__main__":
    unittest.main(verbosity=2)
