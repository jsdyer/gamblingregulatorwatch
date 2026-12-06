"""Render the dated annual accounts without mixing currencies or reporting scopes."""
from datetime import date
from html import escape as esc
from model import url

PATH = "regulator-revenue/"
TITLE = "How much money do gambling regulators make?"
DESCRIPTION = ("Explore Ontario gaming charges, Malta Gaming Authority revenue and British gambling "
               "licence fees over two years. See who pays for oversight and where fines go.")


def account(key, data, name, link):
    ends = [date.fromisoformat(day) for day in data["ends"]]
    checked = date.fromisoformat(data["checked"])
    totals = data["totals"]
    rows = data["rows"]
    if (len(ends) != 2 or not ends[0] < ends[1] <= checked or len(totals) != 2
            or not data["sources"] or any(type(n) != int or n <= 0 for n in totals)
            or any(len(pair) != 2 or any(type(n) != int or n < 0 for n in pair)
                   for pair in rows.values())
            or [sum(col) for col in zip(*rows.values())] != totals):
        raise ValueError(f"Check dates, evidence and reconciliation for {key}")
    if (date.today() - checked).days >= 365:
        print(f"::warning file=config/regulator-revenue.json::Review {key} annual accounts, last checked {checked}")
    unit = esc(data["currency"])
    delta = totals[1] - totals[0]
    direction = "increase" if delta > 0 else "decrease" if delta < 0 else "change"
    years = "".join(f'<div>Year to {day.day} {day:%b %Y}<strong>{unit}{n:,}</strong></div>'
                    for day, n in zip(ends, totals))
    chart = []
    for label, pair in rows.items():
        chart.append(f'<div class="income-row"><strong>{esc(label)}</strong>')
        for day, n, total in zip(ends, pair, totals):
            share = 100*n/total
            portion = f"{unit}{share:.2f}" if not 0 < share < .005 else f"under {unit}0.01"
            chart.append(f'<div><small>{day.year} </small><span class="absolute">{unit}{n:,}</span>'
                         f'<span class="portion">{portion}</span>'
                         f'<span class="fee-bar" style="--amount:{100*n/max(totals):.5f}%;--part:{share:.5f}%"></span></div>')
        chart.append('</div>')
    sources = " · ".join(link(url(href), label) for label, href in data["sources"].items())
    note = f'<p>{esc(data["note"])}</p>' if data.get("note") else ""
    return f'''<section id="{key}" class="income">
<h2>{esc(name)}</h2><p>{esc(data["scope"])}</p>
<div class="income-years">{years}</div>
<p>{unit}{abs(delta):,} {direction} ({delta/totals[0]:+.1%})</p>
<input id="share-{key}" type="checkbox"><label for="share-{key}">Show each part per {unit}100</label>
<p class="absolute">Both columns use the same scale. A full bar equals {unit}{max(totals):,}.</p>
<p class="portion">A full bar equals that year’s total. Rounded amounts may not add to exactly {unit}100.</p>
{''.join(chart)}
{note}<p>{esc(data["context"])}</p>
<aside class="fee-roster"><h3>{esc(data["question"])}</h3>{esc(data["answer"])}</aside>
<p class="fee-source">Accounts reviewed <time>{checked}</time> · {sources}</p>
{'<p><a href="../remote-gaming-duty/">Compare UK casino duty before and after April 2026</a>. HMRC collects this separately.</p>' if key == 'ukgc' else ''}
<p>{link("../licence-fees/#"+key, "Try the "+data["place"]+" fee calculator")} ·
{link("../regulators/"+key+"/", "See licence and enforcement records")} · <a href="#choose">Other regulators</a></p>
</section>'''


def revenue_page(accounts, regs, link):
    jumps = " ".join(link("#"+key, data["place"]) for key, data in accounts.items())
    cards = "".join(account(key, data, regs[key]["name"], link) for key, data in accounts.items())
    return f'''<h1>{TITLE}</h1>
<p>Ontario operators pay for oversight. Malta reports millions in dormant player funds. In Britain, fines can go to the Treasury. Explore two years of accounts.</p>
<nav id="choose" class="income-nav" aria-label="Choose a regulator">{jumps}</nav>
<p>Compare years within each regulator. Currencies, periods and categories differ. Revenue here means income recognised for the year. Cash received, bets, operator earnings, taxes and surplus are separate measures.</p>
<p>Looking for what one business might pay? <a href="../licence-fees/">Try the published licence fee schedules</a>.
A company’s actual bill can differ.</p>
{cards}<p>We review annual reports separately from weekly register updates.
A newer report may be available from the regulator.</p>'''
