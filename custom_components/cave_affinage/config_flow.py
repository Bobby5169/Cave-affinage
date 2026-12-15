from __future__ import annotations

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_COOLER_SWITCH,
    CONF_DEHUMIDIFIER_SWITCH,
    CONF_FAN_SWITCH,
    CONF_HEATER_SWITCH,
    CONF_HISTORY_RETENTION_DAYS,
    CONF_HUM_HYSTERESIS,
    CONF_HUM_SENSOR,
    CONF_HUMIDIFIER_SWITCH,
    CONF_MIN_CYCLE_SECONDS,
    CONF_NAME,
    CONF_TARGET_HUM,
    CONF_TARGET_TEMP,
    CONF_TEMP_HYSTERESIS,
    CONF_TEMP_SENSOR,
    DEFAULT_HISTORY_RETENTION_DAYS,
    DEFAULT_HUM_HYSTERESIS,
    DEFAULT_MIN_CYCLE_SECONDS,
    DEFAULT_NAME,
    DEFAULT_TARGET_HUM,
    DEFAULT_TARGET_TEMP,
    DEFAULT_TEMP_HYSTERESIS,
    DOMAIN,
)


def _build_entities_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Required(
                CONF_TEMP_SENSOR, default=defaults.get(CONF_TEMP_SENSOR)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
            ),
            vol.Required(
                CONF_HUM_SENSOR, default=defaults.get(CONF_HUM_SENSOR)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", device_class="humidity")
            ),
            vol.Optional(
                CONF_HEATER_SWITCH, default=defaults.get(CONF_HEATER_SWITCH)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_COOLER_SWITCH, default=defaults.get(CONF_COOLER_SWITCH)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_HUMIDIFIER_SWITCH, default=defaults.get(CONF_HUMIDIFIER_SWITCH)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_DEHUMIDIFIER_SWITCH, default=defaults.get(CONF_DEHUMIDIFIER_SWITCH)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
            vol.Optional(
                CONF_FAN_SWITCH, default=defaults.get(CONF_FAN_SWITCH)
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["switch", "input_boolean"])
            ),
        }
    )


def _build_regulation_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_TARGET_TEMP, default=defaults.get(CONF_TARGET_TEMP, DEFAULT_TARGET_TEMP)
            ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=35.0)),
            vol.Required(
                CONF_TEMP_HYSTERESIS,
                default=defaults.get(CONF_TEMP_HYSTERESIS, DEFAULT_TEMP_HYSTERESIS),
            ): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=5.0)),
            vol.Required(
                CONF_TARGET_HUM, default=defaults.get(CONF_TARGET_HUM, DEFAULT_TARGET_HUM)
            ): vol.All(vol.Coerce(float), vol.Range(min=30.0, max=99.0)),
            vol.Required(
                CONF_HUM_HYSTERESIS,
                default=defaults.get(CONF_HUM_HYSTERESIS, DEFAULT_HUM_HYSTERESIS),
            ): vol.All(vol.Coerce(float), vol.Range(min=0.5, max=15.0)),
            vol.Required(
                CONF_MIN_CYCLE_SECONDS,
                default=defaults.get(CONF_MIN_CYCLE_SECONDS, DEFAULT_MIN_CYCLE_SECONDS),
            ): vol.All(vol.Coerce(int), vol.Range(min=10, max=3600)),
            vol.Required(
                CONF_HISTORY_RETENTION_DAYS,
                default=defaults.get(CONF_HISTORY_RETENTION_DAYS, DEFAULT_HISTORY_RETENTION_DAYS),
            ): vol.All(vol.Coerce(int), vol.Range(min=7, max=1825)),
        }
    )


class CaveAffinageConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Assistant de configuration initiale."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_regulation()

        return self.async_show_form(
            step_id="user", data_schema=_build_entities_schema(self._data)
        )

    async def async_step_regulation(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if user_input is not None:
            self._data.update(user_input)
            return self.async_create_entry(title=self._data[CONF_NAME], data=self._data)

        return self.async_show_form(
            step_id="regulation", data_schema=_build_regulation_schema(self._data)
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> CaveAffinageOptionsFlow:
        return CaveAffinageOptionsFlow(config_entry)


class CaveAffinageOptionsFlow(config_entries.OptionsFlow):
    """Modification des réglages à chaud."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        current = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        schema = vol.Schema(
            {
                **_build_entities_schema(current).schema,
                **_build_regulation_schema(current).schema,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

