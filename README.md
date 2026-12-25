# VadeyMed

Free medical-research reader. A GitHub Action fetches new papers every day (PubMed + medRxiv), saves them to `data/papers.json`, and publishes the site with GitHub Pages. No server, no login, no cost.

## Set up (about 10 minutes, once)
1. On github.com click **New repository**. Name it `vademed`, choose **Public**, create it.
2. Unzip this folder. In the new repository click **Add file > Upload files** and drag in everything inside the folder (`index.html`, `data`, `scripts`, `README.md`). Commit.
3. The hidden `.github` folder may not drag in. If it is missing: **Add file > Create new file**, type `.github/workflows/update.yml` as the name, paste the contents of that file from this folder, and commit.
4. Open **Settings > Pages**. Under **Source** choose **GitHub Actions**.
5. Open the **Actions** tab, click **Update VadeyMed**, then **Run workflow**. The first run takes a few minutes.
6. Your site is at `https://YOUR-USERNAME.github.io/vademed/`. After this it updates itself every day.

## Optional
- **Faster PubMed access:** get a free NCBI API key (NCBI account > Settings), then in the repository go to Settings > Secrets and variables > Actions and add a secret named `NCBI_API_KEY`.
- **Run it on your own computer:** `python scripts/fetch.py` (Python 3.9+, nothing to install).

## Good to know
- Papers are tagged to specialties by MeSH terms plus keywords, so some papers land in a wrong or extra specialty. Tagging will be refined.
- "Open access" currently means a free full-text copy exists on PubMed Central. The PDF viewer (Stage 4) will check the exact licence.
- Summaries are picked from each abstract's method, result and conclusion sentences. They are not written by AI.
- Abstracts belong to their publishers. VadeyMed shows them for education and links to the source.
- Papers stay for 21 days, then drop off. Saved papers are kept in your own browser and never expire.

## News, the update button and the top story
- The home page's **Top story** is the biggest medicine news, not the newest paper. Every daily run reads headlines from WHO, FDA, STAT, MedPage Today, BBC Health, NPR Health, ScienceDaily and Medical Xpress. A story scores higher when it comes from an authoritative source, when several outlets report it (shown as "Reported by N outlets") and when it is recent. This is an automatic guess, not an editor's judgement.
- **Choose the top story yourself:** create a file `data/pinned.json` in the repository containing
  `{"title": "Headline", "url": "https://...", "summary": "One or two sentences", "source": "Where it is from"}`
  and it replaces the automatic pick until you delete the file.
- Feeds the pipeline cannot read are skipped and listed in the Actions log ("feed failed"). The feed list is `FEEDS` in `scripts/fetch.py`.
- **Update button (top bar):** shows the exact time of the last update. Pressing it reloads the latest published data and then asks PubMed directly for papers newer than that. This does not change the daily schedule. News headlines only refresh on the daily run, because news sites do not allow browsers to read their feeds.
- The daily run is at about 03:17 UTC. GitHub may start it a few minutes late.
- 25 specialties are covered. Geriatrics, hematology, rheumatology, urology, ENT, anesthesiology and allergy & immunology were added; their pages fill after the next run.

## Version 0.4 (stages 3c and 4)
- **Brand:** the logo is the open-book mark (`vademed-logo.svg`) and the default accent matches it: VadeyMed teal `#0E7C91`. Change the accent in Settings > Appearance; the logo keeps its own colour. The browser-tab icon is built into `index.html`, so no extra file is needed.
- **Settings:** theme (dark, light, auto), accent colours, interface size, spacing, page width, language, reader night mode, followed specialties, hide preprints, citation style, export/import, data tools, about page.
- **Reader:** "Read paper" in a paper's panel opens the full text (from Europe PMC, open-access papers only) with an outline, find-in-paper, text size and night mode, or a PDF view. Papers without free full text show the abstract and a source link.
- **Citations:** Vancouver, APA or BibTeX from the paper panel and the saved list. Papers fetched before this update lack author data until they are refreshed by later runs.
- **Tagging:** keywords now have to appear in the paper's title (or match its MeSH topic), which should reduce papers landing in the wrong specialty.

## Version 0.5: research gap finder (stage 5)
- **Research gaps** page: ideas for undergraduate projects, ranked Easy, Medium or Hard. Easy and medium show by default. Each idea has a suggested design, PubMed counts, a "Verify on PubMed" link, up to three starter papers from the app, and buttons to copy an outline or an AI prompt. You can save ideas.
- **Signals in recent papers**: sentences from recent abstracts that mention limited evidence or ask for more research, labelled by how hard follow-up work would be.
- **How the ideas are made (no AI):** once a week the update counts PubMed papers per topic over the last 5 years, split by study type (all, randomized trials, reviews and meta-analyses, cohort / case-control / cross-sectional, papers from your country, papers from the Middle East and North Africa). A topic with many papers but thin coverage in one of those becomes an idea.
- **Your topics:** edit `scripts/topics.py` to add, remove or reword topics (keep them specific).
- **Your country:** the "local data" ideas use the line `REGION = ...` in `scripts/fetch.py` (default Egypt).
- The first run after this update takes about 10 minutes because it builds the gap data; later runs only rebuild it weekly.
- These are automatic suggestions from counts, not expert judgement. Always search PubMed and ask a supervisor.

