#!/usr/bin/env python3
"""VadeyMed daily pipeline: PubMed + medRxiv -> data/papers.json (standard library only)."""
import datetime as dt, email.utils, hashlib, html, json, math, os, re, sys, time
import urllib.parse, urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from topics import TOPICS
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("VADEMED_OUT") or os.path.join(ROOT, "data", "papers.json")
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
API_KEY = os.environ.get("NCBI_API_KEY", "")
EMAIL = os.environ.get("NCBI_EMAIL", "")
WINDOW = int(os.environ.get("WINDOW_DAYS", "7"))   # how far back each run looks
KEEP_DAYS = 21                                      # how long papers stay in the app
DELAY = 0.12 if API_KEY else 0.4                    # NCBI allows 3 requests/s (10 with a key)
N_HIGH, N_REVIEW, N_PREPRINT = 20, 6, 6             # per specialty, per run

# specialty -> (MeSH major topics, title/abstract keywords). Keywords catch brand-new records
# that PubMed has not indexed with MeSH yet.
SPEC = {
 "cardiology": (["Cardiovascular Diseases"], ["heart failure", "myocardial infarction", "atrial fibrillation", "cardiovascular", "coronary"]),
 "oncology": (["Neoplasms"], ["cancer", "carcinoma", "tumor", "chemotherapy", "immunotherapy"]),
 "neurology": (["Nervous System Diseases"], ["stroke", "epilepsy", "multiple sclerosis", "dementia", "Parkinson"]),
 "infectious": (["Infections", "Communicable Diseases"], ["infection", "antimicrobial", "sepsis", "HIV", "tuberculosis"]),
 "endocrinology": (["Endocrine System Diseases", "Diabetes Mellitus"], ["diabetes", "thyroid", "obesity", "insulin"]),
 "pediatrics": (["Pediatrics"], ["children", "pediatric", "infant", "neonatal", "adolescent"]),
 "internal": (["Internal Medicine"], ["hypertension", "hospitalized adults", "primary care"]),
 "surgery": (["General Surgery", "Surgical Procedures, Operative"], ["surgery", "postoperative", "laparoscopic", "surgical"]),
 "obgyn": (["Pregnancy Complications", "Obstetrics", "Gynecology"], ["pregnancy", "preeclampsia", "cesarean", "preterm birth", "endometriosis"]),
 "psychiatry": (["Mental Disorders"], ["depression", "schizophrenia", "anxiety", "bipolar", "psychotherapy"]),
 "ophthalmology": (["Eye Diseases"], ["glaucoma", "retina", "cataract", "macular", "myopia"]),
 "radiology": (["Radiology", "Diagnostic Imaging"], ["MRI", "computed tomography", "radiograph", "ultrasound"]),
 "emergency": (["Emergency Medicine", "Critical Care", "Critical Illness"], ["intensive care", "cardiac arrest", "mechanical ventilation", "trauma", "emergency department"]),
 "dermatology": (["Skin Diseases"], ["psoriasis", "atopic dermatitis", "melanoma", "acne"]),
 "gastro": (["Digestive System Diseases"], ["inflammatory bowel", "cirrhosis", "hepatitis", "colonoscopy", "Crohn"]),
 "nephrology": (["Kidney Diseases"], ["chronic kidney disease", "dialysis", "nephropathy", "kidney transplant"]),
 "pulmonology": (["Respiratory Tract Diseases"], ["asthma", "COPD", "pneumonia", "pulmonary"]),
 "orthopedics": (["Musculoskeletal Diseases", "Orthopedic Procedures"], ["fracture", "arthroplasty", "osteoarthritis", "osteoporosis", "rheumatoid"]),

 "geriatrics": (["Geriatrics", "Frailty", "Geriatric Assessment"], ["older adults", "frailty", "falls", "sarcopenia", "nursing home"]),
 "hematology": (["Hematologic Diseases"], ["anemia", "leukemia", "lymphoma", "thrombosis", "sickle cell", "hemophilia"]),
 "rheumatology": (["Rheumatic Diseases"], ["rheumatoid arthritis", "lupus", "gout", "spondyloarthritis", "vasculitis"]),
 "urology": (["Urologic Diseases", "Urology"], ["prostate", "urinary", "bladder", "kidney stone", "urolithiasis"]),
 "ent": (["Otorhinolaryngologic Diseases"], ["hearing loss", "sinusitis", "tonsillectomy", "otitis", "laryngeal"]),
 "anesthesiology": (["Anesthesiology", "Anesthesia"], ["anesthesia", "anaesthesia", "analgesia", "nerve block", "perioperative"]),
 "allimm": (["Hypersensitivity", "Immune System Diseases"], ["allergy", "anaphylaxis", "food allergy", "immunodeficiency", "urticaria"]),
}
# medRxiv subject area -> specialty
MX = {"cardiovascular medicine": "cardiology", "oncology": "oncology", "neurology": "neurology",
      "infectious diseases": "infectious", "endocrinology": "endocrinology", "pediatrics": "pediatrics",
      "surgery": "surgery", "obstetrics and gynecology": "obgyn", "psychiatry and clinical psychology": "psychiatry",
      "ophthalmology": "ophthalmology", "radiology and imaging": "radiology", "emergency medicine": "emergency",
      "intensive care and critical care medicine": "emergency", "dermatology": "dermatology",
      "gastroenterology": "gastro", "nephrology": "nephrology", "respiratory medicine": "pulmonology",
      "orthopedics": "orthopedics", "primary care research": "internal", "geriatric medicine": "geriatrics", "hematology": "hematology", "rheumatology": "rheumatology", "urology": "urology", "otolaryngology": "ent", "anesthesia": "anesthesiology", "allergy and immunology": "allimm"}
