import { drawHouse } from './house.js';
import { drawnMap, homeKey, streetMap } from './maps.js';

const $ = (id) => document.getElementById(id);
const form = $('form');
const house = $('house');

const UPGRADES = {
  solar: 'Solar panels', battery: 'Home battery', insulation: 'Loft insulation', windows: 'New windows',
  heat_pump: 'Heat pump', loft_conversion: 'Loft conversion', cladding: 'Outside wall insulation', ev_charger: 'Car charger',
};

// nearby is the example's made-up planning data. around is the last real postcode checked.
// home and chosen are what the report on screen is about. chosen is null for our own suggestion.
const state = { samples: [], samplePostcode: null, planningOn: false, certificate: null, home: null, kind: 'terrace', chosen: null, report: null, tab: null, nearby: null, around: null };
let latest = 0;

// Text always goes in as text, never as HTML, so nothing from an outside service can run.
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value == null) continue;
    if (key === 'class') node.className = value;
    else if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((child) => child != null));
  return node;
}

async function api(path, body) {
  let response;
  try {
    response = await fetch(path, body && {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error('Could not reach GreenBrick. Check your connection and try again.');
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Something in the form is not right. Check it and try again.');
  }
  return data;
}

// Numbers

function pounds(amount, step) {
  const rounded = Math.round(amount / step) * step;
  return `${rounded < 0 ? '−' : ''}£${Math.abs(rounded).toLocaleString('en-GB')}`;
}

function effect(saving) {
  if (Math.round(saving / 10) === 0) return 'does not cut bills';
  return `${saving > 0 ? 'cuts' : 'adds'} about ${pounds(Math.abs(saving), 10)} a year ${saving > 0 ? 'from' : 'to'} bills`;
}

function range([low, , high], step) {
  const [from, to] = [pounds(low, step), pounds(high, step)];
  return from === to ? null : el('span', { class: 'range' }, `${from} to ${to}`);
}

// Small amounts are rounded to nothing, since the estimate is not that exact.
function amount(value, unit, step = 10) {
  const rounded = Math.round(value / step) * step;
  return rounded === 0 ? 'None' : `${rounded < 0 ? '−' : ''}${Math.abs(rounded).toLocaleString('en-GB')} ${unit}`;
}

const list = (names) => (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`);
const day = (iso) => new Date(`${iso}T12:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

// Sections

function open(id) {
  for (const section of document.querySelectorAll('main > section')) section.hidden = section.id !== id;
  for (const button of document.querySelectorAll('.nav-btn')) {
    const active = button.dataset.target === id;
    button.classList.toggle('active', active);
    if (active) {
      button.setAttribute('aria-current', 'page');
      button.scrollIntoView({ block: 'nearest', inline: 'center' });
    } else button.removeAttribute('aria-current');
  }
  scrollTo(0, 0);
}

for (const button of document.querySelectorAll('.nav-btn')) button.addEventListener('click', () => open(button.dataset.target));

// House

function draw() {
  house.innerHTML = drawHouse(state.kind);
  for (const part of house.querySelectorAll('.part')) {
    const { key } = part.dataset;
    const describe = () => { $('caption').textContent = part.getAttribute('aria-label'); };
    part.addEventListener('pointerenter', describe);
    part.addEventListener('focus', describe);
    part.addEventListener('click', () => toggle(key));
    part.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      toggle(key);
    });
  }
  $('caption').textContent = 'Pick a part of the house to add or remove an upgrade.';
}

// Shows on the drawing what is chosen, what could be added and what is already there.
function markHouse(rows) {
  for (const part of house.querySelectorAll('.part')) {
    const row = rows.find((r) => r.key === part.dataset.key);
    const there = Boolean(row.done?.startsWith('Already')) && row.key !== 'cladding';
    part.classList.toggle('on', there || row.chosen);
    part.classList.toggle('open', !row.done);
    part.setAttribute('role', row.done ? 'img' : 'button');
    part.setAttribute('aria-label', row.done ? `${row.name}. ${row.done}.`
      : `${row.name}. Costs about ${pounds(row.cost[1], 50)} and ${effect(row.bill_saving_mid)}.`);
    if (row.done) continue;
    part.setAttribute('tabindex', '0');
    part.setAttribute('aria-pressed', row.chosen);
  }
}

function toggle(key) {
  const { rows } = state.report;
  if (rows.find((row) => row.key === key).done) return;
  replan(rows.filter((row) => (row.key === key ? !row.chosen : row.chosen)).map((row) => row.key));
}

// Tries another plan. If that fails, the page goes back to the last one that worked.
async function replan(chosen) {
  const before = state.chosen;
  state.chosen = chosen;
  try {
    await update();
  } catch (error) {
    state.chosen = before;
    show(state.report);
    notify(`${error.message} Your plan has not changed.`);
  }
}

// Results

const NOTHING = {
  money: 'Nothing within this budget pays for itself in 20 years.',
  carbon: 'Nothing within this budget cuts carbon.',
  band_c: 'Nothing within this budget reaches rating C.',
};

function showSummary(data) {
  const names = list(data.rows.filter((row) => row.chosen).map((row) => row.name.toLowerCase()));
  const { cost, bill_saving: [low, middle, high], payback_years: payback } = data.totals;
  let title = 'No upgrades added yet.';
  let detail = 'Pick one on the house or in the table.';
  if (data.nothing_fits) {
    title = NOTHING[data.goal];
    detail = 'You can still add upgrades to see what they would do.';
  } else if (names) {
    title = data.is_best ? `Start with ${names}.` : `Your plan: ${names}.`;
    const spread = high - low < 20 ? '' : ` The saving could be anywhere from ${pounds(low, 10)} to ${pounds(high, 10)} a year.`;
    detail = `This costs about ${pounds(cost[1], 50)} and ${effect(middle)}.${spread}`;
  }
  $('summary').replaceChildren(...[
    el('p', { class: 'lead' }, title),
    el('p', {}, detail),
    data.over_budget ? el('p', { class: 'error' }, `This is ${pounds(data.over_budget, 50)} over your ${pounds(data.budget, 1)} budget.`)
      : cost[1] ? el('p', { class: 'hint' }, `Within your ${pounds(data.budget, 1)} budget.`) : null,
    data.is_best || data.nothing_fits ? null
      : el('button', { type: 'button', class: 'link', onclick: () => replan(null) }, 'Go back to our suggestion'),
  ].filter(Boolean));

  const stat = (label, value, note) => el('div', { class: 'stat' }, el('p', { class: 'label' }, label), el('p', { class: 'figure' }, value), el('p', { class: 'hint' }, note));
  const { now, after } = data.rating;
  const pays = payback && payback <= data.years;
  $('stats').replaceChildren(
    stat('Cost', pounds(cost[1], 50), cost[1] ? `${pounds(cost[0], 50)} to ${pounds(cost[2], 50)}` : 'Nothing added'),
    stat('Yearly saving', pounds(middle, 10), low === high ? 'On energy bills' : `${pounds(low, 10)} to ${pounds(high, 10)}`),
    stat('Pays back in', pays ? `${Math.round(payback)} years` : '–', pays || !cost[1] ? 'From bill savings' : `Not within ${data.years} years`),
    stat('Energy rating', now === after ? now : `${now} to ${after}`, now === after ? 'Stays the same' : 'Our estimate'),
  );
  $('savings').replaceChildren(
    stat('Energy saved', amount(data.totals.energy_saving[1], 'kWh'), 'Gas and electricity, a year'),
    stat('Carbon saved', amount(data.totals.carbon_saving[1], 'kg'), data.trees
      ? `A year, roughly what ${data.trees === 1 ? 'one grown tree takes' : `${data.trees} grown trees take`} in` : 'Carbon dioxide a year'),
  );
}

function showTable(data) {
  const { totals } = data;
  const line = (row) => (row.done
    ? el('tr', { class: 'off' }, el('th', { scope: 'row' }, el('span', { class: 'title' }, row.name)), el('td', { colSpan: 3 }, row.done))
    : el('tr', { class: row.chosen ? 'picked' : '' },
      el('th', { scope: 'row' }, el('label', {},
        el('input', { type: 'checkbox', value: row.key, checked: row.chosen, onchange: () => toggle(row.key) }),
        el('span', { class: 'title' }, row.name))),
      el('td', { 'data-label': 'Cost' }, pounds(row.cost[1], 50), range(row.cost, 50)),
      el('td', { 'data-label': 'Yearly saving' }, pounds(row.bill_saving_mid, 10), range(row.bill_saving, 10)),
      el('td', { 'data-label': 'After 20 years' }, pounds(row.net, 100))));
  const focused = $('compare').contains(document.activeElement) ? document.activeElement.value : null;
  $('compare').replaceChildren(
    el('table', {},
      el('thead', {}, el('tr', {}, ['Upgrade', 'Cost', 'Yearly saving', 'After 20 years'].map((text) => el('th', { scope: 'col' }, text)))),
      el('tbody', {}, data.rows.map(line)),
      totals.cost[1] ? el('tfoot', {}, el('tr', {},
        el('th', { scope: 'row' }, 'Your plan'),
        el('td', { 'data-label': 'Cost' }, pounds(totals.cost[1], 50)),
        el('td', { 'data-label': 'Yearly saving' }, pounds(totals.bill_saving[1], 10)),
        el('td', { 'data-label': 'After 20 years' }, pounds(totals.net_mid, 100)))) : null),
    el('p', { class: 'hint' }, `“After 20 years” is the savings minus the cost, upkeep and replacements. All figures are estimates, using energy prices for ${day(data.prices.from)} to ${day(data.prices.to)}.`));
  if (focused) $('compare').querySelector(`input[value="${CSS.escape(focused)}"]`)?.focus();
}

const detail = (label, value, note) => el('div', { class: 'detail' },
  el('p', { class: 'label' }, label), el('p', { class: 'value' }, value), note && el('p', { class: 'hint' }, note));
const estimate = (kind) => (kind === 'assumption' ? ' This is our estimate.' : '');

function showImprovements(data) {
  if (!data.rows.some((row) => row.key === state.tab)) state.tab = (data.rows.find((row) => row.chosen) ?? data.rows[0]).key;
  const row = data.rows.find((r) => r.key === state.tab);
  const tabs = data.rows.map((r) => el('button', {
    type: 'button', class: r === row ? 'tab active' : 'tab', value: r.key, 'aria-pressed': String(r === row),
    onclick: () => { state.tab = r.key; showImprovements(data); $('improvementsSection').querySelector('.tab.active').focus(); },
  }, r.name));
  $('improvementsSection').replaceChildren(
    el('h1', {}, 'Improvement analysis'),
    el('div', { class: 'tabs' }, tabs),
    el('div', { class: 'panel' },
      el('div', { class: 'panel-top' }, el('h2', {}, row.name),
        row.done ? null : el('button', { type: 'button', class: row.chosen ? 'quiet' : null, onclick: () => toggle(row.key) }, row.chosen ? 'Remove from plan' : 'Add to plan')),
      el('p', {}, row.done ? `${row.done}.` : row.note, row.stated ? ' The heat it saves comes from your certificate.' : null),
      row.done ? null : el('div', { class: 'details four' },
        detail('Cost', pounds(row.cost[1], 50), range(row.cost, 50)),
        detail('Yearly saving', pounds(row.bill_saving_mid, 10), range(row.bill_saving, 10)),
        detail('After 20 years', pounds(row.net, 100), 'Savings minus all costs'),
        detail('Energy saved', amount(row.energy_saving, 'kWh'), `A year. Carbon dioxide saved: ${amount(row.carbon_saving, 'kg').toLowerCase()}`)),
      row.done ? null : el('p', { class: 'hint' }, 'Cost from ', row.source_url ? el('a', { href: row.source_url }, row.source) : row.source, `.${estimate(row.cost_kind)}`),
      ...(row.done ? [] : planningFor(row))));
}

// Approved applications like this one near the example, or what we know about a real postcode.
function planningFor(row) {
  const goTo = (text) => el('button', { type: 'button', class: 'link', onclick: () => open('streetSection') }, text);
  if (!state.nearby) {
    const { postcode, rules = [], conservation_area: area } = state.around ?? {};
    const rule = rules.find((r) => r.key === row.key);
    return [
      el('h3', {}, 'Planning'),
      state.home.origin === 'example' ? el('p', { class: 'hint' }, 'The sample applications did not load.')
        : el('p', {}, 'Planning applications are not available for this home.'),
      rule ? el('p', { class: 'warning' }, `${postcode} is in a conservation area${area.name ? ` (${area.name})` : ''}. ${rule.text} `, el('a', { href: rule.url }, 'Read the rule')) : null,
      state.home.origin === 'example' || postcode ? null : goTo('Check your postcode for a conservation area'),
    ].filter(Boolean);
  }
  const { approved, average_days: days, feasibility } = state.nearby.upgrades[row.key];
  const title = el('h3', {}, 'Planning nearby ', sampleTag());
  if (!approved) return [title, el('p', {}, 'No approved examples near this home. That does not mean it would be refused.')];
  return [title,
    el('div', { class: 'details' },
      detail('Feasibility', feasibility, approved >= 3 ? 'Three or more were approved' : 'Fewer than three were approved'),
      detail('Approved examples', approved, 'Near the example home'),
      detail('Average approval time', `${days} days`, 'From application to decision')),
    el('button', { type: 'button', class: 'link', onclick: () => {
      state.pick(state.nearby.applications.findIndex((a) => a.upgrades.includes(row.key)));
      open('streetSection');
    } }, approved === 1 ? 'See it on the map' : 'See them on the map')];
}

const COLOURS = { A: '#00a06b', B: '#19b459', C: '#8dce46', D: '#ffd500', E: '#fcaa65', F: '#ef8023', G: '#f0705f' };

function showRating(data) {
  const { now, after, after_low: low, after_high: high } = data.rating;
  const bands = [...'GFEDCBA'].map((band) => {
    const letter = el('b', {}, band);
    letter.style.background = COLOURS[band];
    const label = band === now ? 'Now' : band === after ? 'After' : '';
    return el('li', { class: label ? 'marked' : '' }, letter, label);
  });
  const { energy_saving: energy, carbon_saving: carbon } = data.totals;
  const spread = ([from, , to], unit) => (to - from < 10 ? '' : `Could be ${amount(from, unit)} to ${amount(to, unit)}. `);
  const value = data.value_change;
  $('ratingSection').replaceChildren(
    el('h1', {}, now === after ? `Energy rating stays at ${now}` : `Energy rating goes from ${now} to ${after}`),
    el('ul', { class: 'scale' }, bands),
    el('p', { class: 'hint' }, `Estimated with the official formula. ${low === high ? '' : `It could land anywhere from ${low} to ${high}.`}`),
    el('div', { class: 'details two' },
      detail('Energy saved', `${amount(energy[1], 'kWh')}${energy[1] > 5 ? ' a year' : ''}`, `${spread(energy, 'kWh')}Heating and hot water use about ${amount(data.now.energy, 'kWh', 100)} now.`),
      detail('Carbon dioxide saved', `${amount(carbon[1], 'kg')}${carbon[1] > 5 ? ' a year' : ''}`, `${spread(carbon, 'kg')}Heating and hot water make about ${amount(data.now.carbon, 'kg', 100)} now.`),
      detail('Rating C', 'ABC'.includes(after) ? (after === now ? 'Already reached' : 'Reached') : 'Not reached', 'Privately rented homes in England and Wales must meet a standard like C by 1 October 2030.'),
      detail('Home value', value == null ? 'Not worked out' : value > 0 ? `About ${pounds(value, 100)} more` : 'Little change',
        value == null ? 'Add your home’s value in the form to see this.' : 'Based on average sale prices by rating. Not counted in the savings.')),
  );
}

const sampleTag = () => el('span', { class: 'sample' }, 'Sample data');

// Planning near the home in the report. Only the examples have any, and it is made up.
async function showNearby(example) {
  const box = $('nearby');
  const title = (...extra) => el('h2', {}, 'Planning applications nearby', ...extra);
  state.nearby = null;
  state.example = example;
  if (!example) {
    box.replaceChildren(title(), el('p', {}, state.planningOn
      ? 'Check your postcode below to see them.' : 'Planning data is not available for this home.'));
    return;
  }
  box.replaceChildren(title(), el('p', { class: 'hint' }, 'Loading…'));
  let found;
  try {
    found = await api(`/api/examples/${encodeURIComponent(example)}/planning`);
  } catch (error) {
    if (state.example === example) box.replaceChildren(title(), el('p', { class: 'error' }, error.message));
    return;
  }
  if (state.example !== example) return;

  const picked = el('div', { class: 'picked-application', role: 'status' });
  const { map, mark } = drawnMap(found, example, COLOURS, (index) => state.pick(index));
  const letter = (band) => {
    const chip = el('b', { class: 'chip' }, band);
    chip.style.background = COLOURS[band];
    return chip;
  };
  const rows = found.applications.map((a, index) => el('button', { type: 'button', onclick: () => {
    state.pick(index);
    picked.scrollIntoView({ block: 'nearest' });
  } },
    letter(a.rating), el('span', {}, a.address, el('span', { class: 'hint' }, list(a.upgrades.map((key) => UPGRADES[key]))))));
  state.pick = (index) => {
    const a = found.applications[index];
    mark(index);
    rows.forEach((row, i) => row.setAttribute('aria-pressed', i === index));
    picked.replaceChildren(
      el('p', { class: 'title' }, a.address),
      el('p', {}, a.proposal),
      el('p', { class: 'hint' }, `Approved in ${a.days} days, on ${day(a.decided)}. Energy rating ${a.rating}. Reference ${a.reference}.`));
  };
  box.replaceChildren(
    title(' ', sampleTag()),
    el('p', { class: 'hint' }, 'The streets and applications are made up for the example home. Pick one to see its details.'),
    el('div', { class: 'nearby' },
      el('div', {},
        map,
        el('div', { class: 'key' },
          el('span', {}, homeKey(), 'Example home'),
          el('span', {}, 'Energy rating', ...'ABCDEFG'.split('').map(letter))),
        picked),
      el('ul', {}, rows.map((row) => el('li', {}, row)))));
  state.pick(0);
  state.nearby = found;
  if (state.report && !$('improvementsSection').hidden) showImprovements(state.report);
}

function showSources({ method: notes, rows, prices, checked, years }) {
  const item = (name, text, url, kind) => [el('dt', {}, url ? el('a', { href: url }, name) : name), el('dd', {}, `${text}${estimate(kind)}`)];
  $('sourcesSection').replaceChildren(
    el('h1', {}, 'Where the numbers come from'),
    el('p', {}, `This is a guide, not a survey or financial advice. We last checked every link on ${day(checked)}.`),
    el('div', { class: 'details two' },
      detail('Electricity', `${(prices.electricity * 100).toFixed(2)}p per kWh`, `${day(prices.from)} to ${day(prices.to)}`),
      detail('Gas', `${(prices.gas * 100).toFixed(2)}p per kWh`, `${day(prices.from)} to ${day(prices.to)}`)),
    el('p', { class: 'hint' }, `We assume these prices stay the same for ${years} years.`),
    el('h2', {}, 'Method'),
    el('dl', {}, notes.flatMap((note) => item(note.name, note.text, note.url, note.kind))),
    el('h2', {}, 'What is made up ', sampleTag()),
    el('p', {}, 'The three example homes and the planning applications near them are made up. ',
      state.samplePostcode && `So are the homes at ${state.samplePostcode}, which is not a real postcode. `,
      'Sample data is always labelled and never mixed with real results. ',
      'Feasibility is high with three or more approved examples nearby and medium with one or two.'),
    el('h2', {}, 'Upgrade costs'),
    el('dl', {}, rows.flatMap((row) => item(row.name, `${row.source}.`, row.source_url, row.cost_kind))),
  );
}

function notify(message) {
  $('notice').textContent = message;
  $('notice').hidden = !message;
}

function show(data) {
  for (const box of $('wanted').querySelectorAll('input')) box.checked = state.chosen?.includes(box.value) ?? false;
  markHouse(data.rows);
  for (const part of [showSummary, showTable, showImprovements, showRating, showSources]) part(data);
  notify(data.prices.out_of_date ? `The energy prices here ended on ${day(data.prices.to)}, so savings may be wrong.` : '');
}

// Recalculates for the current home and plan, and redraws every results section.
async function update() {
  const turn = ++latest;
  const data = await api('/api/report', { home: state.home, budget: Number($('budget').value), goal: $('goal').value, chosen: state.chosen });
  if (turn !== latest) return;
  state.report = data;
  show(data);
}

// Form

const isOwn = () => form.elements.home.value === 'own';
const sample = () => state.samples.find((s) => s.key === form.elements.home.value);

function ownDone() {
  const done = Object.fromEntries([...$('done').querySelectorAll('input:checked')].map((box) => [box.value, 'Already there']));
  if ($('heating').value === 'heat_pump') done.heat_pump = 'Already there';
  return done;
}

function ownHome() {
  const fields = { band: $('band'), area: $('area'), heating: $('heating') };
  const area = Number(fields.area.value);
  const problems = {
    heating: !fields.heating.value && 'Choose a type of heating.',
    band: !fields.band.value && 'Choose an energy rating.',
    area: !(area > 10 && area <= 1000) && 'Enter a floor area between 11 and 1,000 m².',
  };
  for (const [key, message] of Object.entries(problems)) fields[key].setAttribute('aria-invalid', Boolean(message));
  const first = Object.keys(problems).find((key) => problems[key]);
  if (first) {
    fields[first].focus();
    throw new Error(problems[first]);
  }
  const value = Number($('value').value) || null;
  const found = state.certificate;
  // Keep the certificate's detail only while its main facts are unchanged.
  if (found && found.band === fields.band.value && found.floor_area === area && found.heating === fields.heating.value) {
    return { ...found, value, already_done: { ...ownDone(), ...found.already_done } };
  }
  return { band: fields.band.value, floor_area: area, heating: fields.heating.value, already_done: ownDone(), value };
}

// An upgrade the home already has cannot be ticked.
function syncForm() {
  $('own').hidden = !isOwn();
  const done = isOwn() ? ownDone() : sample().home.already_done;
  for (const box of $('wanted').querySelectorAll('input')) {
    box.disabled = box.value in done;
    if (box.disabled) box.checked = false;
    box.closest('label').title = done[box.value] ?? '';
  }
}

form.addEventListener('change', () => {
  $('form-error').textContent = '';
  syncForm();
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  $('form-error').textContent = '';
  $('submit').disabled = true;
  $('submit').textContent = 'Analysing…';
  try {
    const budget = Number($('budget').value);
    if (!(budget >= 0 && budget <= 1_000_000)) throw new Error('Enter a budget between £0 and £1,000,000.');
    state.home = isOwn() ? ownHome() : sample().home;
    state.kind = isOwn() ? $('kind').value : sample().key;
    const wanted = [...$('wanted').querySelectorAll('input:checked')].map((box) => box.value);
    state.chosen = wanted.length ? wanted : null;
    state.tab = null;
    showNearby(isOwn() ? null : sample().key);
    draw();
    await update();
    const { label, certificate_date: date, floor_area: size, origin } = state.home;
    const about = origin === 'sample' ? `Made-up home: ${label}` : !isOwn() ? `Example: ${label}, ${sample().detail}`
      : date ? `${label}, certificate from ${day(date)}` : `Your home, ${size} m²`;
    $('which').replaceChildren(...(origin === 'sample' || origin === 'example' ? [sampleTag(), ' '] : []), about);
    $('resultsNav').hidden = false;
    open('overviewSection');
    $('overviewSection').querySelector('h1').focus({ preventScroll: true });
  } catch (error) {
    $('form-error').textContent = error.message;
  } finally {
    $('submit').disabled = false;
    $('submit').textContent = 'Analyse property';
  }
});

$('find').addEventListener('click', async () => {
  const status = $('lookup-status');
  $('addresses').hidden = true;
  state.certificate = null;
  status.textContent = 'Looking…';
  try {
    const { homes: rows, sample: made } = await api(`/api/certificates?postcode=${encodeURIComponent($('postcode').value)}`);
    status.textContent = !rows.length ? 'No certificates at that postcode. Enter your details below.' : made ? 'These homes are made up.' : '';
    $('address-sample').hidden = !made;
    if (!rows.length) return;
    $('address').replaceChildren(el('option', { value: '' }, 'Choose your address'),
      ...rows.map((row) => el('option', { value: row.number }, `${row.address} (${row.band ?? 'no rating'}, ${row.date.slice(0, 4)})`)));
    $('addresses').hidden = false;
  } catch (error) {
    status.textContent = error.message;
  }
});

$('address').addEventListener('change', async () => {
  if (!$('address').value) return;
  try {
    state.certificate = await api(`/api/certificates/${encodeURIComponent($('address').value)}`);
    $('band').value = state.certificate.band;
    $('area').value = state.certificate.floor_area;
    $('heating').value = state.certificate.heating;
    if (state.certificate.looks_like) $('kind').value = state.certificate.looks_like;
    $('lookup-status').textContent = state.certificate.origin === 'sample' ? 'Filled in from a made-up certificate.'
      : 'Filled in from the certificate. Change anything that is out of date.';
  } catch (error) {
    $('lookup-status').textContent = error.message;
  }
});

$('try-sample').addEventListener('click', () => {
  $('postcode').value = state.samplePostcode;
  $('find').click();
});

// Local area

$('street').addEventListener('submit', async (event) => {
  event.preventDefault();
  const result = $('street-result');
  const more = $('street-more');
  state.around = null;
  more.replaceChildren();
  result.replaceChildren(el('p', { class: 'hint' }, 'Checking…'));
  try {
    const around = await api(`/api/area?postcode=${encodeURIComponent($('street-postcode').value)}`);
    state.around = around;
    const { postcode, place, conservation_area: area, sales, planning, rules } = around;
    const failed = ['Could not check', 'The service did not answer. Try again later.'];
    const found = [
      detail('Conservation area', ...(place && place.country !== 'England' ? ['Not available', 'This data covers England only.'] : !area ? failed
        : area.inside ? [area.name ?? 'Yes', 'Some upgrades need permission here.']
          : ['None found', 'Some councils have not published theirs, so check with yours.'])),
      detail('Recent sales', ...(!sales ? failed
        : sales.count ? [pounds(sales.median, 1000), `Middle price of the last ${sales.count === 1 ? 'sale' : `${sales.count} sales`}, ${sales.oldest} to ${sales.newest}.`]
          : ['None on record', 'No sales are recorded at this postcode.'])),
    ];
    found.push(detail('Planning applications', ...(!around.planning_on ? ['Not available', 'This needs a planning data service, which is not connected here.']
      : !planning ? failed
        : planning.length ? [`${planning.length} similar`, planning.slice(0, 6).map((p) => p.proposal).join('; ')] : ['None found', 'No similar approvals within 500 m.'])));
    result.replaceChildren(...found);
    if (rules.length) {
      more.append(el('h3', {}, 'What needs care in a conservation area'),
        el('dl', {}, rules.flatMap((rule) => [el('dt', {}, UPGRADES[rule.key]), el('dd', {}, `${rule.text} `, el('a', { href: rule.url }, 'Read the rule'))])));
    }
    if (place) more.append(mapOffer(postcode, place, area?.outline ?? []));
    if (state.report) showImprovements(state.report);
  } catch (error) {
    result.replaceChildren(el('p', { class: 'error' }, error.message));
  }
});

// Nothing is asked of OpenStreetMap until the button is pressed.
function mapOffer(postcode, place, outline) {
  const box = el('div', { class: 'street-map' });
  const status = el('p', { class: 'hint', role: 'status' }, 'The map comes from OpenStreetMap.');
  const button = el('button', { type: 'button', class: 'quiet', onclick: async () => {
    button.disabled = true;
    box.hidden = false;
    status.textContent = 'Loading the map…';
    try {
      await streetMap(box, place, outline);
      button.hidden = true;
      status.textContent = `The marker is the middle of ${postcode}.${outline.length ? ' The shaded part is the conservation area.' : ''}`;
    } catch {
      box.replaceChildren();
      box.hidden = true;
      button.disabled = false;
      button.textContent = 'Try the map again';
      status.textContent = 'The map did not load. Everything we found is listed above.';
    }
  } }, 'Show on a map');
  box.hidden = true;
  return el('div', { class: 'map-offer' }, button, box, status);
}

// Start

const tile = (type, name, value, title, detail, checked = false) => el('label', { class: 'tile' },
  el('input', { type, name, value, checked }), el('span', {}, title, detail && el('span', { class: 'hint' }, detail)));
$('wanted').append(...Object.entries(UPGRADES).map(([key, name]) => tile('checkbox', 'wanted', key, name)));

try {
  const start = await api('/api/start');
  state.samples = start.samples;
  state.samplePostcode = start.sample_postcode;
  state.planningOn = start.planning_on;
  $('no-lookup').hidden = !start.sample_postcode;
  $('try-sample').textContent = `try the sample postcode ${start.sample_postcode}`;
  $('homes').replaceChildren(
    ...start.samples.map((s, i) => tile('radio', 'home', s.key, s.home.label, 'Example', i === 0)),
    tile('radio', 'home', 'own', 'Your own home', 'Enter its details'));
  syncForm();
} catch (error) {
  $('homes').replaceChildren();
  $('submit').disabled = true;
  notify(error.message);
  $('notice').append(' ', el('button', { type: 'button', class: 'link', onclick: () => location.reload() }, 'Try again'));
}
