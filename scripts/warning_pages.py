"""Render the published URL lists for reading and exact-host lookup."""
from html import escape
from paused import pause_notice


def render_warnings(stage, sources, shell, link, put):
    path = "records/warnings/"
    labels = {"mga":"Malta Gaming Authority", "tobique":"Tobique Gaming Commission"}
    explanations = {
        "mga":"The authority disclaims an affiliation with each listed URL. Dates are the regulator’s notice dates.",
        "tobique":"The commission separates sites it currently lists from previously listed sites. Dates are the commission’s discovery dates."
    }
    dates = {"mga":"Notice date", "tobique":"Discovery date"}
    pages = [path]
    nav = []
    disclosure = ('<p class="private-filter">This check runs in your browser and never visits the address. '
                  'It ignores a leading www, ports and paths. Other subdomains must match exactly.</p>')

    def lookup_form(controls=None):
        required = ' required' if controls is None else ''
        button = "Find warnings" if controls is None else "Filter list"
        return ('<form class="host-filter" id="warning-search" hidden>'
                '<label for="warning-host">Website domain or URL</label>'
                f'<input id="warning-host"{required} inputmode="url" autocomplete="off" placeholder="example.ca" '
                'spellcheck="false" autocapitalize="none" aria-describedby="host-help">' + (controls or "") +
                f'<button type="submit">{button}</button>'
                '<button type="button" class="quiet" id="reset-warnings">Clear</button>'
                '<div id="host-help">'+disclosure+'</div></form>')

    def options(key, label, initial, values):
        if len(values) < 2:
            return ""
        return ('<label>'+label+'<select id="warning-'+key+'"><option value="">'+initial+'</option>' +
                "".join('<option>'+escape(value)+'</option>' for value in values)+'</select></label>')

    safety = ('<p class="warning-guide">A missing match does not establish a licence. '
              'Check the '+link("../../regulators/","licensing registers")+' and confirm the jurisdiction and activity.</p>')
    for rid, source in sources.items():
        url = path+rid+"/"
        pages.append(url)
        text, name, date_label = explanations[rid], labels[rid], dates[rid]
        checked = escape(source["checked_at"])
        count = len(source["items"])
        nav.append(f'<li data-warning-id="{escape(rid)}" data-count="{count}" data-date="{checked}" '
                   f'data-date-label="{date_label}">'+link("./"+rid+"/", name)
                   + f'<small>{count:,} entries · Checked {checked}</small><p>'+text+'</p></li>')
        rows = []
        for item in source["items"]:
            rows.append('<tr data-host="'+escape(item["host"])+'"><th scope="row">'+escape(item["published_as"])+'</th>'
                        f'<td data-label="{date_label}">'+escape(item["date"])+'</td><td data-label="Listing">'
                        +escape(item["status"])+'</td><td>'+link(item["evidence"],"Regulator record")+'</td></tr>')
        values = sorted({item["status"] for item in source["items"]})
        years = sorted({item["date"][:4] for item in source["items"]}, reverse=True)
        controls = (options("year",date_label.removesuffix("date")+"year","All years",years) +
                    options("status","Listing","All listings",values))
        body = ('<div class="warning-page"><h1>'+name+' domain warnings</h1><p>'+text+' Checked '+checked+'. '
                +link(source["source"],"Original warning list")+'</p><p>A missing match cannot establish licence status. '
                +link("../","Search warnings by domain")+'</p>'
                +lookup_form(controls)+
                f'<div class="directory-guide"><p id="warning-results" role="status">{count:,} published entries.</p>'
                '<a class="directory-top" href="#warning-host" hidden>Back to filters ↑</a></div>'
                '<table id="warning-table"><thead><tr><th>Published URL</th><th>'+date_label
                +'</th><th>Listing</th><th>Source</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>'
                '<script type="module" src="../../../warnings.js?v=2"></script></div>')
        put(stage/url/"index.html",shell(url,name+" domain warnings",text,body))
    desc = "Look up an exact domain in published gambling warnings. Check the date, listing status and link to the regulator’s original notice."
    body = ('<div class="warning-page"><h1>Does a regulator list this gambling website?</h1><p>'+desc+'</p>'+pause_notice()+lookup_form()+
            '<div id="warning-results" role="status"></div>'+safety+
            '<h2>Browse by regulator</h2><ul class="warning-lists">'+''.join(nav)+'</ul>'
            '<script type="module" src="../../warnings.js?v=2"></script></div>')
    put(stage/path/"index.html",shell(path,"Gambling website licence warnings by domain",desc,body))
    return pages