HIGH = ('("Randomized Controlled Trial"[pt] OR "Meta-Analysis"[pt] OR "Systematic Review"[pt] '
        'OR "Practice Guideline"[pt] OR "Guideline"[pt])')


def get(url, params=None, tries=3):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "VadeyMed/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # network hiccup: wait and retry
            print("retry", i + 1, url[:90], e, file=sys.stderr)
            time.sleep(2 * (i + 1))
    return None


def base():
    p = {"tool": "vademed"}
    if EMAIL: p["email"] = EMAIL
    if API_KEY: p["api_key"] = API_KEY
    return p


def search(term, n):
    raw = get(EUTILS + "esearch.fcgi", {**base(), "db": "pubmed", "term": term, "retmode": "json",
                                        "retmax": n, "datetype": "edat", "reldate": WINDOW, "sort": "pub_date"})
    try:
        return json.loads(raw)["esearchresult"]["idlist"]
    except Exception:
        return []


def clip(s, n):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def sentences(t):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", t) if len(x.strip()) > 25]


def key_points(secs):
    """Free, no-AI summary: pick the method, result and conclusion sentences of the abstract."""
    d = {(lab or "").upper(): txt for lab, txt in secs}
    pick = []
    def first(words):
        for k, v in d.items():
            if any(w in k for w in words):
                return sentences(v)[:1]
        return []
    if any(d):
        pick += first(["METHOD", "DESIGN", "PARTICIPANT", "PATIENT", "SETTING"])
        pick += first(["RESULT", "FINDING"])
        pick += first(["CONCLUSION", "INTERPRETATION"])
    if not pick:
        ss = sentences(" ".join(t for _, t in secs))
        hits = [s for s in ss if re.search(r"\d|signific|associated|reduc|increas|improv|conclude", s, re.I)]
        pick = ss[:1] + hits[:2]
    out = []
    for s in pick:
        s = clip(s, 260)
        if s not in out: out.append(s)
    return out[:3]


