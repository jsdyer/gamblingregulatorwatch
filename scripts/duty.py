"""A fixed comparison of UK Remote Gaming Duty on either side of April 2026."""
from datetime import date, timedelta
from html import escape

PATH = 'remote-gaming-duty/'
TITLE = 'How much UK tax does an online casino pay?'
DESCRIPTION = ('Split £1 million in stakes into cash prizes, UK Remote Gaming Duty and what remains. '
               'Compare the 21% and 40% rates and see how an earlier loss changes the bill.')


def duty_page(config):
    reviewed = date.fromisoformat(config['reviewed'])
    warning = ''
    if date.today() >= reviewed + timedelta(days=180):
        print('::warning file=config/duty.json::Recheck HMRC Notice 455a and UK legislation')
        warning = '<p><strong>Review due.</strong> Treat this as a historical comparison and check HMRC for newer rules.</p>'
    buttons = []
    for label, *amounts in config['examples']:
        if not label or len(amounts) != 3 or any(type(n) is not int or not 0 <= n <= 10**12 for n in amounts):
            raise ValueError('Review duty example amounts')
        values = ','.join(map(str, amounts))
        buttons.append(f'<button type="button" data-amounts="{values}">{escape(label)}</button>')
    if not buttons:
        raise ValueError('Provide a duty example')
    return f'''<p class="duty-kicker">United Kingdom · Remote Gaming Duty</p>
<h1>{TITLE}</h1>
<p>The UK rate rose to 40% on 1 April 2026. If customers stake £1 million and receive £950,000 in cash prizes, the operator pays <strong>£20,000 in duty</strong>. That is just 2% of stakes. The 40% applies to the £50,000 gap.</p>
{warning}
<section id="duty-lab" hidden aria-label="Compare UK remote gaming duty rates">
<div class="duty-examples" role="group" aria-label="Try an accounting period">{''.join(buttons)}</div>
<div class="duty-inputs">
<label>Cash stakes (£)<input id="stakes" type="number" min="0" max="1000000000000" step="1" inputmode="numeric"></label>
<label>Cash prizes paid (£)<input id="prizes" type="number" min="0" max="1000000000000" step="1" inputmode="numeric"></label>
<label>Prior eligible loss (£)<input id="loss" type="number" min="0" max="1000000000000" step="1" inputmode="numeric"></label>
</div>
<p class="duty-error" role="alert" hidden>Use whole pounds from zero to one trillion for all three amounts.</p>
<div id="duty-results" aria-live="polite" aria-atomic="true">
<div class="duty-board">
<div class="duty-caption">HMRC receives at 40%</div>
<strong id="tax"></strong>
<div id="effective"></div>
<div class="duty-track" aria-hidden="true"><i id="paid"></i><i id="balance"></i></div>
<div class="duty-key"><span id="paid-label"></span><span id="balance-label"></span></div>
<p id="basis"></p>
</div>
<h2>What changed in April 2026?</h2>
<p>Run the same figures under both rates. Each full bar below represents the positive gap between stakes and prizes. Gold goes to HMRC. Teal stays with the operator before other costs.</p>
<div id="rates"></div><p id="change"></p>
</div></section>
<h2>What if players win more than they stake?</h2>
<p>Suppose prizes exceed stakes by £30,000. The provider owes no duty for that period in this example. It can declare the loss and carry it forward. If the next period brings in £50,000 after prizes, only £20,000 remains taxable. At 40% the duty falls to £8,000. A provider closing with an unused loss cannot cash it in for a refund.</p>
<h2>Does moving the company offshore avoid this duty?</h2>
<p>No. For individual customers, where they usually live matters. A provider contracting directly with a UK customer can owe duty even if the business operates overseas. The British Gambling Commission charges separate licence fees. A licence record alone cannot tell you what a company pays in tax.</p>
<p><a href="../licence-fees/#ukgc">Compare British licence fees</a> · <a href="../regulator-revenue/#ukgc">Follow regulator income</a> · <a href="../regulators/ukgc/">Browse British records</a></p>
<h2>What the comparison includes</h2>
<p>These fictional examples cover one complete accounting period under each rate. Count all payments due for ordinary remote gaming with UK customers, including repeat play. Deposits alone cannot tell you total stakes. Assume all cash prizes qualify for deduction and all earlier losses are eligible. Subtract prizes and that loss, then charge duty on any positive balance.</p>
<p>Wages, software, marketing, licence fees, levies and other taxes can reduce what the business ultimately earns. This simplified calculation excludes sports betting, pooled prizes, free plays, tournaments, non-cash prizes and periods crossing the rate change. Consult HMRC for actual returns. Inputs stay in your browser.</p>
<p>Rules reviewed <time>{reviewed}</time>, separately from register updates.
<a href="https://www.gov.uk/government/publications/excise-notice-455a-remote-gaming-duty/excise-notice-455a-remote-gaming-duty">HMRC Notice 455a on customers, prizes and losses</a> ·
<a href="https://www.legislation.gov.uk/ukpga/2026/11/section/86">Finance Act 2026, section 86 on rates and split periods</a></p>
<script type="module" src="../duty.mjs"></script>'''
