# Gambling Regulator Watch

Explore public gambling licence and enforcement records by legal entity, trading name or authority. Choose a jurisdiction on the opening screen to inspect its sources and see which dates are available. Use **Compare regulators** to inspect the population, period and source behind a count. The operator and regulator directories also work with JavaScript disabled.

<!-- coolcode:guide -->
Paste a website into the opening search to check exact hosts in the Alberta and Nevada register fields and in Malta and Tobique warning lists. Try an unlisted example and read **Where did we look?** to see how many rows were searched and when the records were saved. Open the list of registers to check separately for direct links, including iGaming Ontario’s site directory and Great Britain’s domain search. Compare the other examples to see how a listing differs from a warning. For a brand or company name, narrow matches by the jurisdiction counts and check the source date.

Start in Alberta with a site or host name to find the operator named by Alberta iGaming Corporation. Michigan pairs casinos with platforms, Nevada lists interactive operators and New Jersey distinguishes physical hotel licensees from internet affiliates. Follow the separate New Jersey link to verify approved online sites.
Search by legal entity, trading name or a published licence number. Try OGL/2023/174/0082 with its slashes. Choose a jurisdiction and select Find operators here to narrow the directory, or show only operators with published actions when available. A profile links each licence and published action to its issuing authority. Compare the coverage and dates before interpreting repeat cases or documented revocation intervals.
Choose a month in the Tobique expiry calendar and filter its holder rows by licence class or company. For a Curaçao operator, the record timeline distinguishes the issue date, listed expiry, effective decisions and the dated register that reports them. Use the linked source to check the licence number.
Compare public fees in Alberta, Ontario, Kahnawà:ke, Michigan, Nevada, New Jersey, Curaçao, Malta and Great Britain. Change the number of years to see when Nevada charges again and how New Jersey credits the deposit. Other examples vary site counts, permits or gaming revenue. Company records do not disclose invoices.
Explore annual accounts for Ontario, Malta and Great Britain. Switch each breakdown to shares per hundred to see where the money comes from.
Try UK Remote Gaming Duty on a fictional casino. Change the prizes or an earlier loss to see how the April 2026 rate change affects the amount due.
<!-- /coolcode:guide -->