def kind(types):
    t = set(types)
    if t & {"Practice Guideline", "Guideline"}: return "guide"
    if "Meta-Analysis" in t: return "meta"
    if "Randomized Controlled Trial" in t: return "trial"
    if t & {"Systematic Review", "Review"}: return "review"
    return None


def parse_pubmed(xml_bytes):
    out = []
    for art in ET.fromstring(xml_bytes).findall("PubmedArticle"):
        pmid = art.findtext("MedlineCitation/PMID")
        a = art.find("MedlineCitation/Article")
        if not pmid or a is None: continue
        title = "".join(a.find("ArticleTitle").itertext()).strip() if a.find("ArticleTitle") is not None else ""
        secs = [(x.get("Label"), "".join(x.itertext()).strip()) for x in a.findall("Abstract/AbstractText")]
        types = [x.text for x in a.findall("PublicationTypeList/PublicationType") if x.text]
        y = kind(types)
        if not (title and secs and y): continue
        ids = {i.get("IdType"): (i.text or "").strip() for i in art.findall("PubmedData/ArticleIdList/ArticleId")}
        h = art.find("PubmedData/History/PubMedPubDate[@PubStatus='pubmed']")
        try:
            date = "%04d-%02d-%02d" % (int(h.findtext("Year")), int(h.findtext("Month")), int(h.findtext("Day")))
        except Exception:
            date = dt.date.today().isoformat()
        abstract = " ".join((l.capitalize() + ": " if l else "") + t for l, t in secs)
        au = []
        for x in a.findall("AuthorList/Author"):
            ln, ini = x.findtext("LastName"), x.findtext("Initials")
            if ln: au.append(ln + (" " + ini if ini else ""))
            elif x.findtext("CollectiveName"): au.append(x.findtext("CollectiveName"))
        out.append({"id": "pm" + pmid, "pmid": pmid, "t": title, "j": a.findtext("Journal/Title") or "",
                    "date": date, "y": y, "o": bool(ids.get("pmc")), "k": key_points(secs),
                    "a": clip(abstract, 1500), "doi": ids.get("doi", ""), "pmc": ids.get("pmc", ""),
                    "au": au[:6], "nau": len(au), "ja": a.findtext("Journal/ISOAbbreviation") or "",
                    "vol": a.findtext("Journal/JournalIssue/Volume") or "", "iss": a.findtext("Journal/JournalIssue/Issue") or "",
                    "pg": a.findtext("Pagination/MedlinePgn") or a.findtext("ELocationID") or "",
                    "yr": a.findtext("Journal/JournalIssue/PubDate/Year") or date[:4],
                    "url": "https://pubmed.ncbi.nlm.nih.gov/%s/" % pmid})
    return out


def pubmed():
    wanted = {}
    for sid, (mesh, kws) in SPEC.items():
        topic = " OR ".join(['"%s"[MeSH Major Topic]' % m for m in mesh] + ['"%s"[ti]' % k for k in kws])
        for term, n in ((f"(({topic}) AND {HIGH} AND hasabstract)", N_HIGH),
                        (f'(({topic}) AND "Review"[pt] AND hasabstract) NOT {HIGH}', N_REVIEW)):
            for pid in search(term, n):
                if sid not in wanted.setdefault(pid, []): wanted[pid].append(sid)
            time.sleep(DELAY)
    ids, found = list(wanted), {}
    for i in range(0, len(ids), 100):
        raw = get(EUTILS + "efetch.fcgi", {**base(), "db": "pubmed", "id": ",".join(ids[i:i + 100]), "retmode": "xml"})
        if raw:
            try:
                for it in parse_pubmed(raw):
                    it["ss"] = wanted.get(it["pmid"], [])
                    found[it["id"]] = it
            except ET.ParseError as e:
                print("bad XML", e, file=sys.stderr)
        time.sleep(DELAY)
    return found


