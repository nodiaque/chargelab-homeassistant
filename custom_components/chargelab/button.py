from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError

from .api import ChargeLabError
from .entity import ChargeLabEntity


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
        return super().available and self.coordinator.data["blocked"] is not None

    async def async_press(self):
        data = self.coordinator.data
        try:
            # Do what the label says, even if the state changed a moment ago.
            await self.api.set_power_block(
                data["charger"]["chargerId"], data["port_id"], not data["blocked"])
        except ChargeLabError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()
