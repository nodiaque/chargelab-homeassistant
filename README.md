# ChargeLab for Home Assistant (unofficial)

Monitor and control a charging station that stays connected to ChargeLab over OCPP.
Not affiliated with or endorsed by ChargeLab. It uses the same private cloud API as the
phone app, which may change at any time.

## Features
- Start and stop sessions, pause and resume charging ("Charge now")
- Read and change the weekday and weekend charging schedules (`chargelab.set_schedule`)
- Current session, last session, monthly and all-time statistics, estimated cost

## Install
Copy `custom_components/chargelab` into your Home Assistant `config/custom_components`
folder, restart, then add the ChargeLab integration. ChargeLab emails you a sign-in code.

`examples/chargelab_peak_automation.yaml` avoids Hydro-Québec peak events. Adjust the
sensor names to yours. It rewrites both schedules every 5 minutes.

Setting the charger's amperage is not supported.
