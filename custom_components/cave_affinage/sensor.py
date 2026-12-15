from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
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
    async_add_entities(
        [
            CaveTemperatureSensor(entry, controller),
            CaveHumiditySensor(entry, controller),
            CaveCycleSensor(entry, controller),
            CaveItemsSensor(entry, controller),
        ]
    )


class _BaseCaveSensor(SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        self._controller = controller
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


class CaveTemperatureSensor(_BaseCaveSensor):
    _attr_name = "Température cave"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        super().__init__(entry, controller)
        self._attr_unique_id = f"{entry.entry_id}_temperature_cave"

    @property
    def native_value(self) -> float | None:
        return self._controller.current_temp


class CaveHumiditySensor(_BaseCaveSensor):
    _attr_name = "Hygrométrie cave"
    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        super().__init__(entry, controller)
        self._attr_unique_id = f"{entry.entry_id}_hygrometrie_cave"

    @property
    def native_value(self) -> float | None:
        return self._controller.current_hum


class CaveCycleSensor(_BaseCaveSensor):
    _attr_name = "Cycle en cours"
    _attr_icon = "mdi:sync"

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        super().__init__(entry, controller)
        self._attr_unique_id = f"{entry.entry_id}_cycle_en_cours"

    @property
    def native_value(self) -> str:
        return self._controller.active_cycle


class CaveItemsSensor(_BaseCaveSensor):
    _attr_name = "Pièces en séchage"
    _attr_icon = "mdi:food-steak"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: ConfigEntry, controller: CaveAffinageController) -> None:
        super().__init__(entry, controller)
        self._attr_unique_id = f"{entry.entry_id}_pieces_en_sechage"

    @property
    def native_value(self) -> int:
        return int(self._controller.summary.get("active_count", 0))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "items": self._controller.summary.get("items", []),
            "history_items": self._controller.summary.get("history_items", []),
            "avg_duration_by_type": self._controller.summary.get("avg_duration_by_type", {}),
        }
