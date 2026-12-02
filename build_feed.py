"""UNAS -> hc_app_feed.xml. Futtatás: python build_feed.py"""
import os, sys, time, datetime, urllib.request
import xml.etree.ElementTree as ET

BASE = (os.environ.get("UNAS_BASE") or "https://api.unas.eu/shop/").rstrip("/") + "/"
PROXY_KEY = os.environ.get("PROXY_KEY", "")
DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("FEED_OUT") or os.path.join(DIR, "hc_app_feed.xml")
PAGE = 100


def call(endpoint, body, token=None):
    data = ('<?xml version="1.0" encoding="UTF-8"?>' + body).encode("utf-8")
    req = urllib.request.Request(BASE + endpoint, data=data, method="POST")
    req.add_header("Content-Type", "application/xml")
    req.add_header("User-Agent", "hc-feed-builder/1.0")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    if PROXY_KEY:
        req.add_header("X-Proxy-Key", PROXY_KEY)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return ET.fromstring(r.read())
        except Exception as e:
            if hasattr(e, "read"):
                print(f"  {BASE}{endpoint} -> {e}: {e.read()[:500]!r}", file=sys.stderr)
            if attempt == 2:
                raise
            print(f"  hiba ({e}), újrapróbálás...", file=sys.stderr)
            time.sleep(3 * (attempt + 1))


def main():
    key = os.environ.get("UNAS_API_KEY", "").strip()
    if not key:
        key = open(os.path.join(DIR, "API.txt"), encoding="utf-8").read().strip()
    login = call("login", f"<Params><ApiKey>{key}</ApiKey><WebshopInfo>true</WebshopInfo></Params>")
    token = login.findtext("Token")
    if not token:
        sys.exit("Login sikertelen: " + ET.tostring(login, encoding="unicode"))

    root = ET.Element("HCAppFeed", {
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "shopId": login.findtext("ShopId") or "",
    })

    shop = login.find("WebshopInfo")
    if shop is not None:
        shop.tag = "Shop"
        root.append(shop)

    print("Szállítási / fizetési módok...")
    methods = call("getMethod", "<Params></Params>", token)
    ship = ET.SubElement(root, "ShippingMethods")
    pay = ET.SubElement(root, "PaymentMethods")
    for m in methods.findall("Method"):
        (ship if m.findtext("Type") == "shipping" else pay).append(m)

    print("Kategóriák...")
    cats = call("getCategory", "<Params></Params>", token)
    cats.tag = "Categories"
    root.append(cats)

    print("Paraméter definíciók...")
    params = call("getProductParameter", "<Params></Params>", token)
    params.tag = "ParameterDefinitions"
    root.append(params)

    print("Termékek...")
    prods = ET.SubElement(root, "Products")
    start, total = 0, 0
    while True:
        page = call("getProduct",
                    f"<Params><ContentType>full</ContentType><LimitStart>{start}</LimitStart>"
                    f"<LimitNum>{PAGE}</LimitNum></Params>", token)
        items = page.findall("Product")
        for p in items:
            if p.findtext("State") == "deleted":
                continue
            prods.append(p)
            total += 1
        print(f"  {start + len(items)} lekérve")
        if len(items) < PAGE:
            break
        start += PAGE
    prods.set("count", str(total))

    ET.indent(root, space="  ")
    ET.ElementTree(root).write(OUT, encoding="UTF-8", xml_declaration=True)
    print(f"Kész: {OUT} ({total} termék, {len(ship)} szállítási mód)")


if __name__ == "__main__":
    main()
