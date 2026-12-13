"""Test SmartLight Home Assistant entities."""

import json
import unittest

from pathlib import Path
from unittest.mock import AsyncMock, Mock

import test_coordinator

from homeassistant.const import EntityCategory
from homeassistant.components.light import ColorMode, LightEntityFeature
from homeassistant.components.number import NumberMode

from custom_components.nordic_season_smartlight import (
    light,
    number,
    button,
)


class TestEntities(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        await test_coordinator.TestCoordinator.asyncSetUp(self)

        self.entry.runtime_data = self.coordinator

        self.light = light.SmartLightEntity(
            self.coordinator, self.entry
        )

        self.speed = number.SmartLightSpeedEntity(
            self.coordinator, self.entry
        )

        self.button = button.SmartLightDisableTimersButton(
            self.coordinator
        )

    async def asyncTearDown(self):
        await test_coordinator.TestCoordinator.asyncTearDown(self)

    async def test_unique_ids(self):
        prefix = self.entry.unique_id

        self.assertEqual(
            self.light.unique_id, f"{prefix}_light"
        )
        self.assertEqual(
            self.speed.unique_id, f"{prefix}_speed"
        )
        self.assertEqual(
            self.button.unique_id,
            f"{prefix}_disable_internal_timers",
        )

    async def test_shared_device(self):
        for entity in (
            self.light, self.speed, self.button
        ):
            self.assertEqual(
                entity.device_info,
                self.coordinator.device_info,
            )

    async def test_availability(self):
        for available in (True, False):
            self.coordinator.last_update_success = available

            for entity in (
                self.light, self.speed, self.button
            ):
                self.assertEqual(
                    entity.available, available
                )

    async def test_unknown_state(self):
        self.assertIsNone(self.light.is_on)
        self.assertIsNone(self.light.brightness)
        self.assertIsNone(self.light.effect)
        self.assertIsNone(self.speed.native_value)

    async def test_light_properties(self):
        self.assertTrue(self.light.assumed_state)

        self.assertEqual(
            self.light.color_mode, ColorMode.BRIGHTNESS
        )
        self.assertEqual(
            self.light.supported_color_modes,
            {ColorMode.BRIGHTNESS},
        )
        self.assertEqual(
            self.light.supported_features,
            LightEntityFeature.EFFECT,
        )
        self.assertEqual(
            self.light.effect_list,
            [
                "Combination",
                "Fade-in/Fade-out",
                "Steady-on",
                "Twinkle-Flash",
            ],
        )

    async def test_acknowledged_light_state(self):
        self.coordinator.is_on = True
        self.coordinator.effect = "Steady-on"

        self.assertTrue(self.light.is_on)
        self.assertEqual(self.light.effect, "Steady-on")

        self.coordinator.is_on = False
        self.assertFalse(self.light.is_on)

    async def test_brightness_read_conversion(self):
        for value in range(256):
            self.coordinator.brightness = value

            self.assertEqual(
                self.light.brightness,
                1 + round(value * 254 / 255),
            )

    async def test_brightness_write_conversion(self):
        self.coordinator.async_turn_on = AsyncMock()

        for value in range(1, 256):
            await self.light.async_turn_on(
                brightness=value
            )

            self.coordinator.async_turn_on\
                .assert_awaited_with(
                    brightness=round(
                        (value - 1) * 255 / 254
                    ),
                    effect=None,
                )

        self.assertEqual(
            self.coordinator.async_turn_on.await_count,
            255,
        )

    async def test_zero_brightness_turns_off(self):
        self.coordinator.async_turn_on = AsyncMock()
        self.coordinator.async_turn_off = AsyncMock()

        await self.light.async_turn_on(brightness=0)

        self.coordinator.async_turn_off\
            .assert_awaited_once_with()

        self.coordinator.async_turn_on\
            .assert_not_awaited()

    async def test_effect_command(self):
        self.coordinator.async_turn_on = AsyncMock()

        await self.light.async_turn_on(
            effect="Twinkle-Flash"
        )

        self.coordinator.async_turn_on\
            .assert_awaited_once_with(
                brightness=None,
                effect="Twinkle-Flash",
            )

    async def test_turn_off(self):
        self.coordinator.async_turn_off = AsyncMock()

        await self.light.async_turn_off()

        self.coordinator.async_turn_off\
            .assert_awaited_once_with()

    async def test_speed_properties(self):
        self.assertTrue(self.speed.assumed_state)
        self.assertEqual(self.speed.native_min_value, 0)
        self.assertEqual(self.speed.native_max_value, 100)
        self.assertEqual(self.speed.native_step, 1)
        self.assertEqual(self.speed.mode, NumberMode.SLIDER)
        self.assertEqual(
            self.speed.native_unit_of_measurement, "%"
        )
        self.assertEqual(
            self.speed.translation_key, "speed"
        )

    async def test_speed_read_conversion(self):
        for value in range(256):
            self.coordinator.speed = value

            self.assertEqual(
                self.speed.native_value,
                round(value * 100 / 255),
            )

    async def test_speed_write_conversion(self):
        self.coordinator.async_set_speed = AsyncMock()

        for value in range(101):
            await self.speed.async_set_native_value(value)

            self.coordinator.async_set_speed\
                .assert_awaited_with(
                    round(value * 255 / 100)
                )

        self.assertEqual(
            self.coordinator.async_set_speed.await_count,
            101,
        )

    async def test_button_properties(self):
        self.assertEqual(
            self.button.entity_category,
            EntityCategory.CONFIG,
        )
        self.assertEqual(
            self.button.translation_key,
            "disable_internal_timers",
        )

    async def test_button_press(self):
        self.coordinator.async_disable_timers = AsyncMock()

        await self.button.async_press()

        self.coordinator.async_disable_timers\
            .assert_awaited_once_with()

    async def test_platform_registration(self):
        platforms = (
            (light, light.SmartLightEntity),
            (number, number.SmartLightSpeedEntity),
            (button, button.SmartLightDisableTimersButton),
        )

        for platform, entity_type in platforms:
            add = Mock()

            await platform.async_setup_entry(
                self.hass, self.entry, add
            )

            add.assert_called_once()

            entities = add.call_args.args[0]

            self.assertEqual(len(entities), 1)
            self.assertIsInstance(entities[0], entity_type)
            self.assertIs(
                entities[0].coordinator,
                self.coordinator,
            )


class TestTranslations(unittest.TestCase):

    def test_translation_consistency(self):
        base = (
            Path(__file__).resolve().parents[1]
            / "custom_components"
            / "nordic_season_smartlight"
        )

        def load(name):
            return json.loads(
                (base / name).read_text(encoding="utf-8")
            )

        def keys(data, prefix=()):
            result = set()

            for key, value in data.items():
                current = prefix + (key,)

                if isinstance(value, dict):
                    result.update(keys(value, current))
                else:
                    self.assertIsInstance(value, str)
                    self.assertTrue(value.strip())
                    result.add(current)

            return result

        strings = load("strings.json")
        en = load("translations/en.json")
        nb = load("translations/nb.json")

        self.assertEqual(strings, en)
        self.assertEqual(keys(en), keys(nb))

        self.assertEqual(
            nb["entity"]["number"]["speed"]["name"],
            "Hastighet",
        )

        self.assertEqual(
            nb["entity"]["button"]
              ["disable_internal_timers"]["name"],
            "Deaktiver interne tidsur",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
