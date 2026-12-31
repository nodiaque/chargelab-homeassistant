"""ChargeLab (unofficial). The charger keeps its own OCPP link; this only uses the cloud API."""
from datetime import timedelta
import logging
from time import monotonic

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuthError, ChargeLab, ChargeLabError

PLATFORMS = ["button", "number", "sensor", "switch", "time"]
_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    def save_token(token):
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, "refresh_token": token})

    api = ChargeLab(async_get_clientsession(hass), entry.data["client_id"],
                    entry.data["refresh_token"], save_token)

    cache = {"history": None, "complete": False, "at": 0.0}

    async def update():
        try:
            charger = await api.charger(entry.data["charger"])
            session = await api.open_session(charger["chargerId"])
        except AuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ChargeLabError as err:
            raise UpdateFailed(str(err)) from err
        port_id = (charger.get("ports") or [{}])[0].get("portId", "1")
        try:
            schedule = await api.schedule(charger["chargerId"], port_id)
        except ChargeLabError as err:
            _LOGGER.warning("Could not read the schedule: %s", err)
            schedule = None
        if monotonic() - cache["at"] > 900 or cache["history"] is None:
            try:
                cache["history"], cache["complete"] = await api.history()
                cache["at"] = monotonic()
            except ChargeLabError as err:
                _LOGGER.warning("Could not read the session history: %s", err)
        try:
            blocked = await api.power_blocked(charger["chargerId"], port_id)
        except ChargeLabError as err:
            _LOGGER.warning("Could not read the power block: %s", err)
            blocked = None
        return {"blocked": blocked, "history": cache["history"], "complete": cache["complete"],
                "charger": charger, "session": session,
                "schedule": schedule, "port_id": port_id}

    coordinator = DataUpdateCoordinator(
        hass, _LOGGER, config_entry=entry, name="chargelab",
        update_method=update, update_interval=timedelta(seconds=30))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = (api, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def set_schedule(call):
        loaded = [e for e in hass.config_entries.async_entries("chargelab")
                  if e.state is ConfigEntryState.LOADED]
        if not loaded:
            raise HomeAssistantError("ChargeLab is not loaded")
        for item in loaded:
            client, coord = item.runtime_data
            try:
                await client.update_schedule(
                    coord.data["charger"]["chargerId"], coord.data["port_id"],
                    call.data["day_type"].upper(), call.data.get("start"),
                    call.data.get("end"), call.data.get("active"))
            except ChargeLabError as err:
                raise HomeAssistantError(str(err)) from err
            await coord.async_request_refresh()

    hass.services.async_register("chargelab", "set_schedule", set_schedule, vol.Schema({
        vol.Required("day_type"): vol.In(["weekday", "weekend"]),
        vol.Optional("start"): cv.time,
        vol.Optional("end"): cv.time,
        vol.Optional("active"): cv.boolean}))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
