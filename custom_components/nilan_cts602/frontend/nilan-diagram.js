// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Juulsen
/* Overblik, high-performance HMI style (ISA-101): neutral greys, colour only for
 * airstream identity and abnormal states. Landscape is a plant schematic; the
 * portrait layout is a separate, simpler drawing and not a scaled-down plant.
 * Live values are [data-live] text nodes that the card patches in place. */
(function (root) {
  const FONT = 'Roboto, -apple-system, Segoe UI, Arial, sans-serif';

  function escapeText(value) {
    return String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function shown(data, key) {
    const source = data && (data.values || data);
    const text = source ? source[key] : '';
    if (text == null || text === '') return '—';
    return String(text);
  }

  function fontSize(text, width, preferred) {
    const len = Math.max(1, Array.from(text).length);
    const size = (width - 8) / (len * 0.56);
    return Math.max(8, Math.min(preferred, Math.round(size * 10) / 10));
  }

  function number(text) {
    const match = String(text).replace(',', '.').match(/-?\d+(\.\d+)?/);
    return match ? Number(match[0]) : null;
  }

  function alarmState(key, text) {
    if (key === 'alarm_count') return number(text) > 0 ? 'alarm' : '';
    if (key === 'fmt:filter_warn') return text !== 'OK' && text !== '—' ? 'alarm' : '';
    return '';
  }

  /* Share of the full scale, 0..1. Filter life is days left of the whole interval. */
  function ratio(key, text, since) {
    const value = number(text);
    if (value == null) return 0;
    let full = 100;
    if (key === 'filter_days_left') full = value + (number(since) || 0) || 1;
    return Math.max(0, Math.min(1, value / full));
  }

  /* Called by the card after every in-place text update. */
  function fit(node) {
    if (!node || node.getAttribute == null) return;
    const width = Number(node.getAttribute('data-max'));
    if (!width) return;
    const text = node.textContent || '';
    node.setAttribute('font-size', String(fontSize(text, width, Number(node.getAttribute('data-size')) || 12)));
    const key = node.getAttribute('data-live');
    if (key === 'alarm_count' || key === 'fmt:filter_warn') {
      node.parentNode?.setAttribute?.('data-state', alarmState(key, text));
    }
    const svg = node.ownerSVGElement;
    const meter = svg?.querySelector?.(`[data-meter="${key}"]`);
    if (meter) {
      const since = svg.querySelector('[data-live="filter_days_since"]')?.textContent;
      const length = Number(meter.getAttribute('data-length'));
      const filled = (ratio(key, text, since) * length).toFixed(1);
      if (meter.getAttribute('data-ring')) meter.setAttribute('stroke-dasharray', `${filled} ${length}`);
      else meter.setAttribute('width', filled);
    }
  }

  /* A live text node. `anchor` picks which edge of the slot the text hangs from. */
  function value(data, key, x, y, w, size, anchor = 'middle') {
    const text = shown(data, key);
    const at = anchor === 'start' ? x : anchor === 'end' ? x + w : x + w / 2;
    return `<text class="nilan-value" data-live="${key}" data-sensor="${key}" data-max="${w}" data-size="${size}" x="${at}" y="${y}" text-anchor="${anchor}" dominant-baseline="central" font-size="${fontSize(text, w, size)}">${escapeText(text)}</text>`;
  }

  function label(x, y, text, cls = 'nd-label', anchor = 'start') {
    return `<text x='${x}' y='${y}' class='${cls}' text-anchor='${anchor}'>${text}</text>`;
  }

  function rect(x, y, w, h, cls, rx = 2) {
    return `<rect x='${x}' y='${y}' width='${w}' height='${h}' rx='${rx}' class='${cls}'/>`;
  }

  function line(d, cls) {
    return `<path d='${d}' class='${cls}'/>`;
  }

  function meter(data, key, x, y, w, h = 6) {
    const filled = (ratio(key, shown(data, key), shown(data, 'filter_days_since')) * w).toFixed(1);
    return rect(x, y, w, h, 'nd-track', 1)
      + `<rect x='${x}' y='${y}' width='${filled}' height='${h}' rx='1' class='nd-meter' data-meter="${key}" data-length="${w}"/>`;
  }

  function chevrons(points, direction, cls, r, start = 0) {
    return points.map(([x, y], index) => {
      const dx = direction === 'right' ? r / 2 : -r / 2;
      return `<polyline points='${x - dx},${y - r} ${x + dx},${y} ${x - dx},${y + r}' class='${cls} nilan-flow' style='animation-delay:${((start + index) * 0.18).toFixed(2)}s'/>`;
    }).join('');
  }

  function rotor(part) {
    const blade = 'M 0,-4 C 12,-8 22,-28 7,-30 -2,-18 -1,-8 0,-4 Z';
    const blades = [0, 120, -120].map((angle) => (
      `<path class='nilan-blade' d='${blade}' transform='rotate(${angle})'/>`
    )).join('');
    return `<g class='nilan-rotor' data-part='${part}'><circle r='30' fill='none'/>${blades}<circle r='5.5' class='nilan-hub'/></g>`;
  }

  /* The outer group places the fan; only the inner group spins. */
  function fan(x, y, r, part) {
    return `<circle cx='${x}' cy='${y}' r='${r}' class='nd-equip'/>`
      + `<g transform='translate(${x} ${y}) scale(${Math.round(r / 34 * 100) / 100})'>${rotor(part)}</g>`;
  }

  /* Closed is drawn across the duct; the card rotates it 90 degrees when open. */
  function damper(x, y, half, open) {
    const origin = `${x} ${y}`;
    const transform = open ? ` transform='rotate(90 ${origin})'` : '';
    return `<line x1='${x}' y1='${y - half}' x2='${x}' y2='${y + half}' class='nd-damper' data-nilan-damper='1' data-origin='${origin}' data-open-rotate='90'${transform}/>`
      + `<circle cx='${x}' cy='${y}' r='3.5' class='nd-pivot'/>`;
  }

  /* Filter: frame with pleats. The card adds "alarm" to the class. */
  function filter(x, y, w, h) {
    const n = 8;
    const pleats = Array.from({ length: n + 1 }, (_, i) => `${x + (i % 2 ? w / 4 : -w / 4)},${y - h / 2 + 5 + i * (h - 10) / n}`).join(' ');
    return `<g data-part="filter" class="filter">${rect(x - w / 2, y - h / 2, w, h, 'nd-equip', 1)}<polyline points='${pleats}' class='nd-thin'/></g>`;
  }

  /* EN 12792 style air heater: framed coil with + and, for electric, an energy mark. */
  function heater(name, x, y, size, water) {
    const h = size / 2;
    const mark = water
      ? `<path d='M${x - 4},${y + h} v9 M${x + 4},${y + h} v9' class='nd-strong'/>`
      : `<path d='M${x + h * 0.45},${y + h * 0.05} l${-h * 0.3},${h * 0.4} h${h * 0.2} l${-h * 0.1},${h * 0.4} l${h * 0.4},${-h * 0.5} h${-h * 0.2} z' class='nd-ink'/>`;
    return `<g class="nilan-option" data-nilan-option="${name}">${rect(x - h, y - h, size, size, 'nd-equip', 1)}`
      + `<path d='M${x - h},${y + h} L${x + h},${y - h}' class='nd-thin'/>`
      + `<path d='M${x - h * 0.75},${y - h * 0.45} h${h * 0.6} M${x - h * 0.45},${y - h * 0.75} v${h * 0.6}' class='nd-strong'/>${mark}</g>`;
  }

  function fittedHeaters(plant) {
    // Installation comes only from the plant options. A live state such as
    // "Fra" or "off", or the mere presence of a sensor, is not installation.
    const source = plant && typeof plant === 'object' ? plant : {};
    if (root.NilanPlant && typeof root.NilanPlant.normalize === 'function') {
      return root.NilanPlant.normalize(source);
    }
    const preheater = source.preheater === true;
    const reheater = source.reheater === 'electric' || source.reheater === 'water' ? source.reheater : 'none';
    return { preheater, reheater };
  }

  function wrap(width, height, cls, style, body) {
    return `<svg xmlns='http://www.w3.org/2000/svg' class='${cls}' viewBox='0 0 ${width} ${height}' preserveAspectRatio='xMidYMid meet' width='100%' height='auto' font-family='${FONT}'><style>${style}</style>${body}</svg>`;
  }

  const LIGHT = '--bg:#d6d9dd;--panel:#f3f4f5;--well:#ffffff;--ink:#101418;--ink2:#2f373f;--line:#525a63;--soft:#a5abb2;--out:#14568f;--sup:#7a4300;--ext:#96301c;--exh:#4b3d80;--alarm:#a80019;--alarm-ink:#ffffff';
  const DARK = '--bg:#121417;--panel:#22262b;--well:#31363d;--ink:#f4f6f8;--ink2:#c8cfd6;--line:#9aa3ad;--soft:#515a64;--out:#8cc2f5;--sup:#f5bb66;--ext:#f7a18e;--exh:#c3b6ee;--alarm:#ff7b72;--alarm-ink:#14171a';

  const STYLE = `.nd-a{${LIGHT};--nilan-blade:var(--ink);--nilan-hub:var(--well);--nilan-hub-stroke:var(--ink);font-variant-numeric:tabular-nums}`
    + `:host([data-hmi="dark"]) .nd-a{${DARK}}`
    + '.nd-a .nd-bg{fill:var(--bg)}.nd-a .nd-panel{fill:var(--panel);stroke:var(--soft);stroke-width:1}'
    + '.nd-a .nd-well{fill:var(--well);stroke:var(--soft);stroke-width:1}'
    + '.nd-a .nd-equip{fill:var(--well);stroke:var(--line);stroke-width:2}'
    + '.nd-a .nd-duct{fill:none;stroke:var(--line);stroke-width:10;stroke-linejoin:round}'
    + '.nd-a .nd-core{fill:none;stroke:var(--panel);stroke-width:6;stroke-linejoin:round}'
    + '.nd-a .nd-thin{fill:none;stroke:var(--line);stroke-width:1.5}.nd-a .nd-strong{fill:none;stroke:var(--ink);stroke-width:2}'
    + '.nd-a .nd-lead{fill:none;stroke:var(--line);stroke-width:1.5;stroke-dasharray:3 3}'
    + '.nd-a .nd-ink{fill:var(--ink)}.nd-a .nd-pivot{fill:var(--well);stroke:var(--ink);stroke-width:2}'
    + '.nd-a .nd-damper{stroke:var(--ink);stroke-width:5;stroke-linecap:round}'
    + '.nd-a .nd-label{font-size:14px;font-weight:500;fill:var(--ink2)}'
    + '.nd-a .nd-title{font-size:14px;font-weight:700;fill:var(--ink);letter-spacing:.06em}'
    + '.nd-a .nd-small{font-size:12.5px;font-weight:500;fill:var(--ink2)}'
    + '.nd-a .nilan-value{fill:var(--ink);font-weight:700}'
    + '.nd-a .nd-track{fill:var(--soft)}.nd-a .nd-meter{fill:var(--line)}'
    + ['out', 'sup', 'ext', 'exh'].map((k) => `.nd-a .nd-${k}{fill:var(--${k})}.nd-a .nd-cv-${k}{fill:none;stroke:var(--${k});stroke-width:4;stroke-linecap:round;stroke-linejoin:round}`).join('')
    + '.nd-a [data-state="alarm"] .nd-well{fill:var(--alarm);stroke:var(--alarm)}'
    + '.nd-a [data-state="alarm"] .nilan-value{fill:var(--alarm-ink)}'
    + '.nd-a .filter.alarm .nd-equip{stroke:var(--alarm);stroke-width:4}.nd-a .filter.alarm .nd-thin{stroke:var(--alarm);stroke-width:2.5}';

  /* Value box: coloured identity tick, label on top, value below. */
  function box(data, key, x, y, w, title, air, size = 28) {
    return rect(x, y, w, 68, 'nd-panel')
      + (air ? rect(x, y, 6, 68, `nd-${air}`, 1) : '')
      + label(x + 14, y + 21, title)
      + value(data, key, x + 14, y + 47, w - 22, size, 'start');
  }

  /* Label left, value in a well on the right. The group carries the alarm state. */
  function row(data, key, x, y, w, title, valueW, h = 26, size = 16) {
    return label(x, y + h / 2 + 5, title)
      + `<g data-state="${alarmState(key, shown(data, key))}">${rect(x + w - valueW, y, valueW, h, 'nd-well')}${value(data, key, x + w - valueW, y + h / 2, valueW, size)}</g>`;
  }

  function group(x, y, w, h, title) {
    return rect(x, y, w, h, 'nd-panel') + label(x + 14, y + 24, title, 'nd-title')
      + line(`M${x + 14},${y + 33} H${x + w - 14}`, 'nd-thin');
  }

  function duct(d) {
    return line(d, 'nd-duct') + line(d, 'nd-core');
  }

  function pin(x, y1, y2) {
    return line(`M${x},${y1} V${y2}`, 'nd-lead') + `<circle cx='${x}' cy='${y2}' r='5' class='nd-pivot'/>`;
  }

  function landscape(plant, data) {
    const fitted = fittedHeaters(plant);
    const top = 236;
    const low = 404;
    const o = [rect(0, 0, 1200, 600, 'nd-bg', 6)];

    o.push(rect(12, 10, 1176, 48, 'nd-panel'));
    o.push(label(28, 40, 'ANLÆG · COMFORT 300 LR', 'nd-title'));
    o.push(label(474, 39, 'Display', 'nd-label', 'end'));
    o.push(rect(486, 17, 420, 34, 'nd-well') + value(data, 'fmt:display', 486, 34, 420, 20));
    o.push(label(1172, 39, 'Tryk på en værdi for historik', 'nd-small', 'end'));

    o.push(rect(12, 68, 872, 520, 'nd-panel'));

    // Ducts. Outside air on the left, the home on the right.
    o.push(duct(`M320,${top} V128 H588 V${top}`));
    o.push(duct(`M28,${top} H868`));
    o.push(duct(`M28,${low} H868`));

    // Counterflow plate heat exchanger spanning both ducts.
    o.push("<polygon points='454,184 546,236 546,404 454,456 362,404 362,236' class='nd-equip'/>");
    o.push(line('M362,236 L546,404 M546,236 L362,404', 'nd-thin'));
    o.push(line('M374,292 H398 M374,308 H398 M374,324 H398 M374,340 H398 M510,292 H534 M510,308 H534 M510,324 H534 M510,340 H534', 'nd-thin'));
    o.push(label(454, 480, 'Modstrømsveksler', 'nd-label', 'middle'));

    o.push(chevrons([[60, top], [76, top]], 'right', 'nd-cv-out', 8) + chevrons([[822, top], [838, top]], 'right', 'nd-cv-sup', 8, 2));
    o.push(chevrons([[60, low], [76, low]], 'left', 'nd-cv-exh', 8, 4) + chevrons([[822, low], [838, low]], 'left', 'nd-cv-ext', 8, 6));

    o.push(damper(454, 128, 17, data.bypass === 'open'));
    o.push(label(454, 92, 'Bypass', 'nd-label', 'middle'));
    o.push(rect(492, 79, 88, 28, 'nd-well') + value(data, 'fmt:bypass', 492, 93, 88, 15));

    o.push(filter(266, top, 24, 64) + label(266, top + 52, 'Filter', 'nd-small', 'middle'));
    o.push(filter(668, low, 24, 64) + label(668, low - 40, 'Filter', 'nd-small', 'middle'));
    o.push(fan(236, low, 34, 'extract_fan'));
    o.push(fan(646, top, 34, 'supply_fan'));

    if (fitted.preheater) {
      o.push(heater('forvarmer-el', 196, top, 44, false));
      o.push(label(196, top + 42, 'Forvarmer', 'nd-small', 'middle'));
      o.push(rect(156, top + 50, 80, 28, 'nd-well') + value(data, 'preheater', 156, top + 64, 80, 15));
    }
    if (fitted.reheater === 'electric' || fitted.reheater === 'water') {
      const water = fitted.reheater === 'water';
      o.push(heater(water ? 'eftervarmer-vand' : 'eftervarmer-el', 722, top, 44, water));
      o.push(label(722, top + 46, 'Eftervarmer', 'nd-small', 'middle'));
    }

    o.push(pin(130, 168, top) + pin(786, 168, top) + pin(130, 472, low) + pin(786, 472, low));
    o.push(box(data, 't8_outdoor', 28, 100, 148, 'Udeluft · T8', 'out'));
    o.push(box(data, 't7_supply', 720, 100, 148, 'Indblæsning · T7', 'sup'));
    o.push(box(data, 't4_exhaust', 28, 472, 148, 'Afkast · T4', 'exh'));
    o.push(box(data, 't3_extract', 720, 472, 148, 'Udsugning · T3', 'ext'));

    o.push(box(data, 'supply_fan_speed', 602, 100, 106, 'Indbl.-vent.'));
    o.push(meter(data, 'supply_fan_speed', 602, 174, 106));
    o.push(box(data, 'extract_fan_speed', 188, 472, 130, 'Udsug.-vent.'));
    o.push(meter(data, 'extract_fan_speed', 188, 546, 130));
    o.push(box(data, 'humidity', 600, 472, 108, 'Fugt'));

    o.push(label(28, 88, 'fra det fri →', 'nd-small') + label(868, 88, 'til boligen →', 'nd-small', 'end'));
    o.push(label(28, 570, '← til det fri', 'nd-small') + label(868, 570, '← fra boligen', 'nd-small', 'end'));

    o.push(group(896, 68, 292, 112, 'VARMEGENVINDING'));
    o.push(value(data, 'efficiency', 910, 132, 190, 40, 'start'));
    o.push(label(1174, 138, 'beregnet', 'nd-small', 'end'));
    o.push(meter(data, 'efficiency', 910, 160, 264, 8));

    o.push(group(896, 188, 292, 224, 'DRIFT'));
    [['control_state', 'Driftstilstand'], ['operation_mode', 'Aktuel drift'], ['fan_step', 'Ventilatortrin'],
      ['set_temperature', 'Setpunkt'], ['fmt:season', 'Sommerdrift'], ['alarm_count', 'Alarmer']]
      .forEach(([key, title], i) => o.push(row(data, key, 910, 228 + i * 30, 264, title, 140)));

    o.push(group(896, 420, 292, 168, 'FILTER &amp; SERVICE'));
    o.push(row(data, 'filter_days_left', 910, 460, 264, 'Dage til skift', 100));
    o.push(meter(data, 'filter_days_left', 1074, 488, 100, 5));
    [['filter_days_since', 'Dage siden skift'], ['fmt:filter_warn', 'Filteradvarsel'], ['t0_controller', 'Styreprint T0']]
      .forEach(([key, title], i) => o.push(row(data, key, 910, 497 + i * 30, 264, title, 100)));

    return wrap(1200, 600, 'nd-a', STYLE, o.join(''));
  }

  /* Portrait: two airstreams read left (outside) to right (home), then lists. */
  function portrait(plant, data) {
    const fitted = fittedHeaters(plant);
    const o = [rect(0, 0, 400, 760, 'nd-bg', 6)];

    o.push(rect(8, 8, 384, 42, 'nd-panel') + label(20, 34, 'Display'));
    o.push(rect(84, 13, 300, 32, 'nd-well') + value(data, 'fmt:display', 84, 29, 300, 18));

    o.push(rect(8, 56, 384, 208, 'nd-panel'));
    o.push(label(20, 77, 'UDE', 'nd-title') + label(380, 77, 'BOLIG', 'nd-title', 'end'));
    o.push(duct('M20,152 H380') + duct('M20,188 H380'));
    o.push("<polygon points='200,86 262,120 262,192 200,226 138,192 138,120' class='nd-equip'/>");
    o.push(label(200, 122, 'Genvinding', 'nd-small', 'middle'));
    o.push(value(data, 'efficiency', 144, 153, 112, 32));
    o.push(meter(data, 'efficiency', 160, 180, 80, 6));
    o.push(chevrons([[30, 152]], 'right', 'nd-cv-out', 7) + chevrons([[368, 152]], 'right', 'nd-cv-sup', 7, 1));
    o.push(chevrons([[32, 188]], 'left', 'nd-cv-exh', 7, 2) + chevrons([[370, 188]], 'left', 'nd-cv-ext', 7, 3));

    // Bypass state sits under the exchanger, with its damper symbol.
    o.push(label(132, 249, 'Bypass') + duct('M188,244 H214') + damper(201, 244, 10, data.bypass === 'open'));
    o.push(rect(220, 231, 62, 26, 'nd-well') + value(data, 'fmt:bypass', 220, 244, 62, 15));

    o.push(rect(20, 90, 5, 46, 'nd-out', 1) + label(32, 100, 'Udeluft') + value(data, 't8_outdoor', 32, 119, 104, 27, 'start'));
    o.push(rect(375, 90, 5, 46, 'nd-sup', 1) + label(368, 100, 'Indblæsning', 'nd-label', 'end') + value(data, 't7_supply', 264, 124, 104, 27, 'end'));
    o.push(rect(20, 206, 5, 46, 'nd-exh', 1) + value(data, 't4_exhaust', 32, 218, 104, 27, 'start') + label(32, 248, 'Afkast'));
    o.push(rect(375, 206, 5, 46, 'nd-ext', 1) + value(data, 't3_extract', 264, 218, 104, 27, 'end') + label(368, 248, 'Udsugning', 'nd-label', 'end'));

    if (fitted.preheater) {
      o.push(heater('forvarmer-el', 118, 152, 22, false));
      o.push(label(34, 175, 'Forvarmer', 'nd-small') + value(data, 'preheater', 100, 171, 36, 13, 'start'));
    }
    if (fitted.reheater === 'electric' || fitted.reheater === 'water') {
      const water = fitted.reheater === 'water';
      o.push(heater(water ? 'eftervarmer-vand' : 'eftervarmer-el', 282, 152, 22, water));
      o.push(label(366, 175, 'Eftervarmer', 'nd-small', 'end'));
    }

    [[8, 'Indblæsning', 'supply_fan_speed', 'supply_fan'], [204, 'Udsugning', 'extract_fan_speed', 'extract_fan']]
      .forEach(([x, title, key, part]) => {
        o.push(rect(x, 270, 188, 70, 'nd-panel') + fan(x + 34, 305, 23, part));
        o.push(label(x + 68, 290, title) + value(data, key, x + 68, 311, 112, 24, 'start'));
        o.push(meter(data, key, x + 68, 327, 108, 5));
      });

    o.push(group(8, 346, 384, 254, 'DRIFT'));
    [['control_state', 'Driftstilstand'], ['operation_mode', 'Aktuel drift'], ['fan_step', 'Ventilatortrin'],
      ['set_temperature', 'Setpunkt'], ['humidity', 'Fugt'], ['fmt:season', 'Sommerdrift'], ['alarm_count', 'Alarmer']]
      .forEach(([key, title], i) => o.push(row(data, key, 22, 385 + i * 30, 356, title, 180, 27, 17)));

    o.push(group(8, 606, 384, 148, 'FILTER &amp; SERVICE'));
    o.push(label(22, 660, 'Dage til skift'));
    o.push(value(data, 'filter_days_left', 22, 690, 130, 32, 'start'));
    o.push(meter(data, 'filter_days_left', 22, 712, 136, 7));
    o.push(label(22, 741, 'Siden skift') + value(data, 'filter_days_since', 104, 736, 56, 15, 'start'));
    [['fmt:filter_warn', 'Advarsel'], ['t0_controller', 'Styreprint T0']]
      .forEach(([key, title], i) => o.push(row(data, key, 182, 660 + i * 40, 196, title, 86, 29, 16)));

    return wrap(400, 760, 'nd-a', STYLE, o.join(''));
  }

  function markup(plant, state) {
    const data = state || {};
    return data.compact ? portrait(plant, data) : landscape(plant, data);
  }

  const kit = {
    shown, value, label, rect, line, meter, chevrons, fan, damper, filter, heater, fittedHeaters, wrap, alarmState,
  };

  root.NilanDiagram = { markup, fit, kit };
})(typeof globalThis === 'undefined' ? window : globalThis);
