"""Download raw ChargeLab data with personal details redacted. Read-only."""
from .api import ChargeLabError

HIDE = ("email", "phone", "address", "street", "city", "postal", "zip", "lat", "lon",
        "name", "user", "driver", "customer", "card", "payment", "token", "tag",
        "serial", "vehicle", "organization", "company", "location", "coordinate")


def redact(value, key=""):
    if key not in ("expectedVoltage", "calculatedAmperage") and key and any(word in key.lower() for word in HIDE):
        return "**redacted**"
    if isinstance(value, dict):
        return {k: redact(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, str) and "@" in value:
        return "**redacted**"
    return value


PRIVATE = ("email", "phone", "address", "street", "city", "postal", "zipcode",
           "latitude", "longitude", "firstname", "lastname", "fullname", "username",
           "question", "answer", "token", "password", "bank", "interac",
           "accountnumber", "cardnumber", "last4", "license", "vin")


def scrub(value, key=""):
    """Narrower than redact(), so that amounts, totals and dates stay visible."""
    low = key.lower().replace("_", "")
    if low == "vin" or any(word in low for word in PRIVATE if word != "vin"):
        return "**redacted**"
    if isinstance(value, dict):
        return {k: scrub(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v, key) for v in value[:5]]
    if isinstance(value, str) and "@" in value:
        return "**redacted**"
    return value


async def explore(api, data):
    """GET-only look at the addresses behind the statistics and reward screens."""
    charger_id = data["charger"]["chargerId"]
    program = data["charger"].get("homeChargingPartnerId")
    paths = ["internal/core/v2/program-memberships",
             f"internal/core/v2/programs/{program}",
             f"internal/core/v2/programs/{program}/rewards-eligibility",
             "internal/core/v2/programs/offered",
             "internal/core/v2/home-charging/",
             "core/v1/users/me/preferences/personalization",
             f"powerman/connectors/{charger_id}/{data['port_id']}"]
    port = data["port_id"]
    for name in ("maxPowerSettingOverrides", "maxPowerSetting"):
        for prefix in ("", "powerman/", "core/v1/"):
            paths.append(f"{prefix}{name}")
        paths += [f"powerman/{name}/{charger_id}/{port}",
                  f"powerman/connectors/{charger_id}/{port}/{name}",
                  f"powerman/schedules/{charger_id}/{port}/{name}"]
    results = {}
    for path in paths:
        try:
            results[path] = scrub(await api._call(
                "GET", path, params={"role": "DRIVER", **(
                    {"deviceId": charger_id, "chargerId": charger_id, "portId": port}
                    if "maxPower" in path else {})}, base=await api._powerman_base(),
                extra={"x-app-id": "CHARGELAB"}))
        except ChargeLabError as err:
            results[path] = "failed: " + ("**redacted**" if "@" in str(err) else str(err))
    return results


async def async_get_config_entry_diagnostics(hass, entry):
    api, coordinator = entry.runtime_data
    try:
        history = await api._call("GET", "sessions")
        recent = (history.get("entities") or [])[:3]
    except ChargeLabError as err:
        recent = f"failed: {type(err).__name__}"
    found = await explore(api, coordinator.data)
    history = coordinator.data["history"] or []
    return {"explore": found,
            "history": {"fetched": len(history), "complete": coordinator.data["complete"]},
            **redact({"charger": coordinator.data["charger"],
            "open_session": coordinator.data["session"],
            "schedule": coordinator.data["schedule"],
            "recent_sessions": recent})}
