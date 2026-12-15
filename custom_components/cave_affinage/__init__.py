from __future__ import annotations

from pathlib import Path
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import CHARCUTERIE_TYPES, DOMAIN, PLATFORMS
from .controller import CaveController
from .database import CaveDatabase

SERVICE_ADD_ITEM = "add_item"
SERVICE_LOG_WEIGHT = "log_weight"
SERVICE_COMPLETE_ITEM = "complete_item"

SCHEMA_ADD_ITEM = vol.Schema(
    {
        vol.Required("name"): cv.string,
        vol.Required("charcuterie_type"): vol.In(CHARCUTERIE_TYPES),
        vol.Required("initial_weight_g"): vol.Coerce(float),
        vol.Required("target_weight_g"): vol.Coerce(float),
        vol.Optional("start_date"): cv.string,
        vol.Optional("notes", default=""): cv.string,
    }
)

SCHEMA_LOG_WEIGHT = vol.Schema(
    {
        vol.Required("item_id"): vol.Coerce(int),
        vol.Required("weight_g"): vol.Coerce(float),
        vol.Optional("notes", default=""): cv.string,
    }
)

SCHEMA_COMPLETE_ITEM = vol.Schema(
    {
        vol.Required("item_id"): vol.Coerce(int),
        vol.Optional("status", default="completed"): vol.In(["completed", "archived"]),
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    db_path = Path(hass.config.path(f"{DOMAIN}_{entry.entry_id}.db"))
    db = CaveDatabase(db_path)
    await hass.async_add_executor_job(db.init_db)

    controller = CaveController(hass, entry, db)
    hass.data[DOMAIN][entry.entry_id] = controller

    await controller.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    _register_services(hass)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    controller: CaveController = hass.data[DOMAIN][entry.entry_id]
    await controller.async_stop()
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_ADD_ITEM):
        return

    def _get_controllers() -> list[CaveController]:
        return list(hass.data.get(DOMAIN, {}).values())

    async def handle_add_item(call: ServiceCall) -> None:
        for ctrl in _get_controllers():
            await hass.async_add_executor_job(
                ctrl.db.add_item,
                call.data["name"],
                call.data["charcuterie_type"],
                call.data["initial_weight_g"],
                call.data["target_weight_g"],
                call.data.get("start_date"),
                call.data.get("notes", ""),
            )
            await ctrl.async_refresh_db_cache()

    async def handle_log_weight(call: ServiceCall) -> None:
        for ctrl in _get_controllers():
            await hass.async_add_executor_job(
                ctrl.db.add_weight_log,
                call.data["item_id"],
                call.data["weight_g"],
                call.data.get("notes", ""),
            )
            await ctrl.async_refresh_db_cache()

    async def handle_complete_item(call: ServiceCall) -> None:
        for ctrl in _get_controllers():
            await hass.async_add_executor_job(
                ctrl.db.set_item_status,
                call.data["item_id"],
                call.data["status"],
            )
            await ctrl.async_refresh_db_cache()

    hass.services.async_register(DOMAIN, SERVICE_ADD_ITEM, handle_add_item, schema=SCHEMA_ADD_ITEM)
    hass.services.async_register(
        DOMAIN, SERVICE_LOG_WEIGHT, handle_log_weight, schema=SCHEMA_LOG_WEIGHT
    )
    hass.services.async_register(
        DOMAIN, SERVICE_COMPLETE_ITEM, handle_complete_item, schema=SCHEMA_COMPLETE_ITEM
    )