def _mx_authors(s):
    out = []
    for x in (s or "").split(";"):
        ln, _, ini = x.strip().partition(",")
        ini = re.sub(r"[^A-Za-z]", "", ini)
        if ln.strip(): out.append(ln.strip() + (" " + ini if ini else ""))
    return out


def medrxiv():
    end = dt.date.today(); start = end - dt.timedelta(days=WINDOW)
    rows, cur = {}, 0
    for _ in range(8):
        raw = get(f"https://api.biorxiv.org/details/medrxiv/{start}/{end}/{cur}/json")
        try:
            col = json.loads(raw).get("collection") or []
        except Exception:
            break
        for r in col:
            if r.get("doi") and int(r.get("version") or 1) >= int((rows.get(r["doi"]) or {}).get("version") or 0):
                rows[r["doi"]] = r
        if len(col) < 100: break
        cur += 100; time.sleep(0.5)
    per, found = {}, {}
    for r in sorted(rows.values(), key=lambda r: r.get("date", ""), reverse=True):
        sid = MX.get((r.get("category") or "").strip().lower())
        abstract = (r.get("abstract") or "").strip()
        if not sid or not abstract or per.get(sid, 0) >= N_PREPRINT: continue
        per[sid] = per.get(sid, 0) + 1
        doi = r["doi"]; ver = r.get("version") or 1
        found["mx" + hashlib.md5(doi.encode()).hexdigest()[:10]] = {
            "id": "mx" + hashlib.md5(doi.encode()).hexdigest()[:10], "t": clip(r.get("title", ""), 300), "j": "medRxiv (preprint)",
            "date": r.get("date", dt.date.today().isoformat()), "y": "pre", "o": True,
            "k": key_points([(None, abstract)]), "a": clip(abstract, 1500), "doi": doi, "ss": [sid],
            "au": _mx_authors(r.get("authors", ""))[:6], "nau": len(_mx_authors(r.get("authors", ""))), "ja": "medRxiv", "yr": (r.get("date") or "")[:4],
            "url": "https://doi.org/" + doi, "pdf": f"https://www.medrxiv.org/content/{doi}v{ver}.full.pdf"}
    return found


# ---- news: headlines from reputable outlets; the biggest story is picked by authority, coverage and recency ----
NEWS_DAYS = 5
# (name, feed address, authority 1-3). A feed that fails is skipped and reported in the log.
FEEDS = [
    ("WHO", "https://www.who.int/rss-feeds/news-english.xml", 3),
    ("FDA", "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml", 3),
    ("STAT", "https://www.statnews.com/feed/", 2),
    ("MedPage Today", "https://www.medpagetoday.com/rss/headlines.xml", 2),
    ("BBC Health", "http://feeds.bbci.co.uk/news/health/rss.xml", 2),
    ("NPR Health", "https://feeds.npr.org/1128/rss.xml", 2),
    ("ScienceDaily", "https://www.sciencedaily.com/rss/health_medicine.xml", 1),
    ("Medical Xpress", "https://medicalxpress.com/rss-feed/breaking/", 1),
]
STOP = set("that with from this will have after about their they were been into than more over also says said study new news health could first among between during".split())


def _text(el, *names):
    for ch in el:
        if ch.tag.split("}")[-1] in names and (ch.text or "").strip():
            return ch.text.strip()
    return ""


def _link(el):
    for ch in el:
        if ch.tag.split("}")[-1] == "link":
            h = ch.get("href")
            if h and ch.get("rel", "alternate") == "alternate": return h
            if (ch.text or "").strip(): return ch.text.strip()
    return ""


def _when(s):
    try:
        d = email.utils.parsedate_to_datetime(s)
    except Exception:
        try:
            d = dt.datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None: d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)


