from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ChargeLabError


class ChargeLabEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator)
        charger = coordinator.data["charger"]
        self._attr_unique_id = f"{charger['chargerId']}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={("chargelab", charger["chargerId"])},
            name=f"ChargeLab {entry.data['charger']}",
            manufacturer="ChargeLab", model=charger.get("model"))


class ScheduleEntity(ChargeLabEntity):
    """An entity showing part of the schedule. day_type None means the whole schedule."""

    def __init__(self, api, coordinator, entry, key, day_type, name):
        super().__init__(coordinator, entry, key)
        self.api = api
        self.day_type = day_type
        self._attr_name = name

    @property
    def part(self):
        schedule = self.coordinator.data["schedule"]
        if not schedule or self.day_type is None:
            return schedule
        return next((p for p in schedule.get("subSchedules", [])
                     if p["type"] == self.day_type), None)

    @property
    def available(self):
        return super().available and self.part is not None

    async def change(self, **changes):
        data = self.coordinator.data
        try:
            await self.api.update_schedule(
                data["charger"]["chargerId"], data["port_id"], self.day_type, **changes)
        except ChargeLabError as err:
            raise HomeAssistantError(str(err)) from err
        await self.coordinator.async_request_refresh()
