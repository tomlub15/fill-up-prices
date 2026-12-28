"""Checks public price pages once or twice a day and writes prices.json for the Fill up or wait app.
Reads one page at a time with a pause, only pages the sites leave open to automated readers.
Sources: Q8 station pages, ALDI Belgium product pages, US Energy Information Administration."""
import html, json, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

UA = "FillUpOrWait-price-check/1.0 (+https://github.com/tomlub15/fill-up-prices)"
NOW = datetime.now(ZoneInfo("Europe/Brussels"))
TODAY, TOMORROW = NOW.date().isoformat(), (NOW.date() + timedelta(1)).isoformat()

Q8 = """lanaken-veldwezelt hasselt-kuringen heusden-zolder tessenderlo diest-kaggevinne anderlecht woluwe
zaventem-sterrebeek wemmel meise grimbergen kraainem-wezembeeklaan kraainem-mechelsesteenweg
haren-haachtsesteenweg-1265 haren-haachtsesteenweg-1797 sint-jans-molenbeek-gentsesteenweg
sint-jans-molenbeek-belgicalaan brussel-vorst-ruisbroeksesteenweg brussel-anderlecht-nellie-melbalaan
brussel-sint-lambrechts-woluwe brussel-watermaal-bosvoorde brussel-schaarbeek brussel-evere
brussel-oudergem brussel beersel-alsemberg""".split()

# page -> app product = ALDI product number (the digits at the end of its link)
ALDI = {
 "vlees/gevogelte": "chicken=3002386",
 "zuivel-eieren-en-boter/eieren": "eggs=3004958 eggs-barn=3002728",
 "pasta-rijst-en-wereldkeuken/rijst-en-couscous": "rice=3011332",
 "pasta-rijst-en-wereldkeuken/pasta-en-noedels": "spaghetti=1905",
 "sauzen-kruiden-en-conserven/conserven": "tomatoes=1897",
 "aardappelen-groenten-fruit/verse-groenten": "broccoli=6255 iceberg-lettuce-cut=2376 lamb-s-lettuce=2382 rocket=2370 mixed-salad=6667 butterhead-lettuce-cut=2379 brussels-sprouts=6219 chicory=5095 white-cabbage=1638 chestnut-mushrooms=6145 soup-vegetables=3002729 stir-fry-vegetables=3013249 bean-sprouts=3012485 grated-carrots=0473 butternut-cubes=3015229",
 "brood-bakkerij-en-zelf-bakken/brood": "bread=3015890 white-bread=1726 white-square-loaf=3015886 brown-square-loaf=3015890 multigrain-square-loaf=3015888 wholemeal-bread=1715 white-toast-bread=7457 baguette=3016147 farmhouse-bread-brown=1712 tiger-bread-white=4024 white-pistolet=3016431 kaiser-roll=0832",
 "zuivel-eieren-en-boter/melk": "milk=0602",
 "zuivel-eieren-en-boter/yoghurt": "yoghurt=3007562",
 "zuivel-eieren-en-boter/boter-margarine-en-room": "butter=6599 salted-butter=3002723 herb-butter=6532 soft-margarine=0815 baking-margarine=0809 liquid-baking-fat=0808 cooking-cream=1226 full-cream=6519 whipped-cream-spray=0618 sour-cream=3002722",
 "kaas-charcuterie-tapas/kaas": "young-gouda-sliced=3001381 young-matured-gouda=3001867 old-gouda=7820 emmental=3011289 maasdam=3011288 mozzarella=6586 grated-mozzarella=3001380 burrata=3001390 feta=6411 halloumi=3005645 parmesan=6406 grana-padano=3004600 brie=6563 camembert=6436 goat-cheese-log=6437 ricotta=0270 mascarpone=6631 cream-cheese=1660 herb-cheese=6565 raclette-sliced=6582 swiss-fondue=4244 comte=7953 roquefort=3001364 abbey-cheese=6635 cheese-cubes=3992 philadelphia=3013443 boursin-garlic-and-herbs=3007589 la-vache-qui-rit=3004900 leerdammer=9838",
 "koffie-en-thee/koffie": "ground-coffee-dessert=3301 ground-coffee-mocha=3304 ground-coffee-mild=3308 ground-coffee-decaf=3305 coffee-beans-espresso=3008245 coffee-beans-dessert=3001509 instant-coffee=3309 instant-cappuccino=3012931 coffee-capsules-lungo=3003651 coffee-capsules-espresso=3003650 coffee-pads-classic=3007383 dolce-gusto-lungo=3001603 douwe-egberts-dessert=3001216 coffee-filters-no-4=2766 coffee-milk=0614 iced-latte=3006033",
 "bier-en-sterke-dranken/sterke-dranken": "red-sangria=1120 vodka=0908 london-dry-gin=2485 scotch-whisky=0901 white-rum=0912 dark-rum=5079 hasselt-jenever=0920 cognac-v-s=0904 pastis=0931 limoncello=5036 amaretto=0926 triple-sec=0916 aperitivo-orange=5821 tawny-port=1129 white-port=3001129 white-vermouth=6950",
 "huishouden/zakdoekjes-toiletpapier-en-keukenpapier": "toilet-paper=3008297 kitchen-roll=3008308 tissues-box=3008248 pocket-tissues=2768 napkins=2763 moist-toilet-paper=3011818 baby-wipes=3005280",
}

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "nl-BE,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")

