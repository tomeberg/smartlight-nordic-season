"""Tests for descriptive SmartLight communication errors."""

import asyncio
import unittest
from unittest.mock import patch

from custom_components.nordic_season_smartlight.protocol import (
    SmartLightClient,
    SmartLightError,
    CMD_IDENTITY,
    TIMEOUT,
)


class TestCommunicationErrors(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.client = SmartLightClient("192.0.2.1", 8899)

    async def check_error(self, error, expected):
        with patch.object(
            self.client, "_exchange", side_effect=error
        ):
            with self.assertRaises(SmartLightError) as ctx:
                await self.client.request(CMD_IDENTITY)

        message = str(ctx.exception)

        self.assertIn("Communication failed:", message)
        self.assertIn(expected, message)
        self.assertIn("192.0.2.1:8899", message)
        self.assertIn("command 0A01", message)
        self.assertIs(ctx.exception.__cause__, error)

    async def test_timeout_message(self):
        await self.check_error(
            asyncio.TimeoutError(),
            f"Timeout after {TIMEOUT} seconds",
        )

    async def test_connection_refused_message(self):
        await self.check_error(
            ConnectionRefusedError(),
            "Connection refused",
        )

    async def test_incomplete_response_message(self):
        await self.check_error(
            asyncio.IncompleteReadError(b"\x55\xAA", 4),
            "Incomplete response (2/4 bytes",
        )

    async def test_network_error_message(self):
        await self.check_error(
            OSError("Network unreachable"),
            "Network unreachable",
        )

    async def test_empty_os_error_message(self):
        await self.check_error(
            OSError(),
            "OSError",
        )
