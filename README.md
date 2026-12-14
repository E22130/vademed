# VadeMed

Free medical-research reader. A GitHub Action fetches new papers every day (PubMed + medRxiv), saves them to `data/papers.json`, and publishes the site with GitHub Pages. No server, no login, no cost.

## Set up (about 10 minutes, once)
1. On github.com click **New repository**. Name it `vademed`, choose **Public**, create it.
2. Unzip this folder. In the new repository click **Add file > Upload files** and drag in everything inside the folder (`index.html`, `data`, `scripts`, `README.md`). Commit.
3. The hidden `.github` folder may not drag in. If it is missing: **Add file > Create new file**, type `.github/workflows/update.yml` as the name, paste the contents of that file from this folder, and commit.
4. Open **Settings > Pages**. Under **Source** choose **GitHub Actions**.
5. Open the **Actions** tab, click **Update VadeMed**, then **Run workflow**. The first run takes a few minutes.
6. Your site is at `https://YOUR-USERNAME.github.io/vademed/`. After this it updates itself every day.

## Optional
- **Faster PubMed access:** get a free NCBI API key (NCBI account > Settings), then in the repository go to Settings > Secrets and variables > Actions and add a secret named `NCBI_API_KEY`.
- **Run it on your own computer:** `python scripts/fetch.py` (Python 3.9+, nothing to install).

## Good to know
- Papers are tagged to specialties by MeSH terms plus keywords, so some papers land in a wrong or extra specialty. Tagging will be refined.
- "Open access" currently means a free full-text copy exists on PubMed Central. The PDF viewer (Stage 4) will check the exact licence.
- Summaries are picked from each abstract's method, result and conclusion sentences. They are not written by AI.
- Abstracts belong to their publishers. VadeMed shows them for education and links to the source.
- Papers stay for 21 days, then drop off. Saved papers are kept in your own browser and never expire.
