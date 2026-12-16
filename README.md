# GreenBrick

Tells you which home energy upgrades pay for themselves, for a home and a budget. It compares eight
of them by cost, yearly saving, energy, carbon and energy rating, and shows where each number comes from.

![GreenBrick comparing upgrades for an example 1890s terrace](docs/screenshot.png)

## Run it

You need Python 3.11 or newer.

```bash
python -m venv .venv
.venv/Scripts/activate        # macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --app-dir backend --port 5103
```

Open http://localhost:5103. Everything can be tried with no keys.

### Sample data

These parts are made up, and the page labels them where they appear:

- the three example homes
- the planning applications near those homes, from `backend/greenbrick/sample_planning.json`. The map,
  feasibility, approved examples and approval times all come from these
- the homes at `ZZ1 1ZZ`, which is not a real postcode, from `backend/greenbrick/sample_certificates.json`

![Made-up planning applications on a drawn map](docs/map.png)

The map for the examples is a drawing of invented streets, so nothing made up appears on a real map.
Sample data is never mixed with real results. The sample homes go away once a certificate token is
set, and your own home never shows sample planning applications.

Tests: `pip install -r requirements-dev.txt`, then `pytest`.

### Optional keys

Copy `.env.example` to `.env`.

| Setting | What it turns on |
| --- | --- |
| `EPC_API_TOKEN` | Finding a home's energy certificate by postcode. See below |
| `IBEX_API_KEY` and `IBEX_BASE_URL` | Approved planning applications nearby. You need the provider's permission |
| `ALLOWED_ORIGINS` | Other sites that may call the API |

To get a certificate token, which is free:

1. Open [Get energy performance of buildings data](https://get-energy-performance-data.communities.gov.uk)
   and sign in with GOV.UK One Login, or create an account.
2. Copy the bearer token from your account page.
3. Put it in `.env` as `EPC_API_TOKEN=...` and restart the app. Keep it private.

Without a token, only the sample postcode works. For a real home, the page asks for the details on its certificate.

The certificate lookup follows the government's published documentation and is tested against
saved examples only. It has not been run against the live service. The planning lookup is untested too.

### Updating energy prices

Ofgem changes its price cap every three months. Add a row to `PRICE_CAPS` in
`backend/greenbrick/assumptions.py`, and nothing else. The app uses the row for today's date, shows
the dates it covers, and warns people when the last one has ended. It has prices up to 31 March 2027.

## How it works

FastAPI serves both the API and a plain JavaScript page, so there is one thing to run.

- `backend/greenbrick/assumptions.py`: every price, cost and assumption, with its source
- `backend/greenbrick/model.py`: heat demand, savings and the search for the best set
- `backend/greenbrick/rating.py`: the SAP 10.2 energy rating formula
- `backend/greenbrick/certificates.py`: the energy certificate service
- `backend/greenbrick/area.py`: conservation areas and their rules, sale prices and planning
- `backend/greenbrick/samples.py`: the sample homes, and stand-ins for the two optional services
- `frontend/maps.js`: the drawn map for the examples, and the street map for a real postcode
- `frontend/house.js`: the drawn houses. Click a part to add or remove that upgrade

## Decisions

- **Upgrades are worked out together.** Insulation leaves less heat for a heat pump to save, so
  adding up separate savings counts some of them twice.
- **It tries every combination.** Eight upgrades make at most 256 sets, so there is no need to guess.
- **Missing data stays missing.** If a certificate has no floor area or rating, you are asked for it.
  You pick your own address from the list, and a neighbour's certificate is never used.
- **Costs and savings are ranges.** Real ones vary a lot. Figures we estimated ourselves say so.
- **The street map waits to be asked.** Nothing is requested from OpenStreetMap until someone presses
  “Show on a map”. If it does not load, the same facts are already listed above it.
- **No examples is not a low score.** Feasibility is high with three or more approved applications
  nearby and medium with one or two. With none, the page says so and gives no score.
- **It can say no.** If nothing in the budget pays back within 20 years, that is the answer.

It is a guide, not a survey or financial advice.

## Credits

Built at [HackLondon 2026](https://devpost.com/software/slao) by Alex Sukhin, katherine and
k23064919. The hackathon version is the history up to February 2026.
Alex rewrote the calculations and rebuilt the pages on the original design in December 2026.

Uses data from postcodes.io, planning.data.gov.uk and HM Land Registry, which contain public sector
information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
The street map is © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the
Open Database Licence. Its tile server is for light use, so a busy copy of this app needs its own.
The typefaces are Lora and DM Sans, both under the SIL Open Font Licence. Copies are in `frontend/fonts`.