def parse_feed(raw, src, tier):
    out = []
    for el in ET.fromstring(raw).iter():
        if el.tag.split("}")[-1] not in ("item", "entry"): continue
        title = html.unescape(re.sub(r"<[^>]+>", "", _text(el, "title"))).strip()
        when = _when(_text(el, "pubDate", "published", "updated", "date"))
        url = _link(el)
        if not (title and url.startswith("http") and when): continue
        summ = html.unescape(re.sub(r"<[^>]+>", " ", _text(el, "description", "summary", "content")))
        out.append({"title": title, "url": url, "src": src, "tier": tier, "w": when,
                    "date": when.strftime("%Y-%m-%dT%H:%M:%SZ"), "sum": clip(summ, 300)})
    return out


def toks(s):
    return {w for w in re.findall(r"[a-z0-9]{4,}", s.lower()) if w not in STOP}


def similar(a, b):
    i = len(a & b)
    return i >= 3 or (i > 0 and i / len(a | b) >= 0.4)


def fetch_news():
    items = []
    for src, url, tier in FEEDS:
        raw = get(url, tries=2)
        if not raw:
            print("feed failed:", src, file=sys.stderr); continue
        try:
            got = parse_feed(raw, src, tier)
        except Exception as e:
            print("feed unreadable:", src, e, file=sys.stderr); continue
        print("news", src, len(got), "items"); items += got
        time.sleep(0.3)
    now = dt.datetime.now(dt.timezone.utc)
    items = [i for i in items if dt.timedelta(0) <= now - i["w"] <= dt.timedelta(days=NEWS_DAYS) or (i["w"] > now and (i["w"] - now) < dt.timedelta(hours=1))]
    for i in items: i["tk"] = toks(i["title"])
    for i in items:
        outlets = {j["src"] for j in items if j is not i and j["src"] != i["src"]
                   and abs((j["w"] - i["w"]).days) <= 3 and similar(i["tk"], j["tk"])}
        i["cov"] = 1 + len(outlets)
        age = max(0, (now - i["w"]).total_seconds() / 86400)
        i["score"] = round(i["tier"] * 2 + i["cov"] * 3 + max(0, 3 - age), 2)
    items.sort(key=lambda i: i["score"], reverse=True)
    kept = []
    for i in items:                       # keep one item per story
        if any(similar(i["tk"], k["tk"]) for k in kept): continue
        kept.append(i)
        if len(kept) >= 30: break
    for i in kept:
        low = i["title"].lower()
        i["ss"] = [sid for sid, (mesh, kws) in SPEC.items() if any(k.lower() in low for k in kws)][:3]
        i["id"] = "nw" + hashlib.md5(i["url"].encode()).hexdigest()[:10]
        del i["w"], i["tk"]
    return kept


# ---- research gap finder: counts papers per topic and study design, then flags thin areas ----
REGION = os.environ.get("GAP_REGION", "Egypt")   # country the "local data" ideas are about
GAPS_DAYS = 7          # gap data is recomputed about once a week
MENA = ["Egypt", "Saudi Arabia", "Jordan", "Iraq", "Iran", "Lebanon", "Morocco", "Tunisia", "Algeria", "United Arab Emirates", "Qatar", "Kuwait", "Oman", "Turkey"]
DESIGN = {"local": "Cross-sectional study or retrospective chart review", "scope": "Scoping review (narrative synthesis)",
          "sr": "Systematic review, with or without meta-analysis", "obs": "Prospective cohort or case-control study",
          "trial": "Randomized controlled trial"}


def count(term):
    for attempt in range(3):
        raw = get(EUTILS + "esearch.fcgi", {**base(), "db": "pubmed", "term": term, "retmode": "json", "retmax": 0})
        try:
            return int(json.loads(raw)["esearchresult"]["count"])
        except Exception:                      # includes PubMed's polite "rate limit exceeded" reply
            time.sleep(2 * (attempt + 1))
    return None


