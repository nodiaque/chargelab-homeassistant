import asyncio

from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError

from .api import ChargeLabError
from .entity import ChargeLabEntity

# Seconds between checks that ChargeLab really applied a pause or resume.
CHECKS = (1, 2, 3, 4)


async def async_setup_entry(hass, entry, async_add_entities):
    api, coordinator = entry.runtime_data
    async_add_entities([PauseResumeButton(api, coordinator, entry)])


class PauseResumeButton(ChargeLabEntity, ButtonEntity):
    """Shows "Charge now" while power is blocked, otherwise "Pause charging"."""

    def __init__(self, api, coordinator, entry):
        super().__init__(coordinator, entry, "charge_now")
        self.api = api

    @property
    def name(self):
        return "Charge now" if self.coordinator.data["blocked"] else "Pause charging"

    @property
    def icon(self):
        return "mdi:play" if self.coordinator.data["blocked"] else "mdi:pause"

    @property
    def available(self):
        data = self.coordinator.data
        if not super().available or data["blocked"] is None:
            return False
        # ChargeLab ignores a pause while no schedule is on. Resuming always works, and
        # must stay possible: ChargeLab can keep reporting an old pause.
        schedule = data["schedule"]
        return data["blocked"] or not schedule or schedule.get("active") is not False

    async def async_press(self):
        data = self.coordinator.data
        charger_id, port_id = data["charger"]["chargerId"], data["port_id"]
        # Do what the label says, even if the state changed a moment ago.
        pause = not data["blocked"]
        try:
            await self.api.set_power_block(charger_id, port_id, pause)
            applied = await self._applied(charger_id, port_id, pause)
        except ChargeLabError as err:
            raise HomeAssistantError(str(err)) from err
        finally:
            await self.coordinator.async_request_refresh()
        if not applied:
            # ChargeLab reports success even when it ignores the request.
            raise HomeAssistantError(
                "ChargeLab did not pause charging. Pausing only works while a charging "
                "schedule is on." if pause else "ChargeLab did not resume charging.")

    async def _applied(self, charger_id, port_id, pause):
        for seconds in CHECKS:
            await asyncio.sleep(seconds)
            if bool(await self.api.power_blocked(charger_id, port_id)) == pause:
                return True
        return False
