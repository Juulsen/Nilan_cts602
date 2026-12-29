// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Juulsen
/* Overblik: the unit as a cabinet with four airstreams and large value cards.
 * The portrait layout is a separate, simpler drawing and not a scaled-down plant.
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

  const LIGHT = '--bg:#e4e9f0;--card:#ffffff;--well:#eef2f7;--ink:#0b1622;--ink2:#3d4b5c;--edge:#c3ccd8;--metal1:#f9fbfd;--metal2:#cdd6e1;--out:#0b63b6;--sup:#9a4d00;--ext:#b3321f;--exh:#57419e;--good:#0d6b4f;--alarm:#b0001c;--alarm-ink:#ffffff;--shadow:#1b2b4033';
  const DARK = '--bg:#0b1119;--card:#172230;--well:#223043;--ink:#f5f8fc;--ink2:#b8c6d8;--edge:#35475e;--metal1:#2a3a4f;--metal2:#1a2635;--out:#6db8ff;--sup:#ffb454;--ext:#ff8f7a;--exh:#b9a5ff;--good:#4fd6a8;--alarm:#ff7b72;--alarm-ink:#0b1119;--shadow:#00000088';

  const STYLE = `.nd{${LIGHT};--nilan-blade:var(--ink);--nilan-hub:var(--card);--nilan-hub-stroke:var(--ink);font-variant-numeric:tabular-nums}`
    + `:host([data-hmi="dark"]) .nd{${DARK}}`
    + '.nd .nd-flag{fill:none}.nd [data-state="alarm"] .nd-flag{fill:var(--alarm)}'
    + '.nd .nd-bg{fill:var(--bg)}.nd .nd-card{fill:var(--card);filter:drop-shadow(0 2px 5px var(--shadow))}'
    + '.nd .nd-well{fill:var(--well)}.nd .nd-case{fill:url(#bMetal);stroke:var(--edge);stroke-width:1.5;filter:drop-shadow(0 6px 12px var(--shadow))}'
    + '.nd .nd-core-box{fill:var(--card);stroke:var(--edge);stroke-width:2;filter:drop-shadow(0 3px 6px var(--shadow))}'
    + '.nd .nd-equip{fill:var(--card);stroke:var(--ink2);stroke-width:2}'
    + '.nd .nd-thin{fill:none;stroke:var(--ink2);stroke-width:1.5}.nd .nd-strong{fill:none;stroke:var(--ink);stroke-width:2}'
    + '.nd .nd-ink{fill:var(--ink)}.nd .nd-pivot{fill:var(--card);stroke:var(--ink);stroke-width:2}'
    + '.nd .nd-damper{stroke:var(--ink);stroke-width:6;stroke-linecap:round}'
    + '.nd .nd-label{font-size:14px;font-weight:500;fill:var(--ink2)}'
    + '.nd .nd-title{font-size:16px;font-weight:700;fill:var(--ink)}'
    + '.nd .nd-small{font-size:12.5px;font-weight:500;fill:var(--ink2)}'
    + '.nd .nilan-value{fill:var(--ink);font-weight:700}'
    + '.nd .nd-track{fill:var(--well)}.nd .nd-meter{fill:var(--good)}'
    + '.nd .nd-ring{fill:none;stroke:var(--good);stroke-width:11;stroke-linecap:round}.nd .nd-ring-bg{fill:var(--card);stroke:var(--well);stroke-width:11}'
    + '.nd .nd-flow{fill:none;stroke:var(--card);stroke-width:4;stroke-linecap:round;stroke-linejoin:round}'
    + ['out', 'sup', 'ext', 'exh'].map((k) => `.nd .nd-${k}{fill:var(--${k})}`).join('')
    + '.nd [data-state="alarm"] .nd-card{fill:var(--alarm)}'
    + '.nd [data-state="alarm"] .nilan-value,.nd [data-state="alarm"] text{fill:var(--alarm-ink)}'
    + '.nd .filter.alarm .nd-equip{stroke:var(--alarm);stroke-width:4}.nd .filter.alarm .nd-thin{stroke:var(--alarm)}';

  function ribbon(d, stroke, width) {
    return `<path d='${d}' fill='none' stroke='${stroke}' stroke-width='${width}' stroke-linecap='round' stroke-linejoin='round'/>`;
  }

  function gradient(id, from, to, x1, x2) {
    return `<linearGradient id='${id}' gradientUnits='userSpaceOnUse' x1='${x1}' y1='0' x2='${x2}' y2='0'>`
      + `<stop offset='0' style='stop-color:var(--${from})'/><stop offset='1' style='stop-color:var(--${to})'/></linearGradient>`;
  }

  function ring(data, cx, cy, r) {
    const length = Math.round(2 * Math.PI * r * 10) / 10;
    const part = Math.max(0, Math.min(1, (parseFloat(shown(data, 'efficiency').replace(',', '.')) || 0) / 100));
    return `<circle cx='${cx}' cy='${cy}' r='${r}' class='nd-ring-bg'/>`
      + `<circle cx='${cx}' cy='${cy}' r='${r}' class='nd-ring' transform='rotate(-90 ${cx} ${cy})' stroke-dasharray='${(part * length).toFixed(1)} ${length}' data-meter="efficiency" data-ring="1" data-length="${length}"/>`;
  }

  function tile(data, key, x, y, w, h, title) {
    const state = alarmState(key, shown(data, key));
    return `<g data-state="${state}">${rect(x, y, w, h, 'nd-card', 12)}${label(x + 14, y + 23, title)}${value(data, key, x + 14, y + h - 22, w - 24, 24, 'start')}</g>`;
  }

  function listRow(data, key, x, y, w, title, valueW) {
    const state = alarmState(key, shown(data, key));
    return `<g data-state="${state}">${rect(x + w - valueW, y - 12, valueW + 4, 24, 'nd-flag', 6)}`
      + `${value(data, key, x + w - valueW, y, valueW, 17, 'end')}</g>${label(x, y + 5, title)}`;
  }

  function temperature(data, key, x, y, w, h, title, sub, air, size) {
    return rect(x, y, w, h, 'nd-card', 14)
      + rect(x + 14, y + 12, 34, 5, `nd-${air}`, 2.5)
      + label(x + 14, y + 40, title, 'nd-title')
      + (sub ? label(x + w - 14, y + 20, sub, 'nd-small', 'end') : '')
      + value(data, key, x + 14, y + h - (size > 30 ? 34 : 24), w - 24, size, 'start');
  }

  function landscape(plant, data) {
    const fitted = fittedHeaters(plant);
    const o = [`<defs><linearGradient id='bMetal' x1='0' y1='0' x2='0' y2='1'><stop offset='0' style='stop-color:var(--metal1)'/><stop offset='1' style='stop-color:var(--metal2)'/></linearGradient>${gradient('bOut', 'out', 'sup', 430, 770)}${gradient('bExt', 'exh', 'ext', 430, 770)}</defs>`];
    o.push(rect(0, 0, 1200, 600, 'nd-bg', 16));

    o.push(rect(16, 12, 1168, 52, 'nd-card', 14));
    o.push(label(34, 44, 'Nilan Comfort 300 LR', 'nd-title'));
    o.push(label(400, 44, 'Display', 'nd-label', 'end') + rect(414, 20, 440, 36, 'nd-well', 10) + value(data, 'fmt:display', 414, 38, 440, 22));
    o.push(label(1166, 43, 'Tryk på en værdi for historik', 'nd-small', 'end'));

    o.push(rect(258, 76, 684, 352, 'nd-case', 26));

    // Bypass runs under the exchanger, behind the exhaust stream.
    o.push(ribbon('M420,152 V402 H780 V348', 'var(--out)', 14));
    o.push("<polygon points='520,100 680,100 770,170 770,330 680,400 520,400 430,330 430,170' class='nd-core-box'/>");
    o.push(ribbon('M236,152 H430', 'var(--out)', 30) + ribbon('M770,348 H964', 'var(--sup)', 30));
    o.push(ribbon('M770,152 H964', 'var(--ext)', 30) + ribbon('M236,348 H430', 'var(--exh)', 30));
    o.push(ribbon('M430,152 H470 L730,348 H770', 'url(#bOut)', 18));
    o.push(ribbon('M770,152 H730 L470,348 H430', 'url(#bExt)', 18));

    o.push(chevrons([[250, 152], [265, 152]], 'right', 'nd-flow', 7));
    o.push(chevrons([[935, 152], [950, 152]], 'left', 'nd-flow', 7, 2));
    o.push(chevrons([[250, 348], [265, 348]], 'left', 'nd-flow', 7, 4));
    o.push(chevrons([[935, 348], [950, 348]], 'right', 'nd-flow', 7, 6));

    o.push(ring(data, 600, 250, 62));
    o.push(value(data, 'efficiency', 548, 240, 104, 30));
    o.push(label(600, 280, 'genvinding', 'nd-small', 'middle'));
    o.push(label(600, 126, 'Modstrømsveksler', 'nd-title', 'middle'));

    o.push(filter(378, 152, 22, 56) + label(378, 110, 'Filter', 'nd-small', 'middle'));
    o.push(filter(822, 152, 22, 56) + label(822, 110, 'Filter', 'nd-small', 'middle'));
    o.push(fan(340, 348, 34, 'extract_fan'));
    o.push(fan(838, 348, 34, 'supply_fan'));
    [[340, 'extract_fan_speed', 'Udsugningsventilator'], [838, 'supply_fan_speed', 'Indblæsningsventilator']]
      .forEach(([cx, key, title]) => {
        o.push(rect(cx - 74, 242, 148, 62, 'nd-card', 12) + label(cx, 262, title, 'nd-small', 'middle'));
        o.push(value(data, key, cx - 66, 285, 132, 24));
      });
    o.push(damper(600, 402, 15, data.bypass === 'open'));
    o.push(label(580, 424, 'Bypass', 'nd-label', 'end') + value(data, 'fmt:bypass', 622, 419, 90, 15, 'start'));

    if (fitted.preheater) {
      o.push(heater('forvarmer-el', 296, 152, 40, false));
      o.push(rect(272, 184, 104, 46, 'nd-card', 10) + label(324, 201, 'Forvarmer', 'nd-small', 'middle'));
      o.push(value(data, 'preheater', 278, 217, 92, 16));
    }
    if (fitted.reheater === 'electric' || fitted.reheater === 'water') {
      const water = fitted.reheater === 'water';
      o.push(heater(water ? 'eftervarmer-vand' : 'eftervarmer-el', 904, 348, 40, water));
      o.push(label(900, 392, 'Eftervarmer', 'nd-small', 'middle'));
    }

    o.push(temperature(data, 't8_outdoor', 16, 84, 210, 136, 'Udeluft', 'T8 · fra det fri', 'out', 48));
    o.push(temperature(data, 't4_exhaust', 16, 284, 210, 136, 'Afkast', 'T4 · til det fri', 'exh', 48));
    o.push(temperature(data, 't3_extract', 974, 84, 210, 136, 'Udsugning', 'T3 · fra boligen', 'ext', 48));
    o.push(temperature(data, 't7_supply', 974, 284, 210, 136, 'Indblæsning', 'T7 · til boligen', 'sup', 48));

    [[['control_state', 'Driftstilstand'], ['operation_mode', 'Aktuel drift'], ['fan_step', 'Ventilatortrin'],
      ['set_temperature', 'Setpunkt'], ['humidity', 'Fugt'], ['fmt:season', 'Sommerdrift']],
    [['alarm_count', 'Alarmer'], ['fmt:filter_warn', 'Filteradvarsel'], ['filter_days_left', 'Dage til filterskift'],
      ['filter_days_since', 'Dage siden skift'], ['fmt:bypass', 'Bypass'], ['t0_controller', 'Styreprint T0']]]
      .forEach((items, r) => items.forEach(([key, title], i) => o.push(tile(data, key, 16 + i * 196, 440 + r * 76, 188, 68, title))));
    o.push(meter(data, 'filter_days_left', 494, 576, 80, 6));

    return wrap(1200, 600, 'nd', STYLE, o.join(''));
  }

  function portrait(plant, data) {
    const fitted = fittedHeaters(plant);
    const o = [rect(0, 0, 400, 760, 'nd-bg', 16)];

    o.push(rect(10, 8, 380, 44, 'nd-card', 14) + label(24, 35, 'Display'));
    o.push(value(data, 'fmt:display', 96, 30, 278, 19, 'end'));

    o.push(temperature(data, 't8_outdoor', 10, 60, 186, 92, 'Udeluft', fitted.preheater ? 'Forvarmer' : '', 'out', 30));
    o.push(temperature(data, 't7_supply', 204, 60, 186, 92, 'Indblæsning', fitted.reheater !== 'none' ? 'Eftervarmer' : '', 'sup', 30));
    o.push(temperature(data, 't4_exhaust', 10, 248, 186, 92, 'Afkast', '', 'exh', 30));
    o.push(temperature(data, 't3_extract', 204, 248, 186, 92, 'Udsugning', '', 'ext', 30));

    o.push(ring(data, 200, 200, 42));
    o.push(value(data, 'efficiency', 166, 192, 68, 19) + `<text x='200' y='217' class='nd-small' text-anchor='middle' style='font-size:11px'>genvinding</text>`);
    o.push(label(24, 184, 'Bypass') + value(data, 'fmt:bypass', 24, 208, 70, 18, 'start'));
    o.push(damper(126, 199, 13, data.bypass === 'open') + line('M108,186 H144 M108,212 H144', 'nd-thin'));
    o.push(label(376, 184, 'Fugt', 'nd-label', 'end') + value(data, 'humidity', 286, 208, 90, 18, 'end'));

    if (fitted.preheater) {
      o.push(heater('forvarmer-el', 176, 110, 26, false));
      o.push(value(data, 'preheater', 150, 140, 40, 13));
    }
    if (fitted.reheater === 'electric' || fitted.reheater === 'water') {
      const water = fitted.reheater === 'water';
      o.push(heater(water ? 'eftervarmer-vand' : 'eftervarmer-el', 368, 110, 26, water));
    }

    [[10, 'Indblæsning', 'supply_fan_speed', 'supply_fan'], [204, 'Udsugning', 'extract_fan_speed', 'extract_fan']]
      .forEach(([x, title, key, part]) => {
        o.push(rect(x, 346, 186, 66, 'nd-card', 14) + fan(x + 34, 379, 23, part));
        o.push(label(x + 68, 369, title) + value(data, key, x + 68, 393, 110, 24, 'start'));
      });

    o.push(rect(10, 420, 380, 192, 'nd-card', 14) + label(24, 444, 'Drift', 'nd-title'));
    [['control_state', 'Driftstilstand'], ['operation_mode', 'Aktuel drift'], ['fan_step', 'Ventilatortrin'],
      ['set_temperature', 'Setpunkt'], ['fmt:season', 'Sommerdrift'], ['alarm_count', 'Alarmer']]
      .forEach(([key, title], i) => o.push(listRow(data, key, 24, 466 + i * 26, 352, title, 190)));

    o.push(rect(10, 620, 380, 132, 'nd-card', 14) + label(24, 644, 'Filter &amp; service', 'nd-title'));
    [['filter_days_left', 'Dage til filterskift'], ['filter_days_since', 'Dage siden skift'],
      ['fmt:filter_warn', 'Filteradvarsel'], ['t0_controller', 'Styreprint T0']]
      .forEach(([key, title], i) => o.push(listRow(data, key, 24, 668 + i * 23, 352, title, 120)));
    o.push(meter(data, 'filter_days_left', 180, 665, 120, 6));

    return wrap(400, 760, 'nd', STYLE, o.join(''));
  }

  function markup(plant, state) {
    const data = state || {};
    return data.compact ? portrait(plant, data) : landscape(plant, data);
  }

  root.NilanDiagram = { markup, fit };
})(typeof globalThis === 'undefined' ? window : globalThis);
