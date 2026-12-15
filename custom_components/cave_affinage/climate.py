from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_NAME, DEFAULT_NAME, DOMAIN
from .controller import CaveAffinageController


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    controller: CaveAffinageController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([CaveClimateEntity(entry, controller)])


class CaveClimateEntity(ClimateEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT_COOL, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TARGET_HUMIDITY
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_min_temp = 2.0
    _attr_max_temp = 30.0
    _attr_target_temperature_step = 0.5
    _attr_min_humidity = 40
    _attr_max_humidity = 95

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        self._entry = entry
        self._controller = controller
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data.get(CONF_NAME, DEFAULT_NAME),
            manufacturer="Bobby5169",
            model="Cave d'Affinage",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._controller.register_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    @property
    def current_temperature(self) -> float | None:
        return self._controller.current_temp

    @property
    def target_temperature(self) -> float | None:
        return self._controller.target_temp

    @property
    def current_humidity(self) -> float | None:
        return self._controller.current_hum

    @property
    def target_humidity(self) -> float | None:
        return self._controller.target_hum

    @property
    def hvac_mode(self) -> HVACMode:
        return HVACMode.HEAT_COOL if self._controller.enabled else HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction:
        if not self._controller.enabled:
            return HVACAction.OFF
        cycle = self._controller.active_cycle
        if "cooling" in cycle:
            return HVACAction.COOLING
        if "heating" in cycle:
            return HVACAction.HEATING
        if "drying" in cycle:
            return HVACAction.DRYING
        return HVACAction.IDLE

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if ATTR_TEMPERATURE in kwargs:
            self._controller.target_temp = float(kwargs[ATTR_TEMPERATURE])
            await self._controller.async_evaluate_regulation()
            self._controller.notify_listeners()

    async def async_set_humidity(self, humidity: int) -> None:
        self._controller.target_hum = float(humidity)
        await self._controller.async_evaluate_regulation()
        self._controller.notify_listeners()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        self._controller.enabled = hvac_mode != HVACMode.OFF
        await self._controller.async_evaluate_regulation()
        self._controller.notify_listeners()
