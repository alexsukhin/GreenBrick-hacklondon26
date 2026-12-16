const $ = (id) => document.getElementById(id);
const form = $('form');
const report = $('report');

const state = { samples: [], chosen: null, certificate: null };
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

function range([low, , high], step) {
  const [from, to] = [pounds(low, step), pounds(high, step)];
  return from === to ? null : el('span', { class: 'range' }, `${from} to ${to}`);
}

const list = (names) => (names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`);
const day = (iso) => new Date(`${iso}T12:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' });

// Report

const NOTHING = {
  money: 'Nothing within this budget pays for itself in 20 years.',
  carbon: 'Nothing within this budget cuts carbon.',
  band_c: 'Nothing within this budget reaches rating C.',
};

function recommendation(data) {
  if (data.nothing_fits) return [NOTHING[data.goal]];
  const names = list(data.rows.filter((row) => row.chosen).map((row) => row.name.replace(/^[A-Z](?=[a-z])/, (c) => c.toLowerCase())));
  if (!names) return ['Tick an upgrade to see what it does.'];

  const { cost, bill_saving: [low, middle, high], payback_years: payback } = data.totals;
  const title = data.is_best ? `Start with ${names}.` : `Your choice: ${names}.`;
  const bills = Math.abs(middle) < 25 ? 'leaves bills about the same'
    : `${middle > 0 ? 'cuts' : 'adds'} about ${pounds(Math.abs(middle), 10)} a year ${middle > 0 ? 'from' : 'to'} bills`;
  const back = payback && payback <= data.years ? `, so it pays for itself in about ${Math.round(payback)} years` : '';
  const spread = high - low < 20 ? '' : ` The saving could be anywhere from ${pounds(low, 10)} to ${pounds(high, 10)} a year.`;
  const over = data.over_budget ? ' This is over your budget.' : '';
  return [title, `It costs about ${pounds(cost[1], 50)} and ${bills}${back}.${spread}${over}`];
}

function upgradeRow(row) {
  if (row.done) {
    return el('tr', { class: 'off' },
      el('th', { scope: 'row' }, el('span', { class: 'title' }, row.name)),
      el('td', { colSpan: 3 }, row.done));
  }
  return el('tr', { class: row.chosen ? 'picked' : '' },
    el('th', { scope: 'row' }, el('label', {},
      el('input', { type: 'checkbox', value: row.key, checked: row.chosen, onchange: choose }),
      el('span', { class: 'title' }, row.name),
      el('span', { class: 'hint' }, row.note))),
    el('td', { 'data-label': 'Cost' }, pounds(row.cost[1], 50), range(row.cost, 50)),
    el('td', { 'data-label': 'Yearly saving' }, pounds(row.bill_saving_mid, 10), range(row.bill_saving, 10)),
    el('td', { 'data-label': 'After 20 years' }, pounds(row.net, 100)));
}

const COLOURS = { A: '#00a06b', B: '#19b459', C: '#8dce46', D: '#ffd500', E: '#fcaa65', F: '#ef8023', G: '#f0705f' };

function ratingScale({ now, after, after_low: low, after_high: high }) {
  const bands = [...'GFEDCBA'].map((band) => {
    const letter = el('b', {}, band);
    letter.style.background = COLOURS[band];
    return el('li', {}, letter, band === now ? 'Now' : band === after ? 'After' : '');
  });
  return el('div', {},
    el('h3', {}, now === after ? `Rating stays at ${now}` : `Rating goes from ${now} to ${after}`),
    el('ul', { class: 'scale' }, bands),
    el('p', { class: 'hint' }, `Estimated with the official formula. ${low === high ? '' : `It could land anywhere from ${low} to ${high}.`}`));
}

function otherFacts(data) {
  const carbon = Math.round(data.totals.carbon_saving[1] / 10) * 10;
  const value = data.value_change;
  return el('div', {},
    el('h3', {}, 'Carbon and home value'),
    el('p', {}, carbon > 0 ? `About ${carbon.toLocaleString('en-GB')} kg less carbon dioxide a year.` : 'No cut in carbon.'),
    value == null ? null : el('p', {}, value > 0
      ? `Homes with the new rating sell for about ${pounds(value, 100)} more on average. This is not counted above.`
      : 'The new rating is unlikely to change what the home sells for.'));
}

function method({ method: notes, rows, prices }) {
  const item = (name, text, url, kind) => el('li', {}, url ? el('a', { href: url }, name) : name, `: ${text}`,
    kind === 'assumption' ? el('span', { class: 'hint' }, ' Our estimate.') : null);
  return el('section', { class: 'method', id: 'method' },
    el('h3', {}, 'Where the numbers come from'),
    el('ul', {},
      notes.map((note) => item(note.name, note.text, note.url, note.kind)),
      rows.map((row) => item(`${row.name} cost`, `${row.source}.`, row.source_url, row.cost_kind))),
    el('p', { class: 'hint' }, `Electricity is ${(prices.electricity * 100).toFixed(2)}p and gas ${(prices.gas * 100).toFixed(2)}p per kWh, the cap from ${day(prices.from)} to ${day(prices.to)}. `
      + 'We assume they stay the same for 20 years. This is a guide, not a survey or financial advice.'),
    prices.out_of_date ? el('p', { class: 'error' }, 'The energy prices here are out of date.') : null);
}

function show(data) {
  const [title, detail] = recommendation(data);
  const { totals } = data;
  const focused = report.contains(document.activeElement) ? document.activeElement.value : null;
  const heading = (text) => el('th', { scope: 'col' }, text);
  const parts = [
    el('h2', { 'aria-live': 'polite' }, title),
    detail && el('p', { class: 'lead' }, detail),
    !data.is_best && !data.nothing_fits
      && el('button', { type: 'button', class: 'link', onclick: () => { state.chosen = null; update(); } }, 'Go back to our suggestion'),
    el('table', {},
      el('thead', {}, el('tr', {}, ['Upgrade', 'Cost', 'Yearly saving', 'After 20 years'].map(heading))),
      el('tbody', {}, data.rows.map(upgradeRow)),
      totals.cost[1] ? el('tfoot', {}, el('tr', {},
        el('th', { scope: 'row' }, 'Ticked upgrades together'),
        el('td', { 'data-label': 'Cost' }, pounds(totals.cost[1], 50)),
        el('td', { 'data-label': 'Yearly saving' }, pounds(totals.bill_saving[1], 10)),
        el('td', { 'data-label': 'After 20 years' }, pounds(totals.net_mid, 100)))) : null),
    el('p', { class: 'hint' }, '“After 20 years” is the savings minus the cost, upkeep and replacements. All figures are estimates.'),
    el('div', { class: 'facts' }, ratingScale(data.rating), otherFacts(data)),
    street,
    method(data),
  ];
  report.replaceChildren(...parts.filter(Boolean));
  if (focused) report.querySelector(`tbody input[value="${CSS.escape(focused)}"]`)?.focus();
}

// Street check. Built once, so its answer stays put when the report changes.

const street = (() => {
  const input = el('input', { id: 'street-postcode', autocomplete: 'postal-code', maxLength: 8 });
  const result = el('div', { role: 'status' });

  async function check(event) {
    event.preventDefault();
    result.replaceChildren(el('p', { class: 'hint' }, 'Checking…'));
    try {
      const around = await api(`/api/area?postcode=${encodeURIComponent(input.value)}`);
      const { conservation_area: area, sales, planning } = around;
      const lines = [
        !area ? 'Could not check for a conservation area.'
          : area.inside ? `This is in a conservation area${area.name ? ` (${area.name})` : ''}. Ask the council before changing walls, windows or the roof.`
            : 'No conservation area found here. Some councils have not published theirs, so check with yours.',
        !sales ? 'Could not check recent sales.'
          : sales.count ? `The last ${sales.count} sales, ${sales.oldest} to ${sales.newest}, had a middle price of ${pounds(sales.median, 1000)}.`
            : 'No sales on record here.',
      ];
      if (around.planning_on) {
        lines.push(planning?.length ? `Approved nearby: ${planning.map((p) => p.proposal).join('; ')}`
          : planning ? 'No similar planning approvals found nearby.' : 'Could not check planning approvals.');
      }
      result.replaceChildren(...lines.map((line) => el('p', {}, line)));
    } catch (error) {
      result.replaceChildren(el('p', { class: 'error' }, error.message));
    }
  }

  return el('form', { class: 'street', onsubmit: check },
    el('h3', {}, 'Check a street'),
    el('p', { class: 'hint' }, 'Looks up conservation areas and recent sale prices.'),
    el('label', { htmlFor: 'street-postcode' }, 'Postcode'),
    el('div', { class: 'joined' }, input, el('button', { type: 'submit' }, 'Check')),
    result);
})();

// Form

const isOwn = () => form.elements.home.value === 'own';

function ownHome() {
  const fields = { band: $('band'), area: $('area'), heating: $('heating') };
  const area = Number(fields.area.value);
  const problems = {
    band: !fields.band.value && 'Choose an energy rating.',
    area: !(area > 10 && area <= 1000) && 'Enter a floor area between 11 and 1,000 m².',
    heating: !fields.heating.value && 'Choose a type of heating.',
  };
  for (const [key, message] of Object.entries(problems)) fields[key].setAttribute('aria-invalid', Boolean(message));
  const first = Object.keys(problems).find((key) => problems[key]);
  if (first) {
    fields[first].focus();
    throw new Error(problems[first]);
  }

  const done = Object.fromEntries([...document.querySelectorAll('.done input:checked')].map((box) => [box.value, 'Already there']));
  if (fields.heating.value === 'heat_pump') done.heat_pump = 'Already there';
  const value = Number($('value').value) || null;
  const found = state.certificate;
  // Keep the certificate's detail only while its main facts are unchanged.
  if (found && found.band === fields.band.value && found.floor_area === area && found.heating === fields.heating.value) {
    return { ...found, value, already_done: { ...done, ...found.already_done } };
  }
  return { band: fields.band.value, floor_area: area, heating: fields.heating.value, already_done: done, value };
}

function choose() {
  state.chosen = [...report.querySelectorAll('tbody input:checked')].map((box) => box.value);
  update();
}

async function update() {
  const turn = ++latest;
  $('form-error').textContent = '';
  try {
    const home = isOwn() ? ownHome() : state.samples.find((sample) => sample.key === form.elements.home.value).home;
    const budget = Number($('budget').value);
    if (!(budget >= 0 && budget <= 1_000_000)) throw new Error('Enter a budget between £0 and £1,000,000.');
    report.setAttribute('aria-busy', 'true');
    const data = await api('/api/report', { home, budget, goal: $('goal').value, chosen: state.chosen });
    if (turn === latest) show(data);
    return true;
  } catch (error) {
    if (turn === latest) $('form-error').textContent = error.message;
    return false;
  } finally {
    if (turn === latest) report.setAttribute('aria-busy', 'false');
  }
}

async function findAddresses() {
  const status = $('lookup-status');
  $('address').hidden = $('address-label').hidden = true;
  status.textContent = 'Looking…';
  try {
    const rows = await api(`/api/certificates?postcode=${encodeURIComponent($('postcode').value)}`);
    status.textContent = rows.length ? '' : 'No certificates at that postcode. Enter your details below.';
    if (!rows.length) return;
    $('address').replaceChildren(el('option', { value: '' }, 'Choose your address'),
      ...rows.map((row) => el('option', { value: row.number }, `${row.address} (${row.band ?? 'no rating'}, ${row.date.slice(0, 4)})`)));
    $('address').hidden = $('address-label').hidden = false;
  } catch (error) {
    status.textContent = error.message;
  }
}

async function useCertificate() {
  if (!$('address').value) return;
  try {
    state.certificate = await api(`/api/certificates/${encodeURIComponent($('address').value)}`);
    $('band').value = state.certificate.band;
    $('area').value = state.certificate.floor_area;
    $('heating').value = state.certificate.heating;
    $('lookup-status').textContent = 'Filled in from the certificate. Change anything that is out of date.';
  } catch (error) {
    $('lookup-status').textContent = error.message;
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  state.chosen = null;
  if (await update() && matchMedia('(max-width: 900px)').matches) report.scrollIntoView();
});

form.addEventListener('change', (event) => {
  if (event.target.name === 'home') {
    $('own').hidden = $('submit').hidden = !isOwn();
    $('form-error').textContent = '';
    // The old report is about another home, so take it away until there is a new one.
    if (isOwn()) report.replaceChildren(el('p', { class: 'hint' }, 'Fill in your home’s details to see its upgrades.'));
  }
  // Examples update straight away. Your own home waits for the button.
  if (!isOwn()) {
    state.chosen = null;
    update();
  }
});

$('find').addEventListener('click', findAddresses);
$('address').addEventListener('change', useCertificate);

try {
  const start = await api('/api/start');
  state.samples = start.samples;
  $('lookup').hidden = !start.certificate_lookup;
  const option = (key, title, detail, checked) => el('label', { class: 'home' },
    el('input', { type: 'radio', name: 'home', value: key, checked }), el('span', {}, title), el('span', { class: 'hint' }, detail));
  $('homes').append(
    ...start.samples.map((sample, i) => option(sample.key, `Example: ${sample.home.label}`, sample.detail, i === 0)),
    option('own', 'Your own home', 'You need its rating, size and heating', false));
  update();
} catch (error) {
  report.replaceChildren(el('p', { class: 'error' }, error.message));
  report.setAttribute('aria-busy', 'false');
}
