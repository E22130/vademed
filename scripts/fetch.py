#!/usr/bin/env python3
"""VadeMed daily pipeline: PubMed + medRxiv -> data/papers.json (standard library only)."""
import datetime as dt, hashlib, json, os, re, sys, time
import urllib.parse, urllib.request
import xml.etree.ElementTree as ET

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
}
# medRxiv subject area -> specialty
MX = {"cardiovascular medicine": "cardiology", "oncology": "oncology", "neurology": "neurology",
      "infectious diseases": "infectious", "endocrinology": "endocrinology", "pediatrics": "pediatrics",
      "surgery": "surgery", "obstetrics and gynecology": "obgyn", "psychiatry and clinical psychology": "psychiatry",
      "ophthalmology": "ophthalmology", "radiology and imaging": "radiology", "emergency medicine": "emergency",
      "intensive care and critical care medicine": "emergency", "dermatology": "dermatology",
      "gastroenterology": "gastro", "nephrology": "nephrology", "respiratory medicine": "pulmonology",
      "orthopedics": "orthopedics", "primary care research": "internal", "geriatric medicine": "internal"}
HIGH = ('("Randomized Controlled Trial"[pt] OR "Meta-Analysis"[pt] OR "Systematic Review"[pt] '
        'OR "Practice Guideline"[pt] OR "Guideline"[pt])')


def get(url, params=None, tries=3):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "VadeMed/1.0"})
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
        out.append({"id": "pm" + pmid, "pmid": pmid, "t": title, "j": a.findtext("Journal/Title") or "",
                    "date": date, "y": y, "o": bool(ids.get("pmc")), "k": key_points(secs),
                    "a": clip(abstract, 1500), "doi": ids.get("doi", ""), "pmc": ids.get("pmc", ""),
                    "url": "https://pubmed.ncbi.nlm.nih.gov/%s/" % pmid})
    return out


def pubmed():
    wanted = {}
    for sid, (mesh, kws) in SPEC.items():
        topic = " OR ".join(['"%s"[MeSH Major Topic]' % m for m in mesh] + ['"%s"[tiab]' % k for k in kws])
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
            "url": "https://doi.org/" + doi, "pdf": f"https://www.medrxiv.org/content/{doi}v{ver}.full.pdf"}
    return found


def main():
    found = {}
    for name, fn in (("PubMed", pubmed), ("medRxiv", medrxiv)):
        try:
            got = fn(); print(name, len(got), "papers"); found.update(got)
        except Exception as e:  # one source failing must not stop the others
            print(name, "failed:", e, file=sys.stderr)
    if not found:
        sys.exit("No papers fetched from any source; keeping the previous data.")
    try:
        with open(OUT, encoding="utf8") as f: old = {p["id"]: p for p in json.load(f)["papers"]}
    except Exception:
        old = {}
    old.update(found)
    cut = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    papers = sorted((p for p in old.values() if p["date"] >= cut and p.get("ss")), key=lambda p: p["date"], reverse=True)
    for p in papers: p["s"] = p["ss"][0]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf8") as f:
        json.dump({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "count": len(papers),
                   "papers": papers}, f, ensure_ascii=False, separators=(",", ":"))
    print("Saved", len(papers), "papers")


if __name__ == "__main__":
    main()
