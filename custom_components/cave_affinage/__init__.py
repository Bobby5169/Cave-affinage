from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
import homeassistant.helpers.config_validation as cv

from .const import DOMAIN, PLATFORMS
from .controller import CaveAffinageController
from .database import CaveDatabase

_LOGGER = logging.getLogger(__name__)


def _get_first_controller(hass: HomeAssistant) -> CaveAffinageController:
    controllers: dict[str, CaveAffinageController] = hass.data.get(DOMAIN, {})
    if not controllers:
        raise ValueError("Aucune instance Cave d'Affinage configurée")
    return next(iter(controllers.values()))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})

    db_path = hass.config.path(f"cave_affinage_{entry.entry_id}.db")
    db = CaveDatabase(db_path)
    await hass.async_add_executor_job(db.initialize)

    controller = CaveAffinageController(hass, entry, db)
    hass.data[DOMAIN][entry.entry_id] = controller

    await controller.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    _async_register_services(hass)
    return True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        controller: CaveAffinageController = hass.data[DOMAIN].pop(entry.entry_id)
        await controller.async_stop()
        await hass.async_add_executor_job(controller.db.close)
    return unload_ok


def _async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, "add_item"):
        return

    async def handle_add_item(call: ServiceCall) -> None:
        ctrl = _get_first_controller(hass)
        data: dict[str, Any] = dict(call.data)
        preparation = data.get("preparation") or {
            "method": data.get("prep_method", ""),
            "salt_g": data.get("salt_g", 0.0),
            "spices": data.get("spices", ""),
            "smoked": data.get("smoked", False),
            "smoke_hours": data.get("smoke_hours", 0.0),
            "smoke_wood": data.get("smoke_wood", ""),
            "notes": data.get("prep_notes", ""),
        }
        await ctrl.async_add_item(
            name=data["name"],
            charcuterie_type=data["charcuterie_type"],
            initial_weight_g=float(data["initial_weight_g"]),
            target_weight_g=float(data["target_weight_g"]),
            start_date=data.get("start_date"),
            preparation=preparation,
            notes=data.get("notes", ""),
        )

    async def handle_log_weight(call: ServiceCall) -> None:
        ctrl = _get_first_controller(hass)
        await ctrl.async_log_weight(
            item_id=int(call.data["item_id"]),
            weight_g=float(call.data["weight_g"]),
            notes=str(call.data.get("notes", "")),
        )

    async def handle_complete_item(call: ServiceCall) -> None:
        ctrl = _get_first_controller(hass)
        await ctrl.async_complete_item(
            item_id=int(call.data["item_id"]),
            status=str(call.data.get("status", "completed")),
            rating=float(call.data["rating"]) if "rating" in call.data else None,
            evaluation_notes=str(call.data.get("evaluation_notes", "")),
        )

    async def handle_delete_item(call: ServiceCall) -> None:
        ctrl = _get_first_controller(hass)
        await ctrl.async_delete_item(item_id=int(call.data["item_id"]))

    async def handle_set_hysteresis(call: ServiceCall) -> None:
        ctrl = _get_first_controller(hass)
        await ctrl.async_set_hysteresis(
            temp_hysteresis=call.data.get("temp_hysteresis"),
            hum_hysteresis=call.data.get("hum_hysteresis"),
        )

    hass.services.async_register(
        DOMAIN,
        "add_item",
        handle_add_item,
        schema=vol.Schema(
            {
                vol.Required("name"): cv.string,
                vol.Required("charcuterie_type"): cv.string,
                vol.Required("initial_weight_g"): vol.Coerce(float),
                vol.Required("target_weight_g"): vol.Coerce(float),
                vol.Optional("start_date"): cv.string,
                vol.Optional("preparation"): dict,
                vol.Optional("prep_method"): cv.string,
                vol.Optional("salt_g"): vol.Coerce(float),
                vol.Optional("spices"): cv.string,
                vol.Optional("smoked"): cv.boolean,
                vol.Optional("smoke_hours"): vol.Coerce(float),
                vol.Optional("smoke_wood"): cv.string,
                vol.Optional("prep_notes"): cv.string,
                vol.Optional("notes"): cv.string,
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        "log_weight",
        handle_log_weight,
        schema=vol.Schema(
            {
                vol.Required("item_id"): vol.Coerce(int),
                vol.Required("weight_g"): vol.Coerce(float),
                vol.Optional("notes"): cv.string,
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        "complete_item",
        handle_complete_item,
        schema=vol.Schema(
            {
                vol.Required("item_id"): vol.Coerce(int),
                vol.Optional("status", default="completed"): cv.string,
                vol.Optional("rating"): vol.Coerce(float),
                vol.Optional("evaluation_notes"): cv.string,
            }
        ),
    )

    hass.services.async_register(
        DOMAIN,
        "delete_item",
        handle_delete_item,
        schema=vol.Schema({vol.Required("item_id"): vol.Coerce(int)}),
    )

    hass.services.async_register(
        DOMAIN,
        "set_hysteresis",
        handle_set_hysteresis,
        schema=vol.Schema(
            {
                vol.Optional("temp_hysteresis"): vol.Coerce(float),
                vol.Optional("hum_hysteresis"): vol.Coerce(float),
            }
        ),
    )