## Version 0.6: meetings and guidelines (stage 6)
- **Meetings and guidelines** page, plus a "Coming up" and "Guideline updates" panel on every specialty page.
- The content lives in `data/guidelines.json`, which I checked by hand on 16 Dec 2026 against society pages and press releases. It is not updated automatically. To add or fix something, open the file in your repository, click the pencil icon, edit, and commit. Each meeting has `s` (specialty ids), `n` (name), `o` (organizer), `start`, `end` (YYYY-MM-DD), `w` (place) and optional `url` and `note`. Each guideline has `s`, `t` (title), `o`, `d` (YYYY-MM-DD or YYYY-MM), `chg` (a list of "what changed" bullets in your own words), `url` and `src`.
- All 25 specialties now have at least one dated meeting and at least one hand-checked guideline update (checked 19 Dec 2026). Meetings with only one entry so far: hematology (EHA), neurology (AAN), internal medicine, geriatrics, surgery and ENT. Dates for 2027 meetings that societies have not announced yet are left out rather than guessed. Most guideline entries without a DOI or PMC link open the publisher's page.
- Guideline papers found daily in PubMed also appear on the page, clearly marked as not hand-checked.
- When you update the site, upload `data/guidelines.json` into the existing `data` folder. Do not upload `data/papers.json`.

## Version 0.7: AI helper (stage 7)
- **Explain simply** (paper panel) and **This week in <specialty>** (top of each specialty page). Pick your level (early years, clinical years, intern/resident) and the explanation language (English, Arabic or the interface language).
- **Free by default:** with no key, both buttons give a ready prompt to copy into Claude or ChatGPT. The weekly digest also lists the week's top papers with their key points.
- **Optional key:** Settings > AI helper. Choose Claude, OpenAI or Gemini, paste a key, and the buttons write the answer inside the app. The key stays in your browser and goes only to the provider you chose. Use a key with a spending limit.
- **Model names:** defaults are `claude-haiku-5-5`, `gpt-4o-mini` and `gemini-2.0-flash`. If a provider retires a name, type a current one into the Model box.
- AI text is written from abstracts only and can be wrong. The app says so under every answer.
- `data/guidelines.json` now includes the ADA Standards of Care 2027 (checked 17 Dec 2026).

## Version 0.7.1
- **Faster reader:** the full text (or PDF) starts loading as soon as you open a paper's panel, and recently opened papers are kept in memory.
- **Find free full text:** for papers with no free copy in the app, this button asks Europe PMC and OpenAlex for a legal free copy (author manuscripts, repository copies). Results are remembered in your browser.
- **Guidelines in the reader:** a guideline entry in `data/guidelines.json` can have `pmc`, `doi` or `pdf` (and `rl` for the button label). It then gets a button that opens it in the reader. Only add a DOI you have checked.
- **Specialties menu:** with the menu open, type the first letters of a specialty. It is selected as soon as the letters match only one.
- **Models:** `data/models.json` holds the suggested light model for each provider and the date it was checked. Settings > AI helper also has "Find current light models with my key", which asks the provider itself.

