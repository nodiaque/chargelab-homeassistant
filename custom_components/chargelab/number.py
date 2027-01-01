from homeassistant.components.number import NumberMode, RestoreNumber

from .entity import ChargeLabEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RateNumber(entry.runtime_data[1], entry, "electricity_rate")])


class RateNumber(ChargeLabEntity, RestoreNumber):
    """Your price per kWh. Kept in Home Assistant only, not sent to ChargeLab."""

    _attr_name = "Electricity rate"
    _attr_native_min_value = 0
    _attr_native_max_value = 1000  # Some currencies have small units.
    _attr_native_step = 0.001
    _attr_mode = NumberMode.BOX
    _attr_native_value = 0.11

    @property
    def native_unit_of_measurement(self):
        return f"{self.hass.config.currency}/kWh"

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last and last.native_value is not None:
            self._attr_native_value = last.native_value
        self._publish()

    async def async_set_native_value(self, value):
        self._attr_native_value = value
        self._publish()

    def _publish(self):
        self.coordinator.rate = self._attr_native_value
        self.coordinator.async_update_listeners()
