"""Tests for SmartLight TCP connection cleanup."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.nordic_season_smartlight.protocol import (
    CMD_EFFECT,
    SmartLightClient,
    SmartLightError,
)


class TestProtocolCleanup(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.client = SmartLightClient("192.0.2.1")

        self.reader = MagicMock()
        self.writer = MagicMock()

        self.writer.drain = AsyncMock()
        self.writer.wait_closed = AsyncMock()

    async def exchange(self):
        with patch(
            "asyncio.open_connection",
            new=AsyncMock(
                return_value=(self.reader, self.writer)
            ),
        ):
            return await self.client.request(
                CMD_EFFECT, 255, 3
            )

    async def test_normal_cleanup(self):
        with patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            new=AsyncMock(return_value=[b"\x01"]),
        ):
            result = await self.exchange()

        self.assertEqual(result, [b"\x01"])
        self.writer.close.assert_called_once()
        self.writer.wait_closed.assert_awaited_once()
        self.writer.transport.abort.assert_not_called()

    async def test_cleanup_oserror_preserves_ack(self):
        self.writer.wait_closed.side_effect = OSError(
            "Connection reset"
        )

        with patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            new=AsyncMock(return_value=[b"\x01"]),
        ):
            result = await self.exchange()

        self.assertEqual(result, [b"\x01"])
        self.writer.transport.abort.assert_called_once()

    async def test_cleanup_timeout_preserves_ack(self):
        async def stalled_close():
            await asyncio.sleep(60)

        self.writer.wait_closed.side_effect = stalled_close

        with patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            new=AsyncMock(return_value=[b"\x01"]),
        ):
            result = await asyncio.wait_for(
                self.exchange(), timeout=3
            )

        self.assertEqual(result, [b"\x01"])
        self.writer.transport.abort.assert_called_once()

    async def test_original_error_preserved(self):
        self.writer.wait_closed.side_effect = OSError(
            "Cleanup failed"
        )

        with patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            new=AsyncMock(
                side_effect=SmartLightError(
                    "Invalid response header"
                )
            ),
        ):
            with self.assertRaisesRegex(
                SmartLightError, "Invalid response header"
            ):
                await self.exchange()

        self.writer.transport.abort.assert_called_once()

    async def test_cancelled_request_cleanup(self):
        started = asyncio.Event()

        async def stalled_response(*args):
            started.set()
            await asyncio.sleep(60)

        with patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            side_effect=stalled_response,
        ):
            task = asyncio.create_task(self.exchange())

            await asyncio.wait_for(
                started.wait(), timeout=2
            )

            task.cancel()

            with self.assertRaises(asyncio.CancelledError):
                await task

        self.writer.close.assert_called_once()
        self.writer.wait_closed.assert_awaited_once()
        self.assertFalse(self.client._lock.locked())

    async def test_request_timeout_cleanup(self):
        async def stalled_response(*args):
            await asyncio.sleep(60)

        with patch(
            "custom_components.nordic_season_smartlight.protocol.TIMEOUT",
            0.1,
        ), patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            side_effect=stalled_response,
        ):
            with self.assertRaisesRegex(
                SmartLightError, "Timeout"
            ):
                await self.exchange()

        self.writer.close.assert_called_once()
        self.writer.wait_closed.assert_awaited_once()
        self.assertFalse(self.client._lock.locked())

    async def test_ack_survives_communication_deadline(self):
        async def delayed_close():
            await asyncio.sleep(0.3)

        self.writer.wait_closed.side_effect = delayed_close

        with patch(
            "custom_components.nordic_season_smartlight.protocol.TIMEOUT",
            0.1,
        ), patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            new=AsyncMock(return_value=[bytes([1])]),
        ):
            result = await asyncio.wait_for(
                self.exchange(), timeout=2
            )

        self.assertEqual(result, [bytes([1])])
        self.writer.wait_closed.assert_awaited_once()
        self.writer.transport.abort.assert_not_called()
        self.assertFalse(self.client._lock.locked())

    async def test_cancellation_during_cleanup(self):
        started = asyncio.Event()

        async def stalled_close():
            started.set()
            await asyncio.sleep(60)

        self.writer.wait_closed.side_effect = stalled_close

        with patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            new=AsyncMock(return_value=[bytes([1])]),
        ):
            task = asyncio.create_task(self.exchange())

            try:
                await asyncio.wait_for(
                    started.wait(), timeout=2
                )
            finally:
                task.cancel()

                with self.assertRaises(asyncio.CancelledError):
                    await task

        self.writer.close.assert_called_once()
        self.writer.transport.abort.assert_called_once()
        self.assertFalse(self.client._lock.locked())

    async def test_abort_failure_preserves_ack(self):
        self.writer.wait_closed.side_effect = OSError(
            "Cleanup failed"
        )
        self.writer.transport.abort.side_effect = RuntimeError(
            "Abort failed"
        )

        with patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            new=AsyncMock(return_value=[bytes([1])]),
        ):
            result = await self.exchange()

        self.assertEqual(result, [bytes([1])])
        self.writer.transport.abort.assert_called_once()
        self.assertFalse(self.client._lock.locked())

    async def test_abort_failure_preserves_original_error(self):
        self.writer.wait_closed.side_effect = OSError(
            "Cleanup failed"
        )
        self.writer.transport.abort.side_effect = RuntimeError(
            "Abort failed"
        )

        original = SmartLightError("Invalid response header")

        with patch(
            "custom_components.nordic_season_smartlight.protocol.read_response",
            new=AsyncMock(side_effect=original),
        ):
            with self.assertRaises(SmartLightError) as ctx:
                await self.exchange()

        self.assertIs(ctx.exception, original)
        self.writer.transport.abort.assert_called_once()
        self.assertFalse(self.client._lock.locked())
