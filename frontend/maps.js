// Two maps. The examples get a drawing of invented streets, so made-up applications are never
// put on a real map. Real postcodes can be shown on OpenStreetMap, but only when asked.

function svg(tag, attributes = {}, ...children) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

// The made-up map

const [WIDTH, HEIGHT] = [400, 320];
const STREETS = [88, 236]; // how far down each street runs
const TILT = { terrace: -5, semi: 5, bungalow: -9 };
const HOUSE = { terrace: [57, 30], semi: [49, 28], bungalow: [36, 30] };

// A plot is [street, side, number]. Three houses sit either side of the road that joins the streets.
function spot([street, side, number]) {
  return [(number < 3 ? 36 : 74) + 58 * number, STREETS[street] + (side ? 36 : -36)];
}

function tilted([x, y], degrees) {
  const turn = (degrees * Math.PI) / 180;
  const [across, down] = [x - WIDTH / 2, y - HEIGHT / 2];
  return [WIDTH / 2 + across * Math.cos(turn) - down * Math.sin(turn), HEIGHT / 2 + across * Math.sin(turn) + down * Math.cos(turn)];
}

// The list beside the map does the same job for the keyboard and screen readers.
export function drawnMap({ streets, home, applications }, kind, colours, pick) {
  const tilt = TILT[kind];
  const [wide, deep] = HOUSE[kind];
  const ground = svg('g', { transform: `rotate(${tilt} ${WIDTH / 2} ${HEIGHT / 2})` },
    svg('path', { class: 'road', d: `M-60 ${STREETS[0]}H460M-60 ${STREETS[1]}H460M200 ${STREETS[0]}V${STREETS[1]}` }));
  for (const street of [0, 1]) {
    for (const side of [0, 1]) {
      for (let number = 0; number < 6; number += 1) {
        const [x, y] = spot([street, side, number]);
        ground.append(svg('rect', { class: 'building', x: x - wide / 2, y: y - deep / 2, width: wide, height: deep }));
      }
    }
    ground.append(svg('text', { class: 'street', x: 108, y: STREETS[street] + 5 }, streets[street]));
  }

  const [hx, hy] = tilted(spot(home), tilt);
  const markers = applications.map((application, index) => {
    const [x, y] = tilted(spot(application.plot), tilt);
    const marker = svg('g', { class: 'marker', transform: `translate(${x} ${y})` },
      svg('circle', { class: 'hit', r: 25 }),
      svg('circle', { class: 'dot', r: 16, fill: colours[application.rating] }),
      svg('text', { y: 6 }, application.rating));
    marker.addEventListener('click', () => pick(index));
    return marker;
  });
  const map = svg('svg', { class: 'drawn-map', viewBox: `0 0 ${WIDTH} ${HEIGHT}`, role: 'img',
    'aria-label': `Made-up map of ${streets.join(' and ')}, with ${applications.length} approved applications. They are all in the list.` },
  ground, svg('g', { class: 'home', transform: `translate(${hx} ${hy})` }, ...homeMark()), ...markers);
  return { map, mark: (chosen) => markers.forEach((marker, index) => marker.classList.toggle('chosen', index === chosen)) };
}

const homeMark = () => [svg('circle', { r: 16 }), svg('path', { d: 'M-9 0 0-8 9 0H6V8H-6V0Z' })];

export const homeKey = () => svg('svg', { viewBox: '-17 -17 34 34', class: 'home', 'aria-hidden': 'true' }, ...homeMark());

// The real map

const TILE = 256;
const ZOOM = 15;

function pixels(longitude, latitude) {
  const size = TILE * 2 ** ZOOM;
  const sin = Math.sin((latitude * Math.PI) / 180);
  return [((longitude + 180) / 360) * size, (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * size];
}

// Fills `box` with the streets around a place. Rejects if any part of the map does not arrive.
export function streetMap(box, place, outline) {
  const [cx, cy] = pixels(place.longitude, place.latitude);
  const layer = document.createElement('div');
  layer.className = 'layer';
  const area = outline.map((ring) => `M${ring.map(([lon, lat]) => {
    const [x, y] = pixels(lon, lat);
    return `${(x - cx).toFixed(1)} ${(y - cy).toFixed(1)}`;
  }).join('L')}Z`).join('');
  const marks = svg('svg', { width: 1, height: 1, 'aria-hidden': 'true' },
    svg('path', { class: 'outline', d: area }), svg('g', { class: 'home' }, ...homeMark()));
  const credit = document.createElement('a');
  credit.className = 'credit';
  credit.href = 'https://www.openstreetmap.org/copyright';
  credit.textContent = '© OpenStreetMap contributors';
  layer.append(marks);
  box.replaceChildren(layer, credit);

  const loaded = new Map();
  // Only the squares in view are asked for, and more only if the box grows.
  const fill = () => {
    const [halfWidth, halfHeight] = [box.clientWidth / 2, box.clientHeight / 2];
    for (let x = Math.floor((cx - halfWidth) / TILE); x * TILE < cx + halfWidth; x += 1) {
      for (let y = Math.floor((cy - halfHeight) / TILE); y * TILE < cy + halfHeight; y += 1) {
        if (loaded.has(`${x}/${y}`)) continue;
        const image = new Image(TILE, TILE);
        image.alt = '';
        image.style.left = `${x * TILE - cx}px`;
        image.style.top = `${y * TILE - cy}px`;
        loaded.set(`${x}/${y}`, new Promise((resolve, reject) => {
          image.onload = resolve;
          image.onerror = reject;
        }));
        image.src = `https://tile.openstreetmap.org/${ZOOM}/${x}/${y}.png`;
        marks.before(image);
      }
    }
    return Promise.all(loaded.values());
  };
  const tooSlow = new Promise((_, reject) => { setTimeout(reject, 12_000); });
  return Promise.race([fill(), tooSlow]).then(() => {
    new ResizeObserver(() => fill().catch(() => {})).observe(box);
  });
}