BML Group Limited’s Malta licence profile links to its historical corporate-registry entry in ICIJ and to the [CoolCode Field Note on Canadian connections in offshore records](https://coolcode.ca/field-notes/reading-offshore-records/). Corporate-registry appearances are stored separately from enforcement data.

On the Tobique profile, type a legal name to see up to five matching entries above the calendar. Search ignores accents, spacing and punctuation. The table contains all matches and remains available without JavaScript. Name matching helps locate possible entries. Verify the company name and class with the Commission before interpreting a date. The separate warning list covers domains.

Tobique-only holder summaries use the saved observation date and each class’s listed expiry. Where a profile has one observed Malta verification seal, its opening summary gives the seal status and observation date separately from any dated decision. Check the issuing authority for later changes.

## Reading the evidence

- **Published actions** include suspensions, notices, settlements and revisions. A timeline may contain several stages of one matter. Distinct qualifying cases group eligible stages by authority, legal entity and case ID. Two cases may concern different conduct.
- **Later licence evidence** pairs an imposed foreign penalty with a dated operator licence or current register observation. Check the two authorities and original language. An observation alone establishes neither a renewal after the penalty nor uninterrupted operation. Parent companies, overlapping brands and similar names cannot establish identity by themselves.
- **Elapsed days** run between two documented events in the same matter. The tool distinguishes a suspension or notice date from the unknown first date of conduct. A notice-to-publication interval and an effective revocation interval have different endpoints.
- **Rates** use an explicit population and time window. For Great Britain the numerator comes from published operating-account decisions within the previous 365 days among accounts active on the snapshot date. Malta's annual figure divides the reported number of administrative penalties by the official year-end company count. Comparing these as national risk scores would mix different events, scopes and populations.
- **Coverage** varies. The Ontario directory covers contracted iGaming Ontario operators. The Australian federal communications regulator reports online gambling enforcement and publishes a list of wagering services licensed by states and territories. Many registers include suppliers. A missing case can reflect publication scope, selection, language, timing or retention.
- **Corrections and appeals** remain visible with their stage and date. A proposed sanction, a voluntarily surrendered licence and a quashed decision require different treatment. Foreign licensing and repeat case totals use explicit eligibility flags.

## Updates

GitHub Actions is configured for **Friday at 09:43 UTC**, with manual dispatch. Each register importer validates its data before replacing the saved source. The job tests the code, rebuilds the explorer, source-linked profiles and sitemap, and publishes the same edition to GitHub Pages. A push to main that changes a collector, the regulator list or the refresh script also runs collection, so a parser repair is tested against official sources. Other pushes rebuild the existing snapshots. A green code build alone gives no evidence of a new source download.

The release includes the source observation date, register scope and underlying decision dates. Each authority has an independent refresh result. A partial run can publish successful sources alongside the last valid records for failed sources, exposes that fact in the source status and raises a workflow failure after deployment. If every import fails, publication stops. Git history preserves committed editions. The separate notice index collects official publication links for Ontario, Kahnawà:ke and Malta. Newly seen links enter the review queue. Human-reviewed actions and identity proofs require review when publications or appeal outcomes change. The Australia index includes a manual source link.

A separate review can appear in `sources/check.json` under `independent_checks`. Give each authority a UTC `checked_at`, a `kind` of `direct` or `partial`, and a short `note`. Only a successful full import for that authority can update its `source_checks` timestamp and clear its entry in `failed_sources`. An indexed copy or a subset of documents leaves the saved records and direct check date intact. Keep the last automated attempt and all-source completion dates unchanged. Run the tests and rebuild to publish the notes on the explorer, authority pages and company profiles. The next automated collection replaces the receipt, with earlier notes available in Git history.

| Authority | Automatic register coverage | Enforcement coverage |
| --- | --- | --- |
| Kahnawà:ke Gaming Commission | Public interactive permit-holder directory | Selected notices with documented procedural stages |
| Tobique Gaming Commission | Published B2B and B2C licence list with expiry | Named-entity cases only where supported by a decision |
| AGLC / Alberta | AiGC site listings, published hosts and operator credits | Listings only |
| Michigan Gaming Control Board | Casino headings, tribes where listed, platforms and authorized activities | Listings only |
| Nevada Gaming Commission | Interactive gaming operator listings | Listings only |
| New Jersey Casino Control Commission | Atlantic City hotel licensees, parent names and internet affiliates. The separate online approval list is linked directly. | Listings only |
| AGCO / Ontario | iGaming Ontario contracted operators and trading sites | Selected AGCO decisions, proposals and settlements |
| Kansspelautoriteit | Full public Kansspelwijzer permission feed | Reviewed Dutch cases and later decisions, including appeals |
| Gambling Commission, Great Britain | Operating licence and activity export | Public business action register and selected historical receipts |
| ACMA, Australia | Listed wagering trading entries and independently matched Northern Territory licences | Selected federal notices, paid penalties and undertakings |
| Malta Gaming Authority | Selected official licence verification seals | Reviewed decisions and annual report statistics |
| Curaçao Gaming Authority | Published online licence roster and selected licence certificates | Published online enforcement register |

## Build and run

From this directory, run:

```sh
python -m pip install -r collectors/requirements.txt
python -m unittest discover -s tests -v
node --test tests/*.test.mjs
python scripts/build.py
python -m http.server 8000 --directory dist
```

Open [the local explorer](http://localhost:8000/). To run the desktop and phone checks, install `tests/browser-requirements.txt`, run `python -m playwright install chromium`, and then `python tests/browser_smoke.py`. The offline build uses the included source snapshots. To perform real source downloads, run `python scripts/refresh.py`, inspect `sources/check.json`, and rebuild.

Australian and Curaçao downloads retry transient failures up to twice. If the Curaçao certificate service remains unavailable, the earlier register and its dated certificate observations stay together. Failed imports retain their previous dates. The final reporting job names any sources retained after publication.

Dutch enforcement receipts in `collectors/ksa-reviewed.json` normally pin the regulator page text. For the Council of State ruling of November 25, 2026 (ECLI:NL:RVS:2026:6773), the public link still opens the court page. The collector verifies the complete ruling and summary against the [Dutch judiciary XML edition](https://data.rechtspraak.nl/uitspraken/content?id=ECLI:NL:RVS:2026:6773). This keeps changes to page controls outside the checksum. If a digest changes, review the judgment, including remedies and dates, update any affected action stages and only then record the new digest from `judgment_digest` or `page_digest`.

## Expand or customize

Each website result uses the same rows as its coverage table. `websiteCoverage` in `web/app.mjs` keeps registers without usable website fields separate from those with no matches. The build embeds the warning list URLs, dates and row counts in the homepage. A missing list or mismatched date or count makes that list unavailable. Keep the independent warning dates and sources in `sources/warnings.json` when refreshing. Where a new authority offers a separate online verifier, add its official URL and label to `verificationLink`. Run the tests, rebuild and publish through the main branch workflow. Sync the guide as described in AGENTS.md.

The homepage website check reads the published edition and warning lists locally. It never requests a visitor-supplied URL. It compares exact host names after normalizing case, a trailing dot and an initial www label. Paths and query strings do not enter the comparison. A future register contributes automatically when its licence rows have a dedicated `domain` field. Keep the issuer, listing status, source link and date with each such row. Neither a match nor an absence determines authorization in another jurisdiction. The warning lists have their own check dates. If their file cannot load, the page explicitly marks that part unavailable. The operator search counts entities once per matching authority, so the figures can overlap. The selected authority shows its own observation date and identifies any retained register after a failed collection.

For the four additional North American directories, run `python collectors/north_america.py aglc`, substituting `mgcb`, `ngc` or `njccc` as needed. The weekly workflow runs each independently through `scripts/refresh.py`. It retains the previous dated snapshot on a failed download, ambiguous parse, duplicate, empty response or drop greater than 25%. Investigate drops against the official directory. If verified, save the previous file outside the checkout before collecting a replacement and review the diff before publication. Run the build, unit tests, browser checks and `python scripts/check_pages.py` above before pushing to main. The scheduled workflow records each successful check in `data/status.json` under `source_checks` and lists stale sources in `failed_sources`.

The source definitions and parsers live in `collectors/north_america.py`. Only regulator and public directory links are clickable. Published gambling hosts are plain search text. Keep each row’s actual scope when extending a parser. Never count site cards as separate licences, infer an issue date from an observation or assume a shared brand proves ownership. Review the jurisdiction group in `scripts/register_views.py` when adding a Canadian source.

[UK Remote Gaming Duty](https://coolcode.ca/gamblingregulatorwatch/remote-gaming-duty/) compares two fixed periods, independent of weekly licence checks. Review HMRC Notice 455a and Finance Act 2026 section 86 using the links on the page. Builds warn after 180 days and the next published page marks the review due. Update the assumptions and dates in `scripts/duty.py`, the rates in `web/duty-model.mjs` and labels in `web/duty.mjs` together if the rules change. Recheck tests and examples before advancing `reviewed` in `config/duty.json`. Each preset lists a label and three whole-pound values for stakes, qualifying prizes and eligible losses carried in. The first opens by default. Run the checks above, including `python scripts/check_pages.py` after the build, then publish through the main branch workflow.

The [regulator revenue comparison](https://coolcode.ca/gamblingregulatorwatch/regulator-revenue/) uses two annual periods per regulator. Check new annual reports independently of register refreshes. In `config/regulator-revenue.json`, replace both columns together using the newer report’s comparatives, convert thousands to whole local units and check totals, coverage, source anchors, special rules and narrative. Keep any published discrepancy explicit (see Malta 2024). Update `checked` after review. The build checks reconciliation and emits a GitHub warning after 365 days without review. It does not fetch new accounts. Run the same tests and publication steps as for fees.

The [licence fee comparison](https://coolcode.ca/gamblingregulatorwatch/licence-fees/) is a dated manual review, independent of the Friday register checks. Review each official schedule linked in `config/licence-fees.json`, including effective dates, eligibility and exceptions. Update the amounts, worked example, source and that authority’s `checked` date only after verification. Change `presets` to add examples. The first value opens on load. Alberta, Michigan, Nevada and New Jersey count years from first approval at unchanged rates. Check Alberta’s operator registration separately from revenue sharing, Michigan’s issuance and later annual amounts, Nevada’s two-year January start and New Jersey’s statutory floors, credited deposit and annual responsible gaming charge. Review secondary links in `references` alongside each primary schedule. Malta’s marginal slices store widths in euros and rates in basis points. Great Britain’s bands store inclusive lower bounds, labels, application and ordinary annual fees in pounds. Keep superseded schedules distinguishable when showing a transition. Add a calculation in `web/fee-model.mjs` and boundary tests for new rules. Run the test and build commands above, inspect the source links, then publish via main and sync the catalogue as described in AGENTS.md. The build links covered regulator and licence profiles and includes the comparison in the child sitemap. Inputs stay in the browser. No company payment or jurisdiction revenue is inferred. The Curaçao illustration updates with the saved roster. It selects “Indefinite” in the roster status, including where the certificate has a different field, counts distinct licence numbers by B2C or B2B scope and applies one full annual fee per number. Recheck the scope and status mapping if the collector changes.

Regulator IDs live in `config/regulators.json`. Add the source definition, reviewed receipts and importer together. Use the exact legal name in each underlying document. Keep publication, observation, decision, effective and expiry dates separate. Store confirmed name variations with independent official receipts in `sources/identities.json`. Add a corroborated jurisdiction pair to `config/foreign-matches.json` with evidence from both authorities. Business names in search results are navigation aids.

The opening register picker derives counts and source dates from the selected authority. Its charts open on the authority profile. Tobique groups listed expiries by month and class; a holder can have both B2B and B2C entries. Curaçao groups explicit roster expiry dates by year and keeps entries with no listed date separate. The Netherlands uses the published end of each permission term. Expand a year on either profile to inspect every included holder, status and source. Great Britain's activity end dates describe a separate event and are excluded from expiry charts. For other sources without a per-licence expiry field, the authority profile describes the available records. Curaçao operator timelines preserve separate issue, expiry, action and register dates. The homepage links matching `use_cases` from `tool.json` and includes those named profiles in the sitemap when their underlying records are present.

Set `eligible` explicitly on an action after verifying its outcome. Reuse its `case_id` across all stages of a proceeding. Set `foreign_penalty` only on qualifying sanctions. Give a current licence observation its `date_basis`, any earlier official `status_as_of`, and its activity/scope. Supplier-only licences are excluded from an operating-licence finding. Include start and end dates for measured intervals only when the source supports both. Keep source-language receipts with every observation.

The build creates static paths under `records/` for the named entities. The child sitemap selects the directory, authority profiles and profiles with enforcement or cross-register evidence. Filter queries and alternate spellings use the same profile. The hub's root sitemap can discover new eligible results after its initial project registration.

Search terms and filters are processed in the browser. The live CoolCode deployment uses the shared aggregate tool counter. See the operator's source record to verify a specific question or report a correction through the site's issue link.

The Friday source refresh checks the official Malta and Tobique warning lists independently. On a failed download or layout change, the previous list retains its original check date. The search runs locally over those saved lists.

The operator directory filters legal names, licence references and authorities locally. The Malta page includes the same search within its selected records. Company profiles show separate source check dates, retained data warnings and official register links.