def topic_counts(topic):
    y = dt.date.today().year
    b = '("%s"[tiab]) AND %d:%d[dp]' % (topic, y - 4, y)
    qs = {"tot": b,
          "rct": b + ' AND "Randomized Controlled Trial"[pt]',
          "sr": b + ' AND ("Meta-Analysis"[pt] OR "Systematic Review"[pt])',
          "obs": b + ' AND ("Cohort Studies"[MeSH Terms] OR "Case-Control Studies"[MeSH Terms] OR "Cross-Sectional Studies"[MeSH Terms])',
          "eg": b + ' AND "%s"[ad]' % REGION,
          "me": b + " AND (" + " OR ".join("%s[ad]" % c for c in MENA) + ")"}
    out = {}
    for k, q in qs.items():
        out[k] = count(q); time.sleep(DELAY)
        if out[k] is None: return None, b
    return out, b


def make_gaps(sid, topic, c, b):
    tot = c["tot"]
    if tot < 150: return []                    # too little research to call anything a gap
    T = topic[0].upper() + topic[1:]
    out = []
    def add(kind, diff, title, why, score, q):
        out.append({"id": hashlib.md5((sid + topic + kind).encode()).hexdigest()[:8], "s": sid, "tp": topic, "k": kind, "d": diff,
                    "t": title, "w": why, "n": c, "sc": round(score, 2), "q": q})
    L = math.log10(tot)
    share = c["eg"] / tot
    if share < 0.01:
        add("local", "easy", "%s: prevalence, risk factors and outcomes in %s (hospital-based study)" % (T, REGION),
            "%d papers from institutions in %s in the last 5 years, against %s worldwide (%.2f%%)." % (c["eg"], REGION, format(tot, ","), share * 100),
            L * (1 - min(1, share * 50)), b + ' AND "%s"[ad]' % REGION)
    r = c["sr"] / tot
    if r < 0.03:
        why = "%s papers in the last 5 years but only %d systematic reviews or meta-analyses." % (format(tot, ","), c["sr"])
        add("scope", "easy", "%s: a scoping review of recent evidence" % T, why, L * (1 - r / 0.03) * 0.9,
            b + ' AND ("Meta-Analysis"[pt] OR "Systematic Review"[pt])')
        add("sr", "medium", "%s: a systematic review and meta-analysis" % T, why, L * (1 - r / 0.03),
            b + ' AND ("Meta-Analysis"[pt] OR "Systematic Review"[pt])')
    o = c["obs"] / tot
    if o < 0.12:
        add("obs", "medium", "%s: a prospective cohort or case-control study" % T,
            "Only %d cohort, case-control or cross-sectional studies among %s papers in the last 5 years." % (c["obs"], format(tot, ",")),
            L * (1 - o / 0.12), b + ' AND ("Cohort Studies"[MeSH Terms] OR "Case-Control Studies"[MeSH Terms] OR "Cross-Sectional Studies"[MeSH Terms])')
    if c["rct"] <= 3 and tot >= 300:
        add("trial", "hard", "%s: a randomized controlled trial" % T,
            "%d randomized trials among %s papers in the last 5 years." % (c["rct"], format(tot, ",")), L * 0.8,
            b + ' AND "Randomized Controlled Trial"[pt]')
    return out


def build_gaps():
    allg = []
    for sid, topics in TOPICS.items():
        found = []
        for topic in topics:
            c, b = topic_counts(topic)
            if c: found += make_gaps(sid, topic, c, b)
        found.sort(key=lambda g: g["sc"], reverse=True)
        allg += found[:14]                     # keep the 14 strongest suggestions per specialty
        print("gaps", sid, len(found))
    return allg


def _stale(stamp, days):
    try:
        return (dt.datetime.now(dt.timezone.utc) - dt.datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)).days >= days
    except Exception:
        return True


def split(folder, data):
    """lite.json (lists, no abstracts) loads first; abs.json (abstracts by id) follows."""
    lite = dict(data, papers=[{k: v for k, v in p.items() if k != "a"} for p in data["papers"]])
    for name, obj in (("lite.json", lite), ("abs.json", {str(p["id"]): p.get("a", "") for p in data["papers"]})):
        with open(os.path.join(folder, name), "w", encoding="utf8") as f:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


