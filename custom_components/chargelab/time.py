from datetime import time

from homeassistant.components.time import TimeEntity

from .entity import ScheduleEntity


async def async_setup_entry(hass, entry, async_add_entities):
    api, coordinator = entry.runtime_data
    async_add_entities(
        ScheduleTime(api, coordinator, entry, f"{day.lower()}_{edge}", day,
                     f"{day.title()} {edge}", edge)
        for day in ("WEEKDAY", "WEEKEND") for edge in ("start", "end"))


class ScheduleTime(ScheduleEntity, TimeEntity):
    def __init__(self, api, coordinator, entry, key, day_type, name, edge):
        super().__init__(api, coordinator, entry, key, day_type, name)
        self.edge = edge

    @property
    def native_value(self):
        periods = (self.part or {}).get("periods") or []
        value = periods[0].get(f"{self.edge}Time") if periods else None
        if not value:
            return None
        hour, minute = (int(x) for x in value.split("."))
        return time(hour % 24, minute)

    async def async_set_value(self, value):
        await self.change(**{self.edge: value})
