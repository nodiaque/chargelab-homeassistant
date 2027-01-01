# Changelog

## 0.5.1
- Diagnostics now contain only a fixed list of harmless fields and make no requests to ChargeLab. Files from 0.5.0 could contain account identifiers, so don't share those publicly.
- Costs use the currency set in Home Assistant instead of always CAD.
- The electricity rate can go above 2, for currencies with small units.

## 0.5.0
- First public release.
