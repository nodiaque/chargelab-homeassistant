# ChargeLab for Home Assistant (unofficial)

Monitor and control a home charging station that stays connected to ChargeLab.
Your charger keeps its own OCPP connection to ChargeLab; this integration only talks to the ChargeLab cloud, like the phone app does.

> **AI-written:** this integration and its documentation were written by an AI (Claude). See the [AI declaration](AI-DECLARATION.md).

Not affiliated with or endorsed by ChargeLab. It uses a private API that can change or stop working at any time.

## Use cases
- Pause charging during utility peak events, then resume.
- Change the weekday and weekend charging windows from automations.
- Follow energy use and an estimated cost.

## Supported devices
Chargers on a ChargeLab account that you can control in the ChargeLab app.
Tested with one charger: Autel MaxiCharger AC Elite (50 A). Only the first port of a charger is used.

## Prerequisites
- A ChargeLab account that signs in with an email address (not Apple or Google sign-in).
- Your charger ID, such as `AA-00`.

<!-- ha-marketplace:exclude-start -->
## Installation

### One click
[![Open in Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=nodiaque&repository=chargelab-homeassistant&category=integration)

1. Click the button. If Home Assistant doesn't know the repository yet, it offers to add it.
2. Download **ChargeLab (unofficial)** and restart Home Assistant.

### Marketplace or HACS (custom repository)
1. Add `https://github.com/nodiaque/chargelab-homeassistant` as a custom repository of type *Integration*.
2. Download **ChargeLab (unofficial)** and restart Home Assistant.

### Manual
Copy `custom_components/chargelab` into `config/custom_components` and restart Home Assistant.

To switch from a manual install to one of the options above, download it there and restart. Keep the ChargeLab entry under **Devices & services**, so you don't have to sign in again.
<!-- ha-marketplace:exclude-end -->

The icon shows from Home Assistant 2026.3.

## Configuration
Go to **Settings > Devices & services > Add integration** and choose **ChargeLab (unofficial)**.
ChargeLab emails you a code to enter in the second step.

| Field | Description |
|---|---|
| Email | The email of your ChargeLab account |
| Charger ID | Your charger's ID in ChargeLab |
| Sign-in ID | Leave the default. It is the ChargeLab web app's public client ID |

If the sign-in expires, Home Assistant asks you to sign in again.

## Supported functionality

| Platform | Entity | Description |
|---|---|---|
| Switch | Charging | Starts or stops a session. **After stopping, you must unplug the car to charge again** |
| Button | Pause charging / Charge now | Pauses or resumes power without ending the session. The name shows what pressing it does. Pausing is unavailable while **Schedule** is off, because ChargeLab ignores it then |
| Switch | Schedule | Turns the whole schedule on or off |
| Switch | Weekday schedule, Weekend schedule | Off means charging is allowed all day |
| Time | Weekday start and end, Weekend start and end | The window in which charging is allowed |
| Number | Electricity rate | Your price per kWh in your Home Assistant currency, kept in Home Assistant only (default 0.11) |
| Sensor | Status, Maximum power | Charger information |
| Sensor | Session energy, Current session time, Session start, Started by | Current session |
| Sensor | Energy, plugged-in time, sessions and estimated cost this month | Monthly statistics |
| Sensor | Energy all time, Sessions all time | Totals |
| Sensor | Last session energy | Start, stop, duration and estimated cost are attributes |

## Actions
`chargelab.set_schedule` changes one schedule in a single save. It applies to every ChargeLab charger you have added.

| Field | Required | Description |
|---|---|---|
| `day_type` | yes | `weekday` or `weekend` |
| `start`, `end` | no | Charging window. Left unchanged if omitted |
| `active` | no | `false` allows charging all day |

```yaml
action: chargelab.set_schedule
data:
  day_type: weekday
  start: "20:00"
  end: "15:55"
  active: true
```

The **Schedule** switch must be on for any window to apply.

## Data updates
The integration polls ChargeLab every 30 seconds. Session history is refreshed every 15 minutes.

## Ask before ending a session
An integration can't add a confirmation to its own switch, but a dashboard card can. Add a *Manual* card with your switch's entity ID:

```yaml
type: tile
entity: switch.chargelab_aa_00_charging
tap_action:
  action: toggle
  confirmation:
    text: >-
      Turning this off ends the session. You will have to unplug the car
      to charge again. Continue?
icon_tap_action:
  action: toggle
  confirmation:
    text: >-
      Turning this off ends the session. You will have to unplug the car
      to charge again. Continue?
```

It also asks when you turn the switch on. Automations and the device page don't ask.

## Example
[`examples/chargelab_peak_automation.yaml`](examples/chargelab_peak_automation.yaml) avoids Hydro-Québec peak events.
Change the sensor names to yours. It rewrites both schedules every 5 minutes, so it overrides manual schedule changes.

## Known limitations
- ChargeLab only pauses charging while a charging schedule is on. Resume before you turn the schedule off: otherwise ChargeLab may keep reporting a pause while the car charges. **Charge now** clears that.
- After a session is stopped, unplug the car before charging again.
- The charger's amperage cannot be set, and reward balances are not shown.
- Costs are estimates: energy times your rate, without taxes or tiers.

## Troubleshooting
- **No code received:** check the email address and your spam folder, and that the account does not use Apple or Google sign-in.
- **Totals are unavailable:** the full session history could not be read. Check the log.
- **Reporting a problem:** open an [issue](https://github.com/nodiaque/chargelab-homeassistant/issues) with the log. Diagnostics contain only the charger model, status, schedule, energy figures and the last error type, with no account or charger IDs. Check the log for personal details before you share it.

<!-- ha-marketplace:exclude-start -->
## Removal
Delete the integration under **Settings > Devices & services**, then remove it from the Marketplace or delete `custom_components/chargelab`, and restart.

## License
[MIT](LICENSE)

The ChargeLab icon in `custom_components/chargelab/brand/` belongs to ChargeLab and is not covered by the MIT licence. It is used only to identify the service.
<!-- ha-marketplace:exclude-end -->