EMA_URL = "https://www.ema.europa.eu/en/documents/report/medicines-output-medicines_json-report_en.json"


def ema(folder, raw=None):
    """Authorised EU medicines and what they are approved for (source: European Medicines Agency)."""
    try:
        if raw is None:
            req = urllib.request.Request(EMA_URL, headers={"User-Agent": "VadeyMed"})
            raw = urllib.request.urlopen(req, timeout=60).read()
        data = json.loads(raw.decode("utf-8-sig"))
        rows = data if isinstance(data, list) else data.get("data", [])
        out = []
        for r in rows:
            text = re.sub(r"<[^>]+>|\s+", " ", r.get("therapeutic_indication") or "").strip()
            if not text or str(r.get("category") or "Human").lower() != "human":
                continue
            if str(r.get("medicine_status") or "Authorised").lower() != "authorised":
                continue
            out.append({"n": r.get("name_of_medicine") or r.get("medicine_name") or "", "s": r.get("active_substance") or "",
                        "i": text[:1400], "u": r.get("medicine_url") or ""})
        if out:
            with open(os.path.join(folder, "ema.json"), "w", encoding="utf8") as fh:
                json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
        print("EMA medicines:", len(out))
    except Exception as e:  # the site still works without it
        print("EMA feed failed:", e)


def main():
    found = {}
    for name, fn in (("PubMed", pubmed), ("medRxiv", medrxiv)):
        try:
            got = fn(); print(name, len(got), "papers"); found.update(got)
        except Exception as e:  # one source failing must not stop the others
            print(name, "failed:", e, file=sys.stderr)
    if not found:
        print("No new papers fetched from any source.", file=sys.stderr)
    try:
        with open(OUT, encoding="utf8") as f: oldj = json.load(f); old = {p["id"]: p for p in oldj["papers"]}
    except Exception:
        oldj, old = {}, {}
    old.update(found)
    cut = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    papers = sorted((p for p in old.values() if p["date"] >= cut and p.get("ss")), key=lambda p: p["date"], reverse=True)
    for p in papers:
        low = p["t"].lower()
        hit = [x for x in p["ss"] if x in SPEC and any(k.lower() in low for k in SPEC[x][1])]
        p["ss"] = hit + [x for x in p["ss"] if x not in hit]
        p["s"] = p["ss"][0]
    news = []
    try:
        news = fetch_news()
    except Exception as e:
        print("news failed:", e, file=sys.stderr)
    news = news or oldj.get("news", [])
    gaps, gaps_at = oldj.get("gaps", []), oldj.get("gapsUpdated", "")
    if os.environ.get("SKIP_GAPS") != "1" and (_stale(gaps_at, GAPS_DAYS) or not gaps):
        try:
            g = build_gaps()
            if g: gaps, gaps_at = g, dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception as e:
            print("gap finder failed:", e, file=sys.stderr)
    if not found and not news:
        sys.exit("Nothing fetched from any source; keeping the previous data.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(os.path.join(os.path.dirname(OUT), "config.json"), "w", encoding="utf8") as f:   # lets the page run live updates
        json.dump({"spec": {k: {"mesh": v[0], "kw": v[1]} for k, v in SPEC.items()}, "high": HIGH}, f, ensure_ascii=False)
    with open(OUT, "w", encoding="utf8") as f:
        json.dump({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "count": len(papers),
                   "papers": papers, "news": news, "gaps": gaps, "gapsUpdated": gaps_at}, f, ensure_ascii=False, separators=(",", ":"))
    with open(OUT, encoding="utf8") as f:
        split(os.path.dirname(OUT), json.load(f))
    ema(os.path.dirname(OUT))
    print("Saved", len(papers), "papers and", len(news), "news items")


if __name__ == "__main__":
    main()
