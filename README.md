# Which CS2 case loses you the least?

All 42 Counter-Strike 2 weapon cases, ranked by average loss per opening.

**Every case loses money on average.** Horizon Case loses the least in dollars ($1.69 per opening). CS:GO Weapon Case 3 loses the smallest share of what you spend (21%).

![Average loss per opening for all 42 cases, on a log scale](ranking.png)

## Run it

```bash
pip install -r requirements.txt
python rank_cases.py
```

It prints the ranking, with the share of 10,000 simulated players who are ahead after 100 openings, and shows the chart. The first run downloads the data into `data/`. Delete `data/prices.json` for fresh prices.

## How it works

- Item lists from [ByMykel/CSGO-API](https://github.com/ByMykel/CSGO-API), prices from the [Skinport API](https://docs.skinport.com/) (snapshot: 15 December 2026).
- Average loss is calculated exactly from rarity, wear, StatTrak and knife or glove odds, with a $2.49 key and an 8% selling fee.
- A Monte Carlo simulation shows how many players end up ahead.

## Limitations

Wear and rare knife variant odds are community estimates. Prices are lowest asking prices, not completed sales, and every item is assumed to sell.
