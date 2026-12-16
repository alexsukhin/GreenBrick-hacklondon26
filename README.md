# GreenBrick

Shows which home energy upgrades pay for themselves. Pick a home and a budget, then click parts of the house to add solar panels, insulation or a battery.

**[Try it](https://greenbrick-eta.vercel.app)** · Winner, HackLondon 2026

![GreenBrick comparing upgrades for an example 1890s terrace](docs/screenshot.png)

- Compares eight upgrades by cost, yearly saving, carbon and energy rating.
- Tries every combination to find the best set for your budget.
- Shows where each number comes from.

The example homes and planning applications are made up, and labelled that way. It is a guide, not financial advice.

## Run it

You need Python 3.11 or newer.

```bash
python -m venv .venv
.venv/Scripts/activate        # macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --app-dir backend --port 5103
```

Then open http://localhost:5103. No keys needed.

Built with Python, FastAPI and JavaScript. [How it works, optional keys and data credits](docs/details.md).

Made at [HackLondon 2026](https://devpost.com/software/slao) by Alex Sukhin, katherine and k23064919. Alex reworked it in December 2026.
