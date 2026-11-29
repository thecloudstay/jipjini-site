# -*- coding: utf-8 -*-
r"""인증 키가 필요한 공개 소장품 창구(스미스소니언·유로피아나)와 키 없는 웰컴 컬렉션.
키는 대표가 직접 D:\art_train\키\ 아래 파일에 넣는다(한 줄). 이 프로그램은 키를 화면·기록에 절대 찍지 않는다.
키 파일이 없으면 그 창구는 조용히 건너뛴다. art_collect.py 가 회차마다 불러 쓴다.
"""
import json, os, urllib.parse

KEYDIR = r"D:\art_train\키"

def _key(name):
    try:
        k = open(os.path.join(KEYDIR, name + ".txt"), encoding="utf-8").read().strip()
        return k or None
    except Exception:
        return None

def _lic_from_url(u):
    """이용 조건 주소 → 짧은 이름. 비상업·변경 금지·불명은 None."""
    u = (u or "").lower()
    if "-nc" in u or "-nd" in u or "noncommercial" in u: return None
    if "publicdomain/zero" in u or u in ("cc-0", "cc0"): return "CC0"
    if "publicdomain/mark" in u or u == "pdm" or "public domain" in u: return "public domain"
    if "licenses/by-sa/" in u or u == "cc-by-sa": return "CC BY-SA"
    if "licenses/by/" in u or u == "cc-by": return "CC BY"
    return None

SI = [("caricature", "표정|장면"), ("cartoon", "그림체|장면"), ("japanese woodblock print", "그림체|배경"), ("figure study drawing", "몸짓"),
      ("armor", "소품"), ("sword", "소품"), ("comic strip", "구도|장면")]
EU = [("caricature", "표정|장면"), ("cartoon", "그림체|장면"), ("japanese print", "그림체|배경"), ("figure drawing", "몸짓"),
      ("armour", "소품"), ("comic", "구도|장면"), ("interior drawing", "배경")]
WC = [("caricature", "표정|장면"), ("cartoon", "그림체|장면"), ("facial expression", "표정"), ("gesture", "몸짓"), ("japanese", "그림체")]

def smithsonian(st, limit, get):
    k = _key("smithsonian")
    if not k: return
    for q, gal in SI:
        if st.n >= limit: return
        off = st.page("si:" + q, 50)
        url = "https://api.si.edu/openaccess/api/v1.0/search?" + urllib.parse.urlencode(
            {"q": f"{q} AND online_media_type:Images", "start": off, "rows": 50, "api_key": k})
        try: js = get(url, js=True)
        except Exception: print("스미스소니언 검색 실패", q); continue      # 주소에 키가 있어 오류 원문은 찍지 않는다
        rows = (js.get("response") or {}).get("rows") or []
        if not rows: st.prog["si:" + q] = 0
        for r in rows:
            if st.n >= limit: return
            dn = ((r.get("content") or {}).get("descriptiveNonRepeating") or {})
            if ((dn.get("metadata_usage") or {}).get("access") or "").upper() != "CC0": st.out("이용 조건"); continue
            media = ((dn.get("online_media") or {}).get("media") or [])
            img = next((m.get("content") for m in media if m.get("type") == "Images" and m.get("content")), None)
            key = "si:" + str(r.get("id"))
            if not img or st.has(key): continue
            st.save("smithsonian", key, img, r.get("title"), "", "", "CC0", dn.get("record_link", ""), gal)

def europeana(st, limit, get):
    k = _key("europeana")
    if not k: return
    for q, gal in EU:
        if st.n >= limit: return
        off = st.page("eu:" + q, 50) + 1
        url = "https://api.europeana.eu/record/v2/search.json?" + urllib.parse.urlencode(
            {"wskey": k, "query": q, "reusability": "open", "media": "true", "qf": "TYPE:IMAGE", "rows": 50, "start": off})
        try: js = get(url, js=True)
        except Exception: print("유로피아나 검색 실패", q); continue
        items = js.get("items") or []
        if not items: st.prog["eu:" + q] = 0
        for a in items:
            if st.n >= limit: return
            lic = _lic_from_url((a.get("rights") or [""])[0])
            img = (a.get("edmIsShownBy") or [None])[0]
            key = "eu:" + str(a.get("id"))
            if not lic: st.out("이용 조건"); continue
            if not img or st.has(key): continue
            st.save("europeana", key, img, (a.get("title") or [""])[0], (a.get("dcCreator") or [""])[0], (a.get("year") or [""])[0],
                    lic, a.get("guid", ""), gal)

def wellcome(st, limit, get):
    """웰컴 컬렉션 그림 창구(키 없음). 저작권 만료·자유 이용·출처 표시만."""
    for q, gal in WC:
        if st.n >= limit: return
        pg = st.page("wc:" + q, 1) % 50 + 1
        url = "https://api.wellcomecollection.org/catalogue/v2/images?" + urllib.parse.urlencode(
            {"query": q, "locations.license": "pdm,cc-0,cc-by,cc-by-sa", "pageSize": 50, "page": pg})
        try: js = get(url, js=True)
        except Exception as e: print("웰컴 검색 실패", q, e); continue
        for a in js.get("results") or []:
            if st.n >= limit: return
            loc = (a.get("locations") or [{}])[0]
            lic = _lic_from_url(((loc.get("license") or {}).get("id")) or "")
            info = loc.get("url") or ""
            key = "wc:" + str(a.get("id"))
            if not lic: st.out("이용 조건"); continue
            if not info.endswith("info.json") or st.has(key): continue
            src = a.get("source") or {}
            who = ""
            st.save("wellcome", key, info[:-len("info.json")] + "full/1280,/0/default.jpg", src.get("title"), who, "", lic,
                    f"https://wellcomecollection.org/works/{src.get('id', '')}", gal)

ALL = (wellcome, smithsonian, europeana)
