# e-Switch-Sync

Custom integration for Home Assistant to keep one master switch and multiple slave switches aligned.

## Features

- Sync state from one master entity to multiple slave entities
- Optional verify delay to re-check alignment
- Optional periodic resync interval
- Config flow UI support

## HACS Installation (Custom Repository)

1. Open HACS.
2. Go to `Integrations` -> menu (top-right) -> `Custom repositories`.
3. Add repository URL:
   `https://github.com/edmondoalex/e-Switch-Sync`
4. Category: `Integration`
5. Install `Switch Sync` from HACS and restart Home Assistant.

## Manual Installation

Copy:

`custom_components/switch_sync`

into:

`/config/custom_components/switch_sync`

Then restart Home Assistant.