def num(s):
    m = re.search(r"\d+(?:[.,]\d+)?", s or "")
    return float(m[0].replace(",", ".")) if m else None

def text(h):
    h = re.sub(r"<!--.*?-->", "", h, flags=re.S)
    h = re.sub(r"<(script|style)\b.*?</\1>", " ", h, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))

def q8(slug):
    url = f"https://www.q8.be/en/stations/q8-easy-{slug}"
    h = get(url)
    g = re.search(r'"latitude"\s*:\s*"?([\d.]+)"?\s*,\s*"longitude"\s*:\s*"?([\d.]+)', h)
    t = text(h); p = {}
    for name, key in (("Euro 95", "e10"), ("Superplus 98", "s98"), ("Diesel", "b7")):
        m = re.search(re.escape(name) + r"\s+Pump price\s*:\s*(\d[.,]\d{3})\s*EUR/L", t)
        if m and 0.9 < num(m[1]) < 4:
            p[key] = num(m[1])
    if not g or not p:
        return None
    return {"id": "q8-" + slug, "ll": [round(float(g[1]), 5), round(float(g[2]), 5)], "brand": "Q8",
            "at": TODAY, "by": "Q8 website", "u": url, "p": p}

def aldi(page, want):
    url = f"https://www.aldi.be/producten/{page}.html"
    out, tiles = [], {}
    for t in re.split(r'<div class="product-tile[ "]', get(url))[1:]:
        code = re.search(r'href="[^"]*?-(\d+)\.html', t)
        cur = re.search(r'data-testid="tag-current-price-amount"[^>]*>([^<]+)', t)
        old = re.search(r'class="tag__cross-price[^>]*>(.*?)</div>', t, re.S)
        if code and cur:
            tiles.setdefault(code[1], (num(cur[1]), num(text(old[1])) if old else None))
    for pair in want.split():
        name, code = pair.split("=")
        if code not in tiles or not tiles[code][0]:
            continue
        now, was = tiles[code]
        row = [name, "Aldi", was if was and was > now else now, TODAY, url]
        out.append(row + [now, TOMORROW] if was and was > now else row)
    return out

def eia():
    h = get("https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm")
    days = [datetime.strptime(d, "%m/%d/%y").date().isoformat() for d in re.findall(r'class="Series5"[^>]*>\s*(\d\d/\d\d/\d\d)', h)]
    def row(code):
        m = re.search(r"<tr[^>]*>(?:(?!</tr>).)*?" + code + r".*?</tr>", h, re.S)
        cells = re.findall(r'class="(?:DataB|Current2)"[^>]*>([^<]*)', m[0]) if m else []
        return [[d, num(c)] for d, c in zip(days, cells) if num(c) and 0.5 < num(c) < 12]
    return {"gas": row("EER_EPMRU_PF4_Y35NY_DPG"), "b7": row("EER_EPD2DXL0_PF4_Y35NY_DPG")}

def main(full):
    try:
        old = json.load(open("prices.json"))
    except Exception:
        old = {}
    pumps = {p["id"]: p for p in old.get("live", {}).get("pumps", [])}
    shops = {(s[0], s[1]): s for s in old.get("shops", [])}
    market = {k: {d: v for d, v in old.get("live", {}).get("market", {}).get(k, [])} for k in ("gas", "b7")}
    good, bad = [], []
    def attempt(name, f):
        try:
            r = f(); (good if r else bad).append(name); return r
        except Exception as e:
            bad.append(f"{name} ({type(e).__name__} {getattr(e, 'code', '')})"); return None
        finally:
            time.sleep(2.5)
    for s in Q8:
        r = attempt("Q8 " + s, lambda: q8(s))
        if r: pumps[r["id"]] = r
    if full:
        for page, want in ALDI.items():
            for row in attempt("Aldi " + page, lambda: aldi(page, want)) or []:
                shops[row[0], row[1]] = row
        for k, v in (attempt("EIA", eia) or {}).items():
            market[k].update(v)
    cut = (NOW.date() - timedelta(7)).isoformat()
    new = {"at": NOW.isoformat(timespec="minutes"),
           "live": {"pumps": [p for p in pumps.values() if p["at"] >= cut],
                    "market": {k: sorted([d, v] for d, v in m.items())[-40:] for k, m in market.items()}},
           "shops": sorted(shops.values())}
    print("OK:", len(good), "| not read:", bad)
    print("pumps today:", sum(p["at"] == TODAY for p in pumps.values()), "| shop prices today:", sum(s[3] == TODAY for s in shops.values()), "| market:", {k: v[-2:] for k, v in new["live"]["market"].items()})
    if not good:
        sys.exit("Nothing could be read, so the old prices stay.")
    json.dump(new, open("prices.json", "w"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main("--pumps" not in sys.argv)
