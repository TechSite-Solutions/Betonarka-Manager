# Weather calendar — isolated workstream

Branch: feature/weather-calendar; base dispatch commit ff5d9d832fa415c82a578fdb4261559bf6a30edd. Main, gh-pages and the root static planner are not changed. The baseline CI-only commit a53ba7190a58472cb502e5a414d10f06db94415d passed run 47453565478.

## W-01 / initial W-02
- WeekBoard integrates an independent weather button in the center of the day header; the existing day navigation remains a separate button, and the day wrapper retains order drop handling.
- WeatherWidget supports Czech details, an optional date-matched WeatherDay with nullable values, separate day/night conditions, high/low temperatures in Celsius, probability in percent, winds and gusts in km/h, timestamp and stale status. The connected calendar currently supplies no data. No synthetic forecast is displayed as real.
- SVG animations follow prefers-reduced-motion. The weather detail uses the existing modal and supports Escape.
- Browser assertions cover all seven header controls, no overlap with weekday/date at the test viewport, no nested button, unavailable state, modal dismissal and unchanged week view. New-head CI not yet observed.
- At narrow widths and with populated forecasts, layout and animation behavior require additional acceptance tests.

## Remaining
1. W-03/W-05/W-06: choose a licensed provider and server-side configuration with authorized plant membership. Never send actual customer addresses externally without an explicit decision. No keys or coordinates of real plants in the public repository. Bound timeouts, validate forecast payloads and date/timezone, isolate cache per plant/configuration, represent missing and stale values explicitly. Avoid calls outside provider forecast horizon.
2. W-04: hourly forecast including probability and quantity of precipitation, wind and gusts, and night/day. Verify DST and date boundaries.
3. W-07: informational risk hints with configurable thresholds, no equipment or production control; validate thresholds against plant procedures and equipment documentation. Official alerts must be attributed and timestamped.
4. W-08: test scoped access, malformed/partial/no data, provider outage, cache expiry, calendar switching, narrow layouts, accessibility, reduced motion and regression of drag/drop. No production deployment until explicitly approved.

Rollback: discard the isolated branch or revert the weather-specific commits; no migration or persistent data change in W-01.
