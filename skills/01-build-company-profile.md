# Skill 01 · Build company profile (Layer 1b)

**Input:** company name. **Output:** `accounts/<slug>/company.md` and a new entry in `data/accounts.json`.

1. Check `context/verticals.md`: is the vertical a priority and does it meet the size rule? If not, stop and say why.
2. Collect, with source URL + date for each:
   - Legal name and **ABN** (ABR lookup or the company's own disclosures)
   - **Employees in ANZ** and globally; revenue (latest reported)
   - **Head office in Australia**, **regional HQ** (APAC/ANZ) and **global HQ**
   - Business segments, stated strategy priorities (annual report, investor day)
   - Is it already a public OpenAI customer? Any **incumbent AI vendor**?
3. Score **Fit** (vertical 0–25, size 0–25, AI maturity 0–25, regulatory complexity 0–25) and record the reasoning.
4. Add the account to `data/accounts.json` with `departments` (illustrative splits are fine; mark them as assumptions).
5. Run skill 02, then skill 03.
