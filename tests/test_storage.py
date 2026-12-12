"""Tests for persistent SmartLight state."""

import tempfile
import unittest

from unittest.mock import AsyncMock, patch
from homeassistant.core import HomeAssistant

from custom_components.nordic_season_smartlight.storage import (
    SmartLightStorage,
    empty_state,
    validate_state,
)


class TestStorage(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.hass = HomeAssistant(self.temp.name)

        self.storage = SmartLightStorage(
            self.hass, "storage_test"
        )

        self.state = {
            "is_on": True,
            "brightness": 128,
            "effect": "Fade-in/Fade-out",
            "speed": 200,
        }

    async def asyncTearDown(self):
        self.temp.cleanup()

    async def test_missing_storage(self):
        self.assertEqual(
            await self.storage.async_load(),
            empty_state(),
        )

    async def test_save_and_restore(self):
        self.assertTrue(
            await self.storage.async_save(self.state)
        )

        restored = SmartLightStorage(
            self.hass, "storage_test"
        )

        self.assertEqual(
            await restored.async_load(),
            self.state,
        )

    async def test_independent_devices(self):
        await self.storage.async_save(self.state)

        other = SmartLightStorage(
            self.hass, "other_device"
        )

        self.assertEqual(
            await other.async_load(),
            empty_state(),
        )

    async def test_invalid_values(self):
        self.assertEqual(
            validate_state({
                "is_on": "true",
                "brightness": 256,
                "effect": "Invalid",
                "speed": -1,
            }),
            empty_state(),
        )

    async def test_partial_invalid_state(self):
        state = dict(self.state)
        state["speed"] = 999

        result = validate_state(state)

        self.assertTrue(result["is_on"])
        self.assertEqual(result["brightness"], 128)
        self.assertEqual(
            result["effect"], "Fade-in/Fade-out"
        )
        self.assertIsNone(result["speed"])

    async def test_boolean_rejected_as_number(self):
        result = validate_state({
            "brightness": True,
            "speed": False,
        })

        self.assertEqual(result, empty_state())

    async def test_load_failure(self):
        with patch.object(
            self.storage._store,
            "async_load",
            new=AsyncMock(
                side_effect=OSError("Read failure")
            ),
        ):
            with self.assertLogs(level="ERROR"):
                result = await self.storage.async_load()

        self.assertEqual(result, empty_state())

    async def test_save_failure(self):
        with patch.object(
            self.storage._store,
            "async_save",
            new=AsyncMock(
                side_effect=OSError("Write failure")
            ),
        ):
            with self.assertLogs(level="ERROR"):
                result = await self.storage.async_save(
                    self.state
                )

        self.assertFalse(result)

    async def test_corrupted_storage_file(self):
        from pathlib import Path

        self.assertTrue(
            await self.storage.async_save(self.state)
        )

        path = (
            Path(self.temp.name)
            / ".storage"
            / "nordic_season_smartlight.storage_test"
        )

        self.assertTrue(path.is_file())

        await self.hass.async_add_executor_job(
            path.write_text,
            "{ invalid json",
        )

        restored = SmartLightStorage(
            self.hass, "storage_test"
        )

        self.assertEqual(
            await restored.async_load(),
            empty_state(),
        )

    async def test_remove_storage(self):
        await self.storage.async_save(self.state)
        await self.storage.async_remove()

        restored = SmartLightStorage(
            self.hass, "storage_test"
        )

        self.assertEqual(
            await restored.async_load(),
            empty_state(),
        )

    async def test_remove_preserves_other_device(self):
        other = SmartLightStorage(
            self.hass, "other_device"
        )

        await self.storage.async_save(self.state)
        await other.async_save(self.state)

        await self.storage.async_remove()

        self.assertEqual(
            await other.async_load(),
            self.state,
        )

    async def test_remove_missing_storage(self):
        await self.storage.async_remove()

        self.assertEqual(
            await self.storage.async_load(),
            empty_state(),
        )


if __name__ == "__main__":
    unittest.main()
