# Changelog

All notable changes to **Nilan CTS602 by Juulsen** are documented in this file.

The project follows [Semantic Versioning](https://semver.org/). During the pre-1.0 development phase, minor releases can add entities and dashboard behaviour while the hardware interface is being verified.

## [0.7.2] - 2027-01-02

- README: removed outdated screenshots; image links are now absolute so they render in the Home Assistant Marketplace. No code changes.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.7.2`. `NILAN_VERSION` matches the manifest.

## [0.7.1] - 2026-12-29

- A register block that fails is kept for two more polls. After three misses in a row the cached words are dropped, and the entities that depend on that block become unavailable. They recover on the next successful read. A write that needs a dropped holding register is refused, so a min/max pair is not checked against a stale neighbour.
- If the slave or the gateway does not answer, the poll stops at that timeout. The remaining blocks are marked failed for this round, and the gateway lock is released instead of retrying every block.
- Cancelling a confirm dialog clears the overlay, so fans, the damper and the drawing update again. A missing or unavailable setting shows `—` and cannot be written.
- Reconfigure with the same host, port and slave no longer aborts as `already_configured`. The unique id is written on the update, and the entry is reloaded once.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.7.1`. `NILAN_VERSION` matches the manifest.

## [0.7.0] - 2026-12-29

- New overview drawing. On a wide card the unit is a cabinet with four coloured airstreams, temperature cards in the corners, a heat-recovery ring and value cards below. Fan rotation, the bypass damper, the flow chevrons, optional heaters, alarm states and tap-for-history still work.
- Below 700 px the card has its own simpler layout instead of a scaled-down drawing: temperature cards, fans, then grouped lists for operation and filter.
- `theme` now defaults to `auto`, which follows the Home Assistant dark mode and switches with it. `light` and `dark` still lock the card. A card that has `theme: light` saved in its configuration stays light until you change it. The card picker used to insert that line.
- Contrast: value and label text in the drawing is at least 7:1 in both modes. The card heading is no longer light on light when `theme: light` is used in a dark Home Assistant. A new alarm on the narrow layout is readable.
- The old artwork SVG files in `frontend/art/` are removed. The drawing is built in `nilan-diagram.js`.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.7.0`. `NILAN_VERSION` matches the manifest.

## [0.6.6] - 2026-12-09

- Syncing the controller clock no longer fails when the unit reads the year back as 2026 after a write of 26. The check compares the two datetimes. Seconds may move forward by the time spent on the wire plus a few seconds, because the seconds register is a running counter. A real mismatch is a Home Assistant error with the written and read-back words, not an unhandled exception.
- The six clock registers are still one FC16. The time is sampled inside the gateway lock, immediately before that write, and rounded to the next whole second. Sampling in the button first froze a timestamp while a poll still held the bus, so the controller kept a second that was about 25 seconds behind the wall clock.
- CO₂ uses `UnitOfRatio.PARTS_PER_MILLION` (`ppm`). Older cores that only have `CONCENTRATION_PARTS_PER_MILLION` get the same value.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.6.6`. The drawings are unchanged. `NILAN_VERSION` matches the manifest.

## [0.6.5] - 2026-12-09

- The controller clock state is checked through a Home Assistant config entry, not by calling `native_value` on its own. Holding 300–305 at 04:59:47 on 9 Dec 2026 with `hass.config.time_zone` Europe/Copenhagen must be stored as `2026-12-09T03:59:47+00:00`.
- `sensor.py` imports `CONCENTRATION_PARTS_PER_MILLION`. Home Assistant 2026.2 removed `UnitOfRatio`, and that import error stopped the sensor platform from loading.
- The controller clock entity exposes `raw_wall_clock` (the register digits, for example `2026-12-09 04:59:47`), `integration_version` and `tz_used`. Setup logs the version and zone at WARNING, once. Diagnostics include the same clock block and redact the host.
- `NILAN_VERSION` is `0.6.5` so it matches the manifest. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.6.5`. The drawings are unchanged.

## [0.6.4] - 2026-12-08

- `controller_time` keeps the controller's wall-clock digits and labels them with `hass.config.time_zone`. On v0.6.3 a reading of 20:39 was stored as `2026-12-08T20:39:03+00:00` while `now()` was `20:38:46+01:00`: the digits were already local time, and UTC had been attached to them. The sensor's `native_value` now does `replace(tzinfo=get_time_zone(hass.config.time_zone))` on those digits, including when the snapshot string is already `+00:00`. Home Assistant then stores `19:39:03+00:00`. The controller clock itself was about 17 seconds ahead of Home Assistant, which is drift, not an hour. Setup logs the loaded version, the zone and the offset once. The first poll logs holding registers 300–305.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.6.4`. The drawings are unchanged. `NILAN_VERSION` matches the manifest so a browser still on `?v=0.6.2` fetches this file.

## [0.6.3] - 2026-12-08

- The controller clock uses the time zone from the Home Assistant configuration (`hass.config.time_zone`), not `dt_util.get_default_time_zone()`. That helper is cached. A call before Home Assistant applies the configured zone keeps returning UTC, while `dt_util.now()` already follows the zone, so a wall clock of 20:12 in Europe/Copenhagen was stored as `20:12:26+00:00`. Home Assistant keeps timestamp states in UTC, so the state is now `19:12:26+00:00` (shown locally as 20:12). The clock-sync button is unchanged.
- T2, T9 and T10 stay unavailable on an exact 0.0 °C reading when |T7 − T8| > 2 K. There is no `unavailable_reason` attribute. Home Assistant does not show attributes while an entity is unavailable, so publishing one did not appear in the UI. The entity stays registered.
- Entity ids for a plant without preheater, reheater or options board use the Home Assistant object id, which is the English name. The unique-id key is different. On protocol 9 the disabled rows end with:
  - `binary_sensor.<device>_preheater_active` (unique key `preheater`)
  - `binary_sensor.<device>_reheater_active` (unique key `reheater`)
  - `binary_sensor.<device>_circulation_pump` (unique key `circulation_pump`)
  - `binary_sensor.<device>_frost_thermostat` (unique key `frost_thermostat`)
  - `sensor.<device>_reheater_capacity` (unique key `reheater_capacity`)
  - `number.<device>_maximum_supply_summer` (unique key `ctrl_supply_max_summer`)
  - `number.<device>_maximum_supply_winter` (unique key `ctrl_supply_max_winter`)
  - `sensor.<device>_user_function_2` (unique key `user_function_2_type`)
  `<device>` is the slug of the device name. They are disabled (`disabled_by: integration`), not deleted.
- The dashboard drawings are unchanged. `NILAN_VERSION` is `0.6.3` so it matches `manifest.json`. The Lovelace resource is `/nilan_cts602-static/nilan-card.js?v=0.6.3`.

## [0.6.2] - 2026-12-08

- Orphaned entity-registry rows are **disabled**, not deleted. When the current plant or protocol no longer creates an entity, setup sets `disabled_by` to `integration` (`RegistryEntryDisabler.INTEGRATION`). Names, areas and history stay. Nothing is removed. A row the integration disabled is enabled again when that entity is back in the keep-set and a plant option or the protocol can hide it. Always-created entities (including T2, T9 and T10, which Home Assistant disables by default when no probe was seen) and rows the user disabled are left alone. Nothing is changed when the protocol version is unknown.
- On protocol 9, a plant with no preheater, no reheater and no options board does not create the keys below. Existing rows for those keys are disabled with `disabled_by: integration`. The unique id is `{config_entry.unique_id or config_entry.entry_id}_{key}`. The integration does not set the entity id; Home Assistant does. The cleanup tests for this plant use `{domain}.loft_nilan_comfort_300lr_{key}`.
  - `preheater` — `binary_sensor`. English name "Preheater active". The key is `preheater`, not `preheater_active`. Test entity id: `binary_sensor.loft_nilan_comfort_300lr_preheater`.
  - `reheater` — `binary_sensor`. English name "Reheater active". The key is `reheater`, not `reheater_active`. Test entity id: `binary_sensor.loft_nilan_comfort_300lr_reheater`.
  - `circulation_pump` — `binary_sensor`. Test entity id: `binary_sensor.loft_nilan_comfort_300lr_circulation_pump`.
  - `frost_thermostat` — `binary_sensor`. Test entity id: `binary_sensor.loft_nilan_comfort_300lr_frost_thermostat`.
  - `reheater_capacity` — `sensor`. Test entity id: `sensor.loft_nilan_comfort_300lr_reheater_capacity`.
  - `ctrl_supply_max_summer` — `number`. Test entity id: `number.loft_nilan_comfort_300lr_ctrl_supply_max_summer`.
  - `ctrl_supply_max_winter` — `number`. Test entity id: `number.loft_nilan_comfort_300lr_ctrl_supply_max_winter`.
  - `user_function_2_type` — `sensor`. Test entity id: `sensor.loft_nilan_comfort_300lr_user_function_2_type`.
- The same plant also disables other options-board and CO₂ rows when they exist: `alarm_relay`, `external_heat`, `user2_input`, `ctrl_user2_function`, `ctrl_user2_start`, `ctrl_user2_step`, `ctrl_user2_temp`, `ctrl_user2_time`, `ctrl_ext_offset`, `ctrl_ext_offset_2`, `co2`, `co2_high_step`, `co2_limit_low`, `co2_limit_high`, `ctrl_co2_high`, `ctrl_co2_low`, `ctrl_co2_step`. Those are disabled the same way, not deleted.
- An optional temperature probe (T2, T9, T10, T15) that reads exactly 0.0 °C is treated as not present during setup. At runtime, T2, T9 and T10 are unavailable on an exact 0.0 °C reading when |T7 − T8| > 2 K. The attribute `unavailable_reason` is `zero_reading_unused_sensor`. The entity stays registered.
- The controller clock is timezone-aware. The controller stores local wall-clock time without an offset, and the snapshot stamps it with the Home Assistant time zone, so a winter reading is `+01:00` and a summer reading is `+02:00`. The clock-sync button is unchanged.
- Bypass on protocol 9 is unchanged. It stays unavailable until the damper motor has pulsed or a restored position is known.
- The dashboard drawings are unchanged. `NILAN_VERSION` in `nilan-card.js` is `0.6.2` so it matches `manifest.json`. The Lovelace resource the integration writes is `/nilan_cts602-static/nilan-card.js?v=0.6.2`.
- `pyserial` is no longer listed in `manifest.json`. Home Assistant already depends on it, and hassfest rejects a custom integration that repeats that requirement.

## [0.6.1] - 2026-10-07

- The fan rotors are drawn on top of the supplied discs and spin about the fan centre. The blades stay visible, and a fan at 0 % does not spin. Hass updates change only the animation duration, so the centre is kept. The drawings in `frontend/art` are unchanged. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.6.1`.

## [0.6.0] - 2026-10-07

- The overview drawing scales to the card width (`width: 100%`, height auto, `preserveAspectRatio` meet), including portrait widths from 320 px to 699 px.
- Overblik uses the locked v2 drawings: udeluft and afkast have swapped, the extract fan sits on the afkast duct, and the exchanger is the octagon "Modstrømsveksler". The SVG files are embedded unchanged. Live values are placed from the boxes in those files. The preheater symbol, its label and its status box follow the new coordinates. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.6.0`.

## [0.5.5] - 2026-10-07

- Overblik draws the preheater and reheater symbols, their labels and their status boxes only when the plant options say that heater is installed. The default is not installed. A sensor that exists, or a register that reads off ("Fra"), does not add a heater. Landscape and portrait use the same rule, including the optional text and frame images. With no heaters fitted, the base drawings stay unchanged. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.5.5`.
- Service & konfiguration keeps an unchecked equipment box off. Saving Udstyr no longer turns a cleared preheater, reheater, CO₂ or option-board flag back on from the previous reheater value. Electric and water reheater still exclude each other.

## [0.5.4] - 2026-10-07

- Overblik uses the supplied ventilation drawings as the base layer, unchanged. Live values sit in the boxes already drawn on those drawings. Landscape (`ventilation-anlaeg`) is used when the card is at least 700 px wide, and portrait (`ventilation-mobil`) below that. The choice follows the card width. Optional preheater and reheater symbols use the plant options and the positions from the drawing notes. Tapping a value opens the Home Assistant more-info dialog. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.5.4`.

## [0.5.3] - 2026-10-07

- fix: dashboard jumps/refreshes while scrolling

## [0.5.2] - 2026-10-04

- The overview follows the edited drawing. The filters form an inverted V over the exchanger. The flow lines, the CTS 602 tag, the exchanger name plate, the filter names and the fan names are gone. The hexagon and its hatch stay. Bypass reads "Bypass", with the state on the line below, and the damper sits under the filter apex. The sensor badges and the fans use the positions from that drawing. A vertical split runs through the housing in the theme split colour. On a wide screen the T15 panel is shorter and the temperature sits beside the label. Fan speed stays above each fan. The fans still spin with the speed. On a narrow screen that speed is 16px.
- Every diagram value uses a theme colour, including the T15 temperature in dark mode.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.5.2`. A Home Assistant restart is required.

## [0.5.1] - 2026-10-04

- Stored plant options migrate from version 1 to version 2 when Home Assistant starts. `async_migrate_entry` is a module-level function, which is the function Home Assistant calls. The config entry version stays 1.2. A version 1 plant gains separate reheater toggles, the option board and the experimental flag. The room entity and the other option keys are kept. Entries that are already 1.2 are left as they are.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.5.1`. A Home Assistant restart is required.

## [0.5.0] - 2026-10-04

- The overview follows the approved principle drawing. Grey ducts and large arrows enter and leave the housing. A horizontal line splits the housing. Two thin G4 filter panels stay inside the upper half: the outdoor filter slants from the hexagon's upper-left down to the left side of the centre line, and the extract filter mirrors it. The bypass name sits above the housing with a short leader to the damper. The exchanger name sits on a plate in the lower half of the hexagon, clear of the crossing. The counterflow exchanger is a cross-hatched hexagon with a CTS 602 tag. Blue outdoor air runs through the hexagon and leaves as orange supply air, and red extract air runs through it and leaves as purple exhaust air. Sensor circles sit on those lines. It is not a rotary wheel.
- `theme` stays `light`, `dark` or `auto`. `auto` follows Home Assistant dark mode. Every fill, stroke and label in the diagram uses those theme colours, including the housing, the four temperature boxes and the efficiency and T15 plaques. Labels sit clear of ducts, filters, fans and the bypass damper. On a narrow screen the drawing fills the card, the status line shortens, the tabs scroll with an edge fade, and the values sit in the grid below.
- Equipment toggles default to off: electric preheater, electric reheater, water reheater (the two reheaters exclude each other), option board and CO₂. Missing parts are not drawn and do not create entities. Plant options migrate to version 2. T0 is the sensor on the controller board. T10 is an external room sensor.
- Settings tabs: Drift & trin, Temperatur & bypass, Fugt & luftkvalitet, Ugeprogram, Filter & alarmer, Service & konfiguration. Each setting has an explanation, the range and the register.
- Writes are allowlisted for protocol 9 and exposed as `number`, `select` and `button` entities so automations can use them. The card writes through those entities. Only an administrator can save from the card. A confirm dialog shows the current value, the new value, the register and the risk. High risk needs an extra checkbox. The coordinator writes FC16 under the existing gateway lock, waits 0.5 s, reads the register back and logs the change. The six unconfirmed registers stay behind Experimental, which is off by default. The room setpoint step is 0.5 °C.
- A successful write is also recorded in the Home Assistant logbook when that integration is installed. Logbook is an after-dependency, not required for the ventilation card itself.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.5.0`. A Home Assistant restart is required.

## [0.4.0] - 2026-10-03

- The overview is an industrial HMI: two straight ducts and a counterflow plate exchanger, with the bypass beside it. The exchanger spans both ducts. It is not a rotary wheel.
- The card defaults to the light HMI. `theme` is `light`, `dark` or `auto` (default `light`). `auto` follows Home Assistant dark mode.
- Heat recovery stays the exhaust-side value `(T3 − T4) / (T3 − T8)`. The plaque shows that percentage, and the bypass state is drawn on the exchanger, so a low summer value is read together with an open bypass.
- 24-hour graphs read `history/history_during_period` with `significant_changes_only: false` and unpack the compressed `{s, lu}` / `{s, lc}` rows. Sensors with a state class fall back to `recorder/statistics_during_period` (5-minute, then hour, mean). The empty-state sentence wraps inside the card and is shown only when the fetch returned no points.
- Still read-only. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.4.0`

## [0.3.0] - 2026-10-03

- The overview is redrawn as a SCADA diagram: thick shaded ducts with elbows and flanges, animated flow in the bore, and a counterflow plate exchanger. The exchanger spans the ducts. The two air paths cross inside it and meet the ducts at the four corners.
- Outdoor air is blue, supply air is orange, extract air is salmon and exhaust air is grey. Round fan housings show percent and step. Filters show the days remaining. Humidity sits on the extract side.
- Bypass is a duct under the exchanger with a damper. The label is åben, lukket, seneste kendte, åbner… or lukker…. An unknown position has no label.
- A status panel under the diagram shows operating state, fan step, setpoint, summer mode, alarms, filter life, bypass, room temperature and T15.
- T15 is input register 215 scaled by 0.01 °C, the same register and scale as the CTS602 protocol and the veista integration. On this unit the panel is in the loft, so about 30 °C is that sensor and not the living room. The card and the entity say so. Preheater, reheater and T10 stay off the diagram unless they are fitted.
- Still read-only. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.3.0`

## [0.2.1] - 2026-10-02

- The options flow can save the equipment step. A change to preheater, reheater, CO₂ or T10 is kept when the room step is saved.
- On protocol 9 the bypass position follows the last finished motor pulse. Holding 102 (H102) opens the damper and holding 103 (H103) closes it. Open stays open until a close pulse finishes, and the other way around.
- The last position is restored after a restart and shown as last known until the next pulse. While the motor runs the card says `Bypass åbner…` or `Bypass lukker…`. The two relays are diagnostic sensors.
- Card type, spacing and motion are tightened. Missing values are left out instead of showing “unavailable”. Fan spin follows fan speed, and reduced motion turns the animation off.
- Still read-only. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.2.1`

## [0.2.0] - 2026-10-02

- Replaced the overview graphic with a P&ID schematic: thin ducts, small flow chevrons, and animated dashes while the fans run.
- Counterflow exchanger with crossing channels. The bypass is a damper on its own duct, drawn open or closed.
- Intake and extract each have a filter symbol. A filter alarm turns them red and shows the days remaining.
- Fan symbols show percent and step. Sensor tags sit on the ducts (`T8 Udeluft`, `T7 Indblæs`, `T3 Udsug`, `T4 Afkast`) and open history when tapped. Outdoor air on this Comfort is T8.
- The house shows the configured room temperature. Heat recovery is a tag on the exchanger. Preheater and reheater symbols appear only when configured.
- Still read-only. Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.2.0`

## [0.1.1] - 2026-10-02

- The counterflow diagram fits a 390px column. The house label stays inside the frame, and arrows show supply air moving into the home and extract air moving out.
- The highest point on each graph is named, for example `Maks Udsug 22,6 °C`, instead of a bare number.
- The card subtitle says `protokol 9` and the Modbus slave id. It no longer says `bus 9`.
- The bypass chip says `Bypass lukket` or `Bypass åben`, the same words as the diagram.
- Dashboard resource: `/nilan_cts602-static/nilan-card.js?v=0.1.1`

## [0.1.0] - 2026-10-02

- First read-only release for a Nilan Comfort 300 LR with a CTS602 controller.
- Config flow for Modbus TCP, RTU over TCP and serial 19200 8E1. Setup reads model type, protocol and software, and accepts only Comfort (type 13).
- Plant options for preheater, reheater, CO₂, T10 and the room-temperature source. Missing hardware is not created as entities.
- Sensors for duct temperatures, humidity, fan speed and step, filter days, alarms, the controller clock, the panel display and both efficiency values.
- Binary sensors for running, summer, alarm, filter, bypass, defrost and user function. Preheater and reheater appear only when configured.
- Exhaust-side heat recovery is calculated from T3, T4 and T8 and hidden when T3−T8 is below 3 K. The controller's own value stays a separate sensor.
- Bypass on protocol 9 is latched from the damper relays so a pulse does not flicker. Protocol 11 and newer can use the position register.
- Requests on a shared gateway are serialized, with a pause between frames, retries and a 30 second default poll. Nothing is written to the controller.
- Dashboard card at `/nilan_cts602-static/nilan-card.js?v=0.1.0` with a counterflow diagram, interactive history, and the tabs Overblik, Alarmer, Filter and Indstillinger.
- Danish and English names. Writes, service mode, relay outputs and factory reset stay unavailable.

## [Unreleased]

- Writing setpoints, fan step and run mode is planned for a later version. It will use function code 16 with count 1, and only after an administrator confirms.
