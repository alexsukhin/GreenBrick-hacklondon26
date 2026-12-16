// Draws the three example houses. Everything here is fixed artwork, so it can be built as a
// string. Text from the API must never be put in here.
//
// Each upgrade is a <g class="part" data-key="…"> holding two pictures: "before" and "after".
// The page switches between them with the class "on".

const C = {
  olive: '#3d4a22', dark: '#2a3618', lime: '#d4ed35', cream: '#f6f0da', stone: '#e6d9b8',
  brick: '#b5573a', brickDark: '#8f3f2a', buff: '#cf9f62', slate: '#59636a', tile: '#97472f', concrete: '#7d5a44',
  render: '#f1e4bd', sky: '#bfdcd3', hill: '#9dbf8f', hillNear: '#7fa66b', grass: '#6d9448', leaf: '#55803d', leafDark: '#416a33',
};

const rect = (x, y, w, h, fill, more = '') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" ${more}/>`;
const path = (d, fill, more = '') => `<path d="${d}" fill="${fill}" ${more}/>`;
const circle = (x, y, r, fill, more = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${more}/>`;
const bricks = (x, y, w, h, fill) => rect(x, y, w, h, fill) + rect(x, y, w, h, 'url(#courses)');
const tiles = (d, fill) => path(d, fill) + path(d, 'url(#tiles)');

const DEFS = `<defs>
  <pattern id="courses" width="22" height="14" patternUnits="userSpaceOnUse">
    <path d="M0 .5H22M0 7.5H22M5.5 .5V7.5M16.5 7.5V14" stroke="#fff2d8" stroke-opacity=".34" fill="none"/></pattern>
  <pattern id="tiles" width="14" height="18" patternUnits="userSpaceOnUse">
    <path d="M0 .5H14M0 9.5H14M3.5 .5V9.5M10.5 9.5V18" stroke="#1d1a12" stroke-opacity=".24" fill="none"/></pattern>
</defs>`;

// Windows. Before: thin, dull, draughty frames. After: bright frames and clear glass.
function oldWindow(x, y, w, h, panes = 2) {
  const bars = Array.from({ length: panes - 1 }, (_, i) => rect(x + ((i + 1) * w) / panes - 1.5, y, 3, h, '#b9ad8b')).join('');
  return rect(x, y, w, h, '#b9ad8b') + rect(x + 3, y + 3, w - 6, h - 6, '#4f6663')
    + path(`M${x + 3} ${y + h - 3}V${y + h * 0.55}L${x + w * 0.45} ${y + 3}H${x + w * 0.65}Z`, '#647c78') + bars + rect(x, y + h / 2 - 1.5, w, 3, '#b9ad8b');
}

function newWindow(x, y, w, h, panes = 2) {
  const bars = Array.from({ length: panes - 1 }, (_, i) => rect(x + ((i + 1) * w) / panes - 3, y, 6, h, '#fffdf2')).join('');
  return rect(x - 2, y - 2, w + 4, h + 4, '#fffdf2') + rect(x + 4, y + 4, w - 8, h - 8, '#8fd0d6')
    + path(`M${x + 4} ${y + 4}h${w * 0.2}q0 ${h * 0.5} -${w * 0.2} ${h * 0.7}Z`, '#f7d37a')
    + path(`M${x + w - 4} ${y + 4}h-${w * 0.2}q0 ${h * 0.5} ${w * 0.2} ${h * 0.7}Z`, '#f7d37a')
    + path(`M${x + w * 0.36} ${y + h - 4}L${x + w * 0.58} ${y + 4}h${w * 0.1}L${x + w * 0.46} ${y + h - 4}Z`, '#d3f0ee') + bars;
}

const tree = (x, y, r, fill = C.leaf) => rect(x - r * 0.1, y - r, r * 0.2, r, '#6b4a2f')
  + circle(x, y - r * 1.75, r, fill) + circle(x - r * 0.65, y - r * 1.25, r * 0.7, fill) + circle(x + r * 0.65, y - r * 1.25, r * 0.7, fill)
  + circle(x - r * 0.25, y - r * 2.05, r * 0.4, '#fff', 'opacity=".13"');
const hedge = (x, y, w, h) => rect(x, y, w, h, C.leafDark, 'rx="9"') + rect(x + 5, y + 4, w - 10, 5, '#fff', 'rx="2.5" opacity=".12"');
const cloud = (x, y) => path(`M${x} ${y}a17 17 0 0 1 24 -20a27 27 0 0 1 50 2a18 18 0 0 1 20 18z`, '#eef6ee');

function chimney(x, y, w, h, fill) {
  return bricks(x, y, w, h, fill) + rect(x - 3, y, w + 6, 6, C.stone)
    + rect(x + w * 0.16, y - 13, w * 0.26, 13, '#cd7a4e') + rect(x + w * 0.58, y - 13, w * 0.26, 13, '#cd7a4e');
}

// Upgrades that look the same on every house.
function solar(x, y, w, h) {
  const [cols, rows] = [4, 2];
  let out = rect(x - 2, y - 2, w + 4, h + 4, '#dfe6e2');
  for (let c = 0; c < cols; c += 1) {
    for (let r = 0; r < rows; r += 1) {
      const [pw, ph] = [w / cols, h / rows];
      const [px, py] = [x + c * pw, y + r * ph];
      out += rect(px + 1, py + 1, pw - 2, ph - 2, '#1f3b54') + path(`M${px + 1} ${py + ph - 1}L${px + pw * 0.62} ${py + 1}H${px + pw - 1}Z`, '#2d5675')
        + path(`M${px + pw / 2} ${py + 1}v${ph - 2}M${px + 1} ${py + ph / 2}h${pw - 2}`, 'none', 'stroke="#8fb3c7" stroke-opacity=".5"');
    }
  }
  return out;
}

const dormer = (x, y, w, h) => rect(x, y + 6, w, h - 6, C.render) + newWindow(x + 10, y + 16, w - 20, h - 26, 2) + rect(x - 6, y, w + 12, 9, C.olive);

const heatPump = (x, y, w, h) => rect(x + 6, y + h - 4, 8, 4, '#454a3c') + rect(x + w - 14, y + h - 4, 8, 4, '#454a3c')
  + rect(x, y, w, h - 4, '#fbfaf0', 'rx="4"') + circle(x + w * 0.4, y + h / 2 - 2, h * 0.36, '#3b4436')
  + [0, 60, 120].map((a) => `<rect x="${x + w * 0.4 - h * 0.32}" y="${y + h / 2 - 4.5}" width="${h * 0.64}" height="5" rx="2.5" fill="#aab39c" transform="rotate(${a} ${x + w * 0.4} ${y + h / 2 - 2})"/>`).join('')
  + circle(x + w * 0.4, y + h / 2 - 2, 4, C.lime)
  + [0, 1, 2, 3].map((i) => rect(x + w * 0.76, y + 10 + i * 7, w * 0.16, 2.5, '#aab39c')).join('');

const battery = (x, y, w, h) => rect(x, y, w, h, '#fbfaf0', 'rx="4"') + rect(x + 6, y + 8, w - 12, h - 16, C.dark, 'rx="2"')
  + [0, 1, 2].map((i) => rect(x + 8, y + h - 18 - i * 11, w - 16, 8, C.lime)).join('');

const charger = (x, y) => rect(x - 3, y, 6, 58, '#454a3c') + rect(x - 10, y - 12, 20, 30, '#fbfaf0', 'rx="4"') + rect(x - 5, y - 7, 10, 7, C.lime)
  + path(`M${x + 8} ${y + 10}q14 44 30 40t14 -8`, 'none', `stroke="${C.dark}" stroke-width="3.5"`);

const insulation = (x1, x2, y) => {
  const bumps = Math.floor((x2 - x1 - 8) / 16);
  return rect(x1, y - 4, x2 - x1, 28, '#3a2c20')
    + path(`M${x1 + 4} ${y + 22}V${y + 9}${'a8 8 0 0 1 16 0'.repeat(bumps)}V${y + 22}Z`, '#f5c451')
    + path(`M${x1 + 8} ${y + 15}${'q4 5 8 0t8 0'.repeat(bumps - 1)}`, 'none', 'stroke="#d99a2b" stroke-width="2"');
};
const escapingHeat = (xs, y) => xs.map((x) => `<path class="heat" d="M${x} ${y}q-9 -10 0 -20t0 -20" fill="none" stroke="#e2673f" stroke-width="5" stroke-linecap="round"/>`).join('');

const outline = (x, y, w, h) => rect(x, y, w, h, C.cream, `fill-opacity=".16" stroke="${C.cream}" stroke-width="2.5" stroke-dasharray="7 5" rx="3"`);
const marker = ([x, y]) => `<g class="add">${circle(x, y, 13, C.lime, `stroke="${C.dark}" stroke-width="2"`)}<path d="M${x - 6} ${y}h12M${x} ${y - 6}v12" stroke="${C.dark}" stroke-width="3"/></g>`;
const part = (key, before, after, at, hit = '') => `<g class="part" data-key="${key}"><g class="before">${before}</g><g class="after">${after}</g>${hit}${marker(at)}</g>`;
const boxed = (key, box, draw, pad = 5) => {
  const [x, y, w, h] = box;
  return part(key, outline(x, y, w, h), draw(x, y, w, h), [x + w / 2, y + h / 2], rect(x - pad, y - pad, w + pad * 2, h + pad * 2, '#000', 'opacity="0"'));
};

const car = (x, y, fill) => path(`M${x + 4} ${y - 6}q-2 -22 14 -26l22 -4l24 -24q5 -5 14 -5h42q9 0 15 6l20 22q14 3 14 18v13q0 4 -5 4h-155q-5 0 -5 -4z`, fill)
  + path(`M${x + 49} ${y - 37}l17 -17q3 -3 8 -3h13v20z`, '#d8ece8') + path(`M${x + 93} ${y - 57}h23q6 0 10 4l14 16h-47z`, '#d8ece8')
  + rect(x + 96, y - 29, 14, 3.5, C.dark, 'opacity=".45"') + rect(x + 5, y - 25, 9, 8, '#fff3b8', 'rx="3"') + rect(x + 160, y - 25, 8, 8, '#c4452d', 'rx="2"')
  + [36, 134].map((dx) => circle(x + dx, y, 15, '#23281c') + circle(x + dx, y, 7, '#c9cfbd')).join('');

// Terrace

const TERRACE_WINDOWS = [[365, 218, 50, 74, 1], [475, 218, 50, 74, 1], [352, 334, 22, 82, 1], [379, 334, 34, 82, 1], [418, 334, 22, 82, 1]];
const terraceRoof = (fill) => tiles('M330 195V90H590V195Z', fill) + rect(330, 86, 260, 7, '#c2653f');
const terraceTrim = (door) => rect(330, 195, 260, 7, C.stone) + rect(330, 304, 260, 5, C.stone)
  + [365, 475].map((x) => rect(x - 6, 206, 62, 12, C.stone) + rect(x - 5, 292, 60, 7, C.stone)).join('')
  + rect(345, 322, 102, 128, C.stone) + path('M340 324L350 310H442L452 324Z', C.slate) + rect(349, 422, 94, 28, '#d8c79e')
  + path('M456 450V350a31 31 0 0 1 62 0V450Z', C.stone) + path('M463 450V350a24 24 0 0 1 48 0V450Z', door)
  + path('M467 348a20 20 0 0 1 40 0Z', '#f5d98a') + rect(463, 349, 48, 5, C.stone)
  + rect(470, 362, 14, 32, '#000', 'opacity=".16"') + rect(490, 362, 14, 32, '#000', 'opacity=".16"')
  + rect(470, 402, 14, 36, '#000', 'opacity=".16"') + rect(490, 402, 14, 36, '#000', 'opacity=".16"') + circle(506, 400, 2.6, '#f3cf6b')
  + rect(458, 444, 58, 6, '#cfc3a0');

function terrace() {
  const doors = ['#6f7f3a', '#8a3b30', '#39606b', '#c08a2e'];
  const walls = ['#b98a5c', '#a7634a', '#c09a6b', '#a35a41'];
  const neighbours = [-1, 1].map((n) => `<g transform="translate(${n * 260} 0)">${terraceRoof('#707a7c')}${bricks(330, 195, 260, 255, walls[(n + 4) % 4])}${terraceTrim(doors[(n + 4) % 4])}${TERRACE_WINDOWS.map((w) => oldWindow(...w)).join('')}${hedge(340, 440, 108, 34)}</g>`).join('');
  return neighbours + rect(70, 86, 260, 388, C.sky, 'opacity=".4"') + rect(590, 86, 260, 388, C.sky, 'opacity=".4"')
    + terraceRoof(C.slate)
    + part('insulation', escapingHeat([385, 440, 500], 80), insulation(336, 584, 172), [352, 180], rect(330, 166, 260, 30, '#000', 'opacity="0"'))
    + part('cladding', bricks(330, 195, 260, 255, C.brick), rect(327, 195, 266, 255, C.render) + rect(327, 434, 266, 16, '#c9b98d'), [564, 250])
    + terraceTrim(C.olive)
    + chimney(312, 42, 40, 56, C.brickDark) + chimney(570, 42, 40, 56, C.brickDark)
    + part('windows', TERRACE_WINDOWS.map((w) => oldWindow(...w)).join(''), TERRACE_WINDOWS.map((w) => newWindow(...w)).join(''), [390, 255])
    + boxed('solar', [362, 102, 100, 56], solar) + boxed('loft_conversion', [488, 98, 66, 68], dormer)
    + boxed('battery', [530, 326, 32, 56], battery) + boxed('heat_pump', [524, 398, 62, 52], heatPump)
    + hedge(334, 448, 110, 26) + bricks(330, 466, 122, 18, C.brickDark) + bricks(522, 466, 68, 18, C.brickDark) + rect(328, 462, 126, 5, C.stone) + rect(520, 462, 72, 5, C.stone);
}

// Semi

const SEMI_WINDOWS = [[356, 228, 88, 66, 3], [356, 346, 88, 72, 3], [493, 236, 48, 52, 2]];
const semiRoof = (fill) => tiles('M306 205L392 95H571V205Z', fill) + path('M306 205L392 95H571', 'none', 'stroke="#c2653f" stroke-width="6"');
const semiWall = () => rect(330, 205, 241, 125, '#ede0bf') + bricks(330, 326, 241, 124, C.brick) + rect(330, 322, 241, 5, '#c9b98d');
const semiTrim = (door) => rect(318, 203, 253, 7, '#fffdf2')
  + rect(348, 210, 104, 240, '#fbf4de') + tiles('M348 300H452V340H348Z', C.tile) + bricks(348, 424, 104, 26, C.brickDark) + rect(342, 208, 116, 10, C.tile)
  + path('M484 450V372a33 33 0 0 1 66 0V450Z', '#e9c98f') + path('M491 450V372a26 26 0 0 1 52 0V450Z', '#4a3a2a')
  + rect(498, 362, 38, 88, door) + circle(517, 382, 11, '#f5d98a') + path('M517 382V371M517 382L508 376M517 382L526 376', 'none', 'stroke="#b5573a" stroke-width="2"')
  + circle(531, 412, 2.6, '#f3cf6b') + rect(486, 445, 62, 5, '#cfc3a0');

function semi() {
  const half = (door) => semiRoof('#a05a43') + semiWall() + semiTrim(door) + SEMI_WINDOWS.map((w) => newWindow(...w)).join('') + hedge(340, 446, 130, 30);
  return `<g transform="translate(1140 0) scale(-1 1)">${half('#8a3b30')}</g>` + path('M570 92H748L836 205H812V476H570Z', C.sky, 'opacity=".42"')
    + tree(285, 452, 30, C.leafDark)
    + semiRoof(C.tile)
    + part('insulation', escapingHeat([420, 470, 520], 86), insulation(345, 566, 176), [368, 184], rect(330, 170, 240, 32, '#000', 'opacity="0"'))
    + part('cladding', semiWall(), rect(326, 205, 245, 245, '#cfd9a6') + rect(326, 434, 245, 16, '#9eab73'), [470, 320])
    + semiTrim(C.olive) + chimney(548, 46, 44, 60, C.brickDark)
    + part('windows', SEMI_WINDOWS.map((w) => oldWindow(...w)).join(''), SEMI_WINDOWS.map((w) => newWindow(...w)).join(''), [400, 382])
    + boxed('solar', [394, 106, 86, 56], solar) + boxed('loft_conversion', [492, 104, 50, 64], dormer)
    + boxed('battery', [455, 372, 26, 56], battery) + boxed('heat_pump', [258, 398, 64, 52], heatPump)
    + hedge(336, 448, 132, 28) + hedge(556, 448, 30, 28);
}

// Bungalow

const BUNGALOW_WINDOWS = [[310, 342, 120, 68, 3], [556, 342, 80, 56, 2]];
const bungalowRoof = (fill) => tiles('M368 212H640L666 318H368Z', fill) + rect(366, 208, 276, 7, '#5f4433');
const bungalowWall = (fill) => bricks(450, 316, 200, 134, fill) + path('M290 450V312L370 222L450 312V450Z', fill) + path('M290 450V312L370 222L450 312V450Z', 'url(#courses)');
const bungalowTrim = (door) => path('M290 320V312L370 222L450 312V320Z', '#fffdf2')
  + [246, 260, 274, 288, 302].map((y) => path(`M${370 - (y - 222) * 0.89} ${y}H${370 + (y - 222) * 0.89}`, 'none', 'stroke="#c9b98d" stroke-width="2"')).join('')
  + path('M276 324L370 216L464 324', 'none', 'stroke="#5f4433" stroke-width="11" stroke-linejoin="round"') + rect(460, 314, 206, 8, '#fffdf2')
  + rect(466, 344, 46, 106, '#fffdf2') + rect(471, 349, 36, 101, door) + rect(477, 356, 24, 56, '#f5d98a') + path('M477 375H501M477 394H501', 'none', 'stroke="#fffdf2" stroke-width="3"')
  + circle(502, 420, 2.6, '#f3cf6b') + rect(460, 445, 58, 5, '#cfc3a0');

function bungalow() {
  return tree(735, 452, 44) + tree(246, 452, 40, C.leafDark)
    + chimney(598, 176, 34, 40, '#a87945') + bungalowRoof(C.concrete)
    + part('insulation', escapingHeat([450, 505, 560], 200), insulation(462, 656, 292), [640, 300], rect(462, 286, 200, 30, '#000', 'opacity="0"'))
    + part('cladding', bungalowWall(C.buff), `<g>${rect(447, 316, 206, 134, '#e9b48d')}${rect(287, 312, 166, 138, '#e9b48d')}${rect(287, 434, 366, 16, '#b9835e')}</g>`, [535, 336])
    + bungalowTrim(C.olive)
    + part('windows', BUNGALOW_WINDOWS.map((w) => oldWindow(...w)).join(''), BUNGALOW_WINDOWS.map((w) => newWindow(...w)).join(''), [370, 376])
    + boxed('solar', [464, 224, 92, 56], solar) + boxed('loft_conversion', [574, 222, 58, 62], dormer)
    + boxed('battery', [521, 362, 27, 56], battery) + boxed('heat_pump', [226, 398, 60, 52], heatPump)
    + hedge(300, 450, 120, 22) + [318, 345, 372, 399].map((x, i) => circle(x, 452, 5, ['#e8795a', '#f5c451'][i % 2])).join('');
}

const HOUSES = { terrace, semi, bungalow };
const CARS = { terrace: '#e0a42f', semi: '#39707b', bungalow: '#c4532f' };

export function drawHouse(kind) {
  const ground = rect(-900, 450, 2720, 34, C.grass) + path('M462 450H512L528 490H452Z', '#d9cba3')
    + rect(-900, 484, 2720, 16, '#cfc9ae') + rect(-900, 500, 2720, 200, '#4c5634')
    + Array.from({ length: 34 }, (_, i) => rect(-900 + i * 80, 532, 40, 4, '#8f996f')).join('');
  const back = circle(276, 72, 30, '#fbeeb0') + cloud(110, 130) + cloud(640, 78) + cloud(-260, 90) + cloud(1060, 120)
    + path('M-900 450V330Q-600 230 -260 320T420 300T1040 310T1820 280V450Z', C.hill)
    + path('M-900 450V390Q-500 310 -60 380T760 370T1820 360V450Z', C.hillNear);
  return DEFS + back + ground + HOUSES[kind]()
    + part('ev_charger', outline(602, 414, 20, 34) + path('M612 448V484', 'none', `stroke="${C.cream}" stroke-width="2.5" stroke-dasharray="7 5"`), charger(612, 426), [612, 430], rect(594, 406, 36, 80, '#000', 'opacity="0"'))
    + car(632, 516, CARS[kind]);
}
