from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)

from .const import (
    CHARCUTERIE_TYPES,
    CLOSE_ACTIONS,
    CONF_COOLER_SWITCH,
    CONF_DEHUMIDIFIER_SWITCH,
    CONF_FAN_SWITCH,
    CONF_HEATER_SWITCH,
    CONF_HUM_HYSTERESIS,
    CONF_HUM_SENSOR,
    CONF_HUMIDIFIER_SWITCH,
    CONF_HISTORY_RETENTION_DAYS,
    CONF_MIN_CYCLE_SECONDS,
    CONF_TARGET_HUM,
    CONF_TARGET_TEMP,
    CONF_TEMP_HYSTERESIS,
    CONF_TEMP_SENSOR,
    DEFAULT_HISTORY_RETENTION_DAYS,
    DEFAULT_HUM_HYSTERESIS,
    DEFAULT_MIN_CYCLE_SECONDS,
    DEFAULT_TARGET_HUM,
    DEFAULT_TARGET_TEMP,
    DEFAULT_TEMP_HYSTERESIS,
    PREP_METHODS,
)
from .database import CaveDatabase

_LOGGER = logging.getLogger(__name__)


class CaveAffinageController:
    """Contrôleur central de la cave (régulation, DB SQLite, état des formulaires UI)."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, db: CaveDatabase) -> None:
        self.hass = hass
        self.entry = entry
        self.db = db

        cfg = {**entry.data, **entry.options}
        self.temp_sensor: str | None = cfg.get(CONF_TEMP_SENSOR)
        self.hum_sensor: str | None = cfg.get(CONF_HUM_SENSOR)

        self.heater_switch: str | None = cfg.get(CONF_HEATER_SWITCH)
        self.cooler_switch: str | None = cfg.get(CONF_COOLER_SWITCH)
        self.humidifier_switch: str | None = cfg.get(CONF_HUMIDIFIER_SWITCH)
        self.dehumidifier_switch: str | None = cfg.get(CONF_DEHUMIDIFIER_SWITCH)
        self.fan_switch: str | None = cfg.get(CONF_FAN_SWITCH)

        self.target_temp: float = float(cfg.get(CONF_TARGET_TEMP, DEFAULT_TARGET_TEMP))
        self.temp_hysteresis: float = float(cfg.get(CONF_TEMP_HYSTERESIS, DEFAULT_TEMP_HYSTERESIS))
        self.target_hum: float = float(cfg.get(CONF_TARGET_HUM, DEFAULT_TARGET_HUM))
        self.hum_hysteresis: float = float(cfg.get(CONF_HUM_HYSTERESIS, DEFAULT_HUM_HYSTERESIS))
        self.min_cycle_seconds: int = int(cfg.get(CONF_MIN_CYCLE_SECONDS, DEFAULT_MIN_CYCLE_SECONDS))
        self.history_retention_days: int = int(
            cfg.get(CONF_HISTORY_RETENTION_DAYS, DEFAULT_HISTORY_RETENTION_DAYS)
        )

        self.enabled: bool = True
        self.current_temp: float | None = None
        self.current_hum: float | None = None
        self.active_cycle: str = "idle"

        self._last_switch_change: dict[str, datetime] = {}
        self._unsubs: list[Callable[[], None]] = []
        self._listeners: list[Callable[[], None]] = []

        self.summary: dict[str, Any] = {
            "active_count": 0,
            "items": [],
            "history_items": [],
            "avg_duration_by_type": {},
        }

        # État interne des entités de saisie Lovelace (100 % autonome sans helpers YAML)
        self.form_state: dict[str, Any] = {
            "new_name": "",
            "new_type": CHARCUTERIE_TYPES[0],
            "new_initial_weight": 500.0,
            "new_target_weight": 325.0,
            "prep_method": PREP_METHODS[0],
            "prep_salt_g": 15.0,
            "prep_spices": "",
            "prep_smoked": False,
            "prep_smoke_hours": 0.0,
            "prep_smoke_wood": "",
            "prep_notes": "",
            "item_id": 1,
            "log_weight": 450.0,
            "log_notes": "",
            "eval_rating": 8.0,
            "eval_notes": "",
            "close_action": CLOSE_ACTIONS[0],
        }

    def register_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    def notify_listeners(self) -> None:
        for listener in list(self._listeners):
            listener()

    async def async_start(self) -> None:
        await self.async_refresh_summary()
        self._read_sensors()

        tracked = [s for s in (self.temp_sensor, self.hum_sensor) if s]
        if tracked:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, tracked, self._async_on_sensor_change
                )
            )

        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._async_periodic_log, timedelta(minutes=5)
            )
        )
        await self.async_evaluate_regulation()

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    @callback
    def _read_sensors(self) -> None:
        if self.temp_sensor:
            st = self.hass.states.get(self.temp_sensor)
            if st and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                try:
                    self.current_temp = float(st.state)
                except ValueError:
                    pass
        if self.hum_sensor:
            st = self.hass.states.get(self.hum_sensor)
            if st and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                try:
                    self.current_hum = float(st.state)
                except ValueError:
                    pass

    @callback
    async def _async_on_sensor_change(self, event: Event) -> None:
        self._read_sensors()
        await self.async_evaluate_regulation()
        self.notify_listeners()

    async def _async_periodic_log(self, _now: datetime) -> None:
        self._read_sensors()
        await self.hass.async_add_executor_job(
            self.db.record_env, self.current_temp, self.current_hum
        )
        await self.hass.async_add_executor_job(
            self.db.purge_env_history, self.history_retention_days
        )
        await self.async_evaluate_regulation()
        self.notify_listeners()

    async def async_refresh_summary(self) -> None:
        self.summary = await self.hass.async_add_executor_job(self.db.get_summary_data)
        self.notify_listeners()

    async def _set_switch(self, entity_id: str | None, turn_on: bool) -> None:
        if not entity_id:
            return
        st = self.hass.states.get(entity_id)
        is_on = st is not None and st.state == STATE_ON
        if is_on == turn_on:
            return

        now = datetime.now()
        last = self._last_switch_change.get(entity_id)
        if last and (now - last).total_seconds() < self.min_cycle_seconds:
            return

        domain = entity_id.split(".", 1)[0]
        service = "turn_on" if turn_on else "turn_off"
        await self.hass.services.async_call(
            domain, service, {"entity_id": entity_id}, blocking=False
        )
        self._last_switch_change[entity_id] = now

    async def async_evaluate_regulation(self) -> None:
        if not self.enabled:
            await self._set_switch(self.heater_switch, False)
            await self._set_switch(self.cooler_switch, False)
            await self._set_switch(self.humidifier_switch, False)
            await self._set_switch(self.dehumidifier_switch, False)
            await self._set_switch(self.fan_switch, False)
            self.active_cycle = "off"
            return

        cycles: list[str] = []

        # Régulation Température
        if self.current_temp is not None:
            if self.current_temp > self.target_temp + self.temp_hysteresis:
                await self._set_switch(self.heater_switch, False)
                await self._set_switch(self.cooler_switch, True)
                cycles.append("cooling")
            elif self.current_temp < self.target_temp - self.temp_hysteresis:
                await self._set_switch(self.cooler_switch, False)
                await self._set_switch(self.heater_switch, True)
                cycles.append("heating")
            else:
                # Dans la bande d'hystérésis : arrêt si cible atteinte
                if self.current_temp <= self.target_temp:
                    await self._set_switch(self.cooler_switch, False)
                if self.current_temp >= self.target_temp:
                    await self._set_switch(self.heater_switch, False)

        # Régulation Hygrométrie
        if self.current_hum is not None:
            if self.current_hum > self.target_hum + self.hum_hysteresis:
                await self._set_switch(self.humidifier_switch, False)
                await self._set_switch(self.dehumidifier_switch, True)
                cycles.append("drying")
            elif self.current_hum < self.target_hum - self.hum_hysteresis:
                await self._set_switch(self.dehumidifier_switch, False)
                await self._set_switch(self.humidifier_switch, True)
                cycles.append("humidifying")
            else:
                if self.current_hum <= self.target_hum:
                    await self._set_switch(self.dehumidifier_switch, False)
                if self.current_hum >= self.target_hum:
                    await self._set_switch(self.humidifier_switch, False)

        # Ventilation active dès qu'un cycle fonctionne
        await self._set_switch(self.fan_switch, len(cycles) > 0)
        self.active_cycle = "+".join(cycles) if cycles else "idle"

    async def async_set_hysteresis(
        self, temp_hysteresis: float | None = None, hum_hysteresis: float | None = None
    ) -> None:
        if temp_hysteresis is not None:
            self.temp_hysteresis = float(temp_hysteresis)
        if hum_hysteresis is not None:
            self.hum_hysteresis = float(hum_hysteresis)
        await self.async_evaluate_regulation()
        self.notify_listeners()

    async def async_add_item(
        self,
        name: str,
        charcuterie_type: str,
        initial_weight_g: float,
        target_weight_g: float,
        start_date: str | None = None,
        preparation: dict[str, Any] | None = None,
        notes: str = "",
    ) -> int:
        item_id = await self.hass.async_add_executor_job(
            self.db.add_item,
            name,
            charcuterie_type,
            initial_weight_g,
            target_weight_g,
            start_date,
            preparation,
            notes,
        )
        await self.async_refresh_summary()
        return item_id

    async def async_log_weight(self, item_id: int, weight_g: float, notes: str = "") -> None:
        await self.hass.async_add_executor_job(self.db.log_weight, item_id, weight_g, notes)
        await self.async_refresh_summary()

    async def async_complete_item(
        self,
        item_id: int,
        status: str = "completed",
        rating: float | None = None,
        evaluation_notes: str = "",
    ) -> None:
        await self.hass.async_add_executor_job(
            self.db.complete_item, item_id, status, rating, evaluation_notes
        )
        await self.async_refresh_summary()

    async def async_delete_item(self, item_id: int) -> None:
        await self.hass.async_add_executor_job(self.db.delete_item, item_id)
        await self.async_refresh_summary()
