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
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .controller import CaveController


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    controller: CaveController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            CaveTemperatureHistorySensor(controller, entry),
            CaveHumidityHistorySensor(controller, entry),
            CaveCycleStatusSensor(controller, entry),
            CaveActiveItemsSensor(controller, entry),
        ]
    )


class _BaseCaveSensor(SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, controller: CaveController, entry: ConfigEntry) -> None:
        self._controller = controller
        self._entry = entry

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, self._controller.signal_update, self._handle_update
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()


class CaveTemperatureHistorySensor(_BaseCaveSensor):
    """Capteur de température dédié aux statistiques long terme HA."""

    _attr_name = "Température Cave (Historique)"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, controller: CaveController, entry: ConfigEntry) -> None:
        super().__init__(controller, entry)
        self._attr_unique_id = f"{entry.entry_id}_temp_history"

    @property
    def native_value(self) -> float | None:
        return self._controller.current_temp

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "temp_avg_24h": self._controller.stats_24h.get("temp_avg_24h"),
            "temp_min_24h": self._controller.stats_24h.get("temp_min_24h"),
            "temp_max_24h": self._controller.stats_24h.get("temp_max_24h"),
        }


class CaveHumidityHistorySensor(_BaseCaveSensor):
    """Capteur d'hygrométrie dédié aux statistiques long terme HA."""

    _attr_name = "Hygrométrie Cave (Historique)"
    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, controller: CaveController, entry: ConfigEntry) -> None:
        super().__init__(controller, entry)
        self._attr_unique_id = f"{entry.entry_id}_hum_history"

    @property
    def native_value(self) -> float | None:
        return self._controller.current_hum

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "hum_avg_24h": self._controller.stats_24h.get("hum_avg_24h"),
            "hum_min_24h": self._controller.stats_24h.get("hum_min_24h"),
            "hum_max_24h": self._controller.stats_24h.get("hum_max_24h"),
        }


class CaveCycleStatusSensor(_BaseCaveSensor):
    """Indique le cycle de régulation en cours."""

    _attr_name = "Cycle en cours"
    _attr_icon = "mdi:hvac"

    def __init__(self, controller: CaveController, entry: ConfigEntry) -> None:
        super().__init__(controller, entry)
        self._attr_unique_id = f"{entry.entry_id}_cycle_status"

    @property
    def native_value(self) -> str:
        return self._controller.active_cycle


class CaveActiveItemsSensor(_BaseCaveSensor):
    """Nombre de pièces actuellement en séchage + détails complets en attributs."""

    _attr_name = "Pièces en séchage"
    _attr_icon = "mdi:food-steak"
    _attr_native_unit_of_measurement = "pièces"

    def __init__(self, controller: CaveController, entry: ConfigEntry) -> None:
        super().__init__(controller, entry)
        self._attr_unique_id = f"{entry.entry_id}_active_items"

    @property
    def native_value(self) -> int:
        return len(self._controller.items_cache)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"items": self._controller.items_cache}

