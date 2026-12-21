# Hand check of the 15 auto-researched companies (21 Dec 2026)

The research job added 15 companies on 20 Dec 2026. A person-level check was then done by hand
against company pages and recent news. Corrections are in `data/accounts.json`, and every executive
checked here carries `"hand_checked": true` and `"checked": "2026-12-21"`.

## Corrections and confirmations

| Company | Executive | Finding | Source |
|---|---|---|---|
| Cochlear | CEO Dig Howitt | Still CEO, but retiring 1 Jul 2027; Anthony Bishop (President EMEA) named successor on 17 Dec 2026. The weekly brief now says so. | [Grafa, 17 Dec 2026](https://grafa.com/en/news/australia/cochlear-names-anthony-bishop-ceo-from-july-2027) |
| Macquarie Group | CEO Greg Ward, CFO Frank Kwok, CRO Andrew Cassidy | Confirmed on Macquarie's Executive Committee page | [macquarie.com](https://macquarie.com/au/en/about/company/executive-committee.html) |
| Macquarie Group | CTO David Tough, CIO Tony Graham | Not on the Executive Committee page (technology sits under the COO, Nicole Sorbara). Downgraded to **verify**. | [macquarie.com](https://macquarie.com/au/en/about/company/executive-committee.html) |
| Fonterra | CEO Richard Allen | Confirmed (replaced Miles Hurrell, Apr 2026) | [fonterra.com](https://www.fonterra.com/nz/en/our-stories/media/fonterra-names-richard-allen-as-new-ceo.html) |
| Fonterra | CFO Ronald Kumar | Confirmed, effective 7 Dec 2026 (announced 30 Nov 2026) | [fonterra.com](https://www.fonterra.com/nz/en/our-stories/media/fonterra-appoints-chief-financial-officer-2026.html) |
| QBE | CEO Australia Pacific Jonathan Groves | Confirmed (succeeded Sue Houghton) | [qbe.com](https://www.qbe.com/newsroom/news/qbe-appoints-jonathan-groves-ceo-auspac) |
| NAB | CFO Inder Singh | Confirmed | [nab.com.au](https://www.nab.com.au/about-us/executive-leadership-team/inder-singh) |
| ANZ | Group CIO Donald Patra | Confirmed | [anz.com](https://www.anz.com/shareholder/centre/about/executive-committee/donald-patra/) |
| Ramsay Health Care | Dr John Doulis | Confirmed as Group Executive Technology & Digital | [ramsayhealth.com](https://www.ramsayhealth.com/en/about/john-doulis/) |
| Wesfarmers | Leah Balter | Confirmed as Executive General Manager, OneDigital (since Aug 2025) | [wesfarmers.com.au](https://www.wesfarmers.com.au/who-we-are/leadership-team/profile/leah-balter) |
| Coles Group | Matt Swindells | COO acting as interim technology lead after CTO Mike Sackman's departure; title corrected, status **verify** until a permanent CTO is named | [iTnews](https://www.itnews.com.au/news/coles-group-cto-is-leaving-after-a-year-624240) |
| Sonic Healthcare | Matthias Hansen | Only third-party directories found; downgraded to **verify** | — |

## Not re-checked one by one

The other CEOs and CFOs (Suncorp, IAG, Medibank, Westpac, Telstra, Wesfarmers, Coles, Ramsay, Sonic)
match what is publicly known and link to the companies' own leadership pages, but were not re-fetched
today. CISOs and second-line roles marked **verify** came from trade press and should be confirmed before
any outreach. Company totals (employees, revenue) link to annual reports and were not re-derived.

## What this taught the tool

- Leadership changes are the most common error in automated research: re-check CEO and CFO whenever
  a `new_exec` signal lands (now in `context/rules.md`).
- An announced successor is not the current executive: show both, with dates.
- A name on a third-party directory alone is **verify**, never **confirmed**.