## Version 0.8: polish, offline, install (stage 8)
- **Find free full text, rebuilt:** it now checks by itself when you open a paper that has a DOI but no free copy, runs both lookups at once, gives up after 8 seconds per service, shows a live "looking..." message with a seconds counter, and always ends with a clear result: found (opens in the reader), a free version on another site (link), none found, or could not check. Results are remembered in your browser.
- **Install and offline:** `manifest.webmanifest`, `sw.js` and the `icons` folder make VadeyMed installable (Settings > About > Install, or the browser's install icon). Offline it shows the last saved data. **Needed once:** in `.github/workflows/update.yml`, in the step that copies files into `_site`, add the line `cp -r manifest.webmanifest sw.js icons _site/` (same indentation as the neighbouring `cp` lines), then run the workflow.
- **Android app:** after the site is installable, open pwabuilder.com, enter the site address, and choose Android to download a package. It is the same website in an app shell, so updates reach the app automatically.
- **Accessibility:** skip link, focus returns to where you were when a panel closes and is kept when it refreshes, screen-reader announcements for the free-text finder, labelled dialogs, menu state, and the keyboard shortcuts list now includes type-to-select.
- **Models:** see `data/models.json`; edit it to change the suggested light model for each provider.

## Sharing with colleagues
1. Send the site address. On a phone, open it in Chrome, then menu > Install app. On iPhone use Safari > Share > Add to Home Screen.
2. Ask them to try: open a paper, press Explain simply, save a paper, switch to Arabic, open the specialties menu and type a few letters, and open a guideline.
3. Ask them to send what felt slow, confusing or wrong, with the device and browser used, through the feedback link in Settings > About.

## Version 0.9: phone mode
- **Bottom tab bar** on phones (Home, Specialties, Saved, Research gaps, Meetings). Settings > Appearance > Phone navigation switches back to top tabs. On a computer nothing changes.
- **Compact top bar** on phones: search, an update icon and a settings icon.
- **Full-screen panels** for settings and papers, and the **Android back button closes the top panel** instead of leaving the app.
- **Reader loading:** the abstract shows straight away with a live "Downloading... N MB, N s" counter. Papers you open are kept on the phone, so reopening is instant and works offline. A small "Loaded in N s (download N s)" line at the end of each paper shows where the time went.
- **Layout fix (0.8.1):** the page could grow wider than a phone screen because of the tab row; it now always fits.
- `sw.js` was updated so the saved-paper cache survives app updates. Upload it with `index.html`.

## Version 0.9.1
- **Settings button:** tapping its label or icon now opens settings, not just the empty space in the box.
- **Paper downloads:** the app now asks Europe PMC and NCBI at the same time and uses whichever answers first, gives up after 60 seconds, and shows a clear message with **Try again** and **Try the PDF view** buttons. The line at the end of each paper says which source delivered it.
- **Fonts:** now served from the app itself (`icons/fonts`) instead of Google Fonts: faster, works offline, no flash of the wrong font. These files are copied by the same `cp -r ... icons` line you already added to the workflow.
- **Animations:** gentle fade between pages, sheets that slide up, press feedback on buttons, loading placeholders in the reader, and everything is switched off for people who turn on "reduce motion".
- **AI that works with any plan:** every Explain and Weekly digest panel now has **ChatGPT**, **Claude**, **Gemini** and **Copy prompt** buttons. They copy the prompt and open that app. ChatGPT and Claude are filled in automatically when the prompt is short enough for a link. Otherwise paste it.
- **On-device AI:** where Chrome supports its built-in model, an **On this device (free, English)** button appears. No key, no account.
- **Free Gemini key:** Settings > AI helper shows how to get one when Gemini is selected.

## Version 0.9.2
- **Phone home page in clear parts:** a switch at the top of the home page on phones chooses News (top story and more news), Your specialties (headlines from the specialties you follow), or Latest research. Specialty pages get Papers and Meetings and guidelines. Computers keep the side-by-side layout.

## Version 0.10
- **First-visit tour:** the first time someone opens VadeyMed, a guided tour circles each part of the app (search, update, specialties, home parts, Saved, Research gaps, Meetings and guidelines, a paper, Settings) with a card that says what it does, a "Step 3 of 10" counter, progress bars, Next, Back and Skip. Keyboard works too (arrow keys, Esc). People who already have saved papers or settings are not interrupted. Replay it from Settings > About > Take the tour again.
- **Meetings and guidelines:** every specialty now has verified 2027 meeting dates and 2025–2026 guideline updates, each written in short own-words points with a source link.
- **Dates:** a guideline `d` can now be a year only (`"2026"`) when the exact month is not known.
- **AI:** a **Share to app…** button (where the phone or browser offers sharing) sends the full prompt to any AI app you have installed, and **Settings > AI helper > Other** works with any OpenAI-compatible service (for example OpenRouter or Groq) using its address, a key and a model name.



## 0.11
Loading state instead of sample data; scroll lock behind menus; phone width fix; tab strip; specialty list in alphabetical columns; page transitions.

## 0.12
Fixed text not wrapping (class clash), phone PDF width, PubMed topic search, mixed latest feed, source link moved up.

## 0.13
Ask about these papers: after a topic search, answers come only from the retrieved abstracts, with numbered citations. Uses your AI key (or Chrome on-device).

## 0.14
Vadey: shared assistant via a Cloudflare Worker (worker.js, Workers AI binding named AI). Put the Worker address in data/assistant.json, then run the workflow.

## 0.15
Daily job also writes data/lite.json and data/abs.json (generated at each run, not uploaded). The page falls back to papers.json.

## 0.16
Preview buttons redesigned; Explain simply runs in one tap using saved level/language; Markdown rendering; Worker address accepted with or without https://.

## 0.17
Renamed to VadeyMed (address unchanged). Floating Vadey assistant answering from MedlinePlus, StatPearls summaries and PubMed reviews (Wikipedia only as a fallback).

## 0.18
Vadey also reads FDA drug labels (openFDA) and open-access full text (Europe PMC). Continue-where-you-stopped button, New markers, followed topics, notes on saved papers, study appraisal.

## 0.19
Fixed Home crashing after following a topic; removed the continue button; Vadey searches with its own keywords across PubMed, Europe PMC, StatPearls, MedlinePlus, FDA labels and EMA (data/ema.json, built by the daily job).

## 0.19.1
Fixed a second name clash: topic-search Ask buttons and the ChatGPT/Claude/Gemini buttons triggered each other.

## 0.20
Topic search: guidelines and reviews (last 5 years, any year if too few) above the newest papers. Vadey prefers recent evidence. Older dates show the year.
