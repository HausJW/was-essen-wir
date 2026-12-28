import hashlib, ipaddress, json, os, re, socket, sqlite3, threading, time
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlparse
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from recipe_scrapers import scrape_html
import rezepte as R
from zutaten import ZUTATEN

HIER = Path(__file__).parent
DATEN = Path(os.getenv('DATEN', '/data')); (DATEN / 'bilder').mkdir(parents=True, exist_ok=True)
E = lambda k, d='': os.getenv(k, d).strip()
HA_URL, HA_TOKEN, HA_LISTE = E('HA_URL').rstrip('/'), E('HA_TOKEN'), E('HA_LISTE')
KI_URL, KI_KEY, KI_MODELL = E('KI_URL').rstrip('/'), E('KI_KEY'), E('KI_MODELL')
HA, KI = bool(HA_URL and HA_TOKEN and HA_LISTE), bool(KI_URL and KI_MODELL)
UA = {'User-Agent': 'was-essen-wir/1.0 (self-hosted recipe app)'}
VORRAT = ['Salz', 'Pfeffer', 'Zucker', 'Mehl', 'Butter', 'Öl', 'Olivenöl', 'Brühe', 'Senf', 'Essig', 'Balsamico', 'Kreuzkümmel', 'Sojasauce', 'Wasser']

# --- Datenbank ---
lock = threading.RLock()
db = sqlite3.connect(DATEN / 'essensplaner.db', check_same_thread=False); db.row_factory = sqlite3.Row
db.executescript('''PRAGMA journal_mode=WAL;
create table if not exists rezept(id integer primary key, daten text not null, src text not null, url text unique, note integer default 0, geplant text);
create table if not exists kv(k text primary key, v text not null);''')
def q(sql, *a):
    with lock, db: return db.execute(sql, a).fetchall()
def kv(k, d):
    r = q('select v from kv where k=?', k); return json.loads(r[0]['v']) if r else d
def setz(k, v): q('insert into kv values(?,?) on conflict(k) do update set v=excluded.v', k, json.dumps(v))
def neu(r, src, url=None):
    with lock, db: return db.execute('insert or ignore into rezept(daten,src,url) values(?,?,?)', (json.dumps(r, ensure_ascii=False), src, url)).lastrowid
def kennt(url): return bool(q('select 1 from rezept where url=?', url))
namen = {json.loads(z['daten'])['n'].lower() for z in q('select daten from rezept')}
if kv('seed', 0) < 1:
    for l in (HIER / 'seed.txt').read_text('utf-8').splitlines():
        f = l.split('|')
        ing = R.zutaten(f[6].split(';'))
        neu({'n': f[0], 'min': int(f[1]), 'p': 3, 'art': f[2].split(), 'ri': f[3], 'z': list(dict.fromkeys(f[4].split() + R.keys(ing))), 'c': f[5].split(), 'ing': ing, 'st': f[7].split('/'), 'k': f[8]}, 'start')
    setz('seed', 1)
if kv('seed', 0) < 2:
    A = dict(D='deftig', L='leicht', C='cremig', S='scharf', U='suppe', O='ofen')
    L = dict(d='deutsch', i='italienisch', a='asiatisch', o='orientalisch', m='mexikanisch', g='mediterran', f='franzoesisch', x='international')
    for l in (HIER / 'seed2.txt').read_text('utf-8').splitlines():
        n, t, a, ri, ing, st = l.split('|')
        if n.lower() in namen: continue
        r = R.bauen(n, ing.split(';'), st.split('/'), 4, int(t)); r.update(art=[A[x] for x in a], ri=L[ri]); neu(r, 'start')
    setz('seed', 2)

app = FastAPI(title='Was essen wir?', docs_url=None, redoc_url=None, openapi_url=None)

@app.get('/api/alles')
def alles():
    out = []
    for z in q('select * from rezept order by id'):
        r = json.loads(z['daten'])
        for i in r['ing']: i['g'] = R.gang(i['n'])
        out.append({**r, 'id': z['id'], 'src': z['src'], 'url': z['url'], 'note': z['note'], 'geplant': z['geplant']})
    return {'zutaten': {k: v[:4] for k, v in ZUTATEN.items()}, 'rezepte': out, 'nicht': kv('nicht', []), 'vorrat': kv('vorrat', VORRAT), 'port': kv('port', 3), 'ha': HA, 'ki': KI}

class Einst(BaseModel):
    nicht: list[str] | None = None
    vorrat: list[str] | None = Field(None, max_length=200)
    port: int | None = Field(None, ge=1, le=20)
@app.put('/api/einstellung')
def einst(e: Einst):
    for k, v in e.model_dump(exclude_none=True).items(): setz(k, [x for x in v if x in ZUTATEN] if k == 'nicht' else v)
    return {'ok': True}
class Note(BaseModel): note: int = Field(ge=-1, le=1)
@app.put('/api/rezept/{i}/note')
def note(i: int, n: Note): q('update rezept set note=? where id=?', n.note, i); return {'ok': True}

class Rez(BaseModel):
    n: str = Field(min_length=1, max_length=120)
    min: int = Field(ge=1, le=1440); p: int = Field(ge=1, le=50)
    ing: list[str] = Field(min_length=1, max_length=60); st: list[str] = Field(min_length=1, max_length=40)
    ri: str = ''; art: list[str] = []
ARTEN = {'deftig', 'leicht', 'cremig', 'scharf', 'suppe', 'ofen'}; RICHT = {r for r, _ in R.RICHTUNG} | {'international'}
def aus(e: Rez, alt=None):
    r = R.bauen(e.n, e.ing, e.st, e.p, e.min)
    if not r: raise HTTPException(422, 'Name, Zutaten und Schritte müssen ausgefüllt sein.')
    if e.ri in RICHT: r['ri'] = e.ri
    if set(e.art) & ARTEN: r['art'] = [a for a in e.art if a in ARTEN]
    for k in ('bild', 'c'):
        if alt and alt.get(k): r[k] = alt[k]
    if alt and not alt.get('auto'): r['k'] = alt['k']; r.pop('auto')
    return r
@app.post('/api/rezept')
def rez_neu(e: Rez): return {'id': neu(aus(e), 'eigen')}
@app.put('/api/rezept/{i}')
def rez_aendern(i: int, e: Rez):
    z = q('select daten from rezept where id=?', i)
    if not z: raise HTTPException(404, 'Rezept nicht gefunden.')
    q('update rezept set daten=? where id=?', json.dumps(aus(e, json.loads(z[0]['daten'])), ensure_ascii=False), i); return {'id': i}
@app.delete('/api/rezept/{i}')
def rez_weg(i: int): q('delete from rezept where id=?', i); return {'ok': True}

# --- Import ---
job = {'laeuft': False, 'text': '', 'neu': 0, 'fertig': 0, 'von': 0, 'fehler': []}
def oeffentlich(req):
    if req.url.scheme not in ('http', 'https'): raise ValueError('Nur http und https.')
    for a in socket.getaddrinfo(req.url.host, None):
        if not ipaddress.ip_address(a[4][0]).is_global: raise ValueError('Adresse liegt im Heimnetz.')
def netz(): return httpx.Client(headers=UA, timeout=20, follow_redirects=True, event_hooks={'request': [oeffentlich]})
def laden(c, url, maxi):
    with c.stream('GET', url) as r:
        r.raise_for_status(); b = b''
        for t in r.iter_bytes():
            b += t
            if len(b) > maxi: raise ValueError('Seite ist zu groß.')
        return b, r
def bild(c, url):
    try:
        b, r = laden(c, url, 6_000_000); e = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp'}.get(r.headers.get('content-type', '').split(';')[0])
        if not e: return None
        n = hashlib.sha1(url.encode()).hexdigest()[:20] + '.' + e; (DATEN / 'bilder' / n).write_bytes(b); return n
    except Exception: return None
def aus_html(html, url):
    s = scrape_html(html, org_url=url, supported_only=False)
    def f(n):
        try: return getattr(s, n)()
        except Exception: return None
    st = f('instructions_list') or (f('instructions') or '').split('\n')
    extra = ' '.join(str(x) for x in (f('category'), f('cuisine'), f('keywords')) if x)
    zeit = f('total_time') or sum(int(f(x) or 0) for x in ('prep_time', 'cook_time'))
    return R.bauen(f('title'), f('ingredients') or [], st, R.anzahl(str(f('yields') or '')), int(zeit) if zeit else None, extra), f('image')
def lauf_urls(urls):
    with netz() as c:
        for n, u in enumerate(urls):
            job.update(fertig=n, text='Lese ' + (urlparse(u).hostname or u))
            try:
                if not kennt(u):
                    if n: time.sleep(2)   # Rücksicht auf die Seiten
                    b, r = laden(c, u, 8_000_000); rez, img = aus_html(b.decode(r.encoding or 'utf-8', 'replace'), str(r.url))
                    if not rez: raise ValueError('Kein Rezept auf der Seite gefunden.')
                    if img: rez['bild'] = bild(c, img)
                    if neu(rez, 'link', u): job['neu'] += 1
            except Exception as e:
                g = f'Seite antwortet mit Fehler {e.response.status_code}.' if isinstance(e, httpx.HTTPStatusError) else str(e) if isinstance(e, ValueError) else 'Kein Rezept lesbar oder Seite nicht erreichbar.'
                job['fehler'].append(f'{u}: {g}')
    job['fertig'] = len(urls)
def lauf_wiki(_):
    p = {'action': 'query', 'generator': 'categorymembers', 'gcmtitle': 'Kategorie:Kochbuch/ Alle Rezepte', 'gcmlimit': 50, 'gcmnamespace': 0, 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main', 'format': 'json', 'formatversion': 2, 'maxlag': 5}
    weiter, n, da = {}, 0, {json.loads(z['daten'])['n'].lower() for z in q('select daten from rezept')}
    with netz() as c:
        while True:
            for versuch in range(4):
                a = c.get('https://de.wikibooks.org/w/api.php', params=p | weiter)
                if a.status_code in (429, 503) or 'error' in (a.json() if a.status_code == 200 else {}): time.sleep(5 * (versuch + 1)); continue
                break
            a.raise_for_status(); d = a.json()
            if 'error' in d: raise RuntimeError(d['error'].get('info'))
            for s in d.get('query', {}).get('pages', []):
                n += 1; u = 'https://de.wikibooks.org/wiki/' + quote(s['title'].replace(' ', '_'), safe='/:')
                try:
                    r = None if kennt(u) else R.wikibooks(s['title'], s['revisions'][0]['slots']['main']['content'])
                    if r and r['n'].lower() not in da and neu(r, 'wikibooks', u): job['neu'] += 1
                except Exception: pass
            job.update(fertig=n, text=f'{n} Seiten gelesen')
            if 'continue' not in d: setz('wiki', 1); return
            weiter = d['continue']; time.sleep(1)
def starten(fn, arg, von):
    with lock:
        if job['laeuft']: raise HTTPException(409, 'Es läuft schon ein Import.')
        job.update(laeuft=True, text='Starte', neu=0, fertig=0, von=von, fehler=[])
    def w():
        try: fn(arg)
        except Exception as e: job['fehler'].append('Abgebrochen: ' + (str(e) or type(e).__name__))
        finally: job.update(laeuft=False, text='Fertig')
    threading.Thread(target=w, daemon=True).start(); return job
class Links(BaseModel): text: str = Field(max_length=100_000)
@app.post('/api/import/links')
def imp_links(l: Links):
    u = list(dict.fromkeys(x.rstrip('.,;)') for x in re.findall(r'https?://[^\s<>"]+', l.text)))
    if not u: raise HTTPException(422, 'Darin ist kein Link.')
    if len(u) > 100: raise HTTPException(422, 'Bitte höchstens 100 Links auf einmal.')
    return starten(lauf_urls, u, len(u))
@app.post('/api/import/wikibooks')
def imp_wiki(): return starten(lauf_wiki, None, 0)
# Beim ersten Start gleich das freie Kochbuch holen (abschaltbar mit WIKIBOOKS=aus). Klappt es nicht, beim nächsten Start erneut.
if E('WIKIBOOKS', 'an') != 'aus' and not kv('wiki', 0): starten(lauf_wiki, None, 0)
@app.get('/api/import')
def imp(): return job

# --- KI (optional, OpenAI-kompatible Schnittstelle, auch Ollama) ---
class Wunsch(BaseModel): text: str = Field('', max_length=600); n: int = Field(3, ge=1, le=5)
@app.post('/api/ki')
def ki(w: Wunsch):
    if not KI: raise HTTPException(400, 'KI ist nicht eingerichtet.')
    da = [json.loads(z['daten'])['n'] for z in q('select daten from rezept order by id desc limit 80')]
    nicht = [ZUTATEN[k][0] for k in kv('nicht', [])]
    p = (f'Erfinde {w.n} alltagstaugliche, unterschiedliche Hauptgerichte auf Deutsch für eine Familie mit Kleinkind. Monat: {date.today().month}. Wünsche: {w.text or "keine"}. '
         f'Niemals verwenden: {", ".join(nicht) or "nichts"}. Nicht wiederholen: {"; ".join(da)}. Fleisch, Fisch und Ei immer durchgaren, realistische Mengen und Garzeiten. '
         'Antworte nur mit JSON: {"rezepte":[{"name":"","minuten":30,"portionen":4,"zutaten":["500 g Kartoffeln"],"schritte":["..."],"kleinkind":"Hinweis für ein einjähriges Kind"}]}')
    try:
        a = httpx.post(KI_URL + '/chat/completions', headers={'Authorization': 'Bearer ' + KI_KEY} if KI_KEY else {}, json={'model': KI_MODELL, 'messages': [{'role': 'user', 'content': p}]}, timeout=180)
        a.raise_for_status(); t = a.json()['choices'][0]['message']['content']; liste = json.loads(t[t.index('{'):t.rindex('}') + 1])['rezepte']
    except httpx.HTTPStatusError as e: raise HTTPException(502, f'Die KI antwortet mit Fehler {e.response.status_code}. Bitte Adresse, Schlüssel und Modell prüfen.')
    except Exception: raise HTTPException(502, 'Die KI war nicht erreichbar oder hat kein lesbares Rezept geliefert.')
    ids = []
    for x in liste[:w.n]:
        try:
            r = R.bauen(x['name'], [str(i) for i in x['zutaten']], [str(i) for i in x['schritte']], int(x.get('portionen') or 4), int(x.get('minuten') or 0) or None)
            if r and not set(r['z']) & set(kv('nicht', [])):
                if x.get('kleinkind'): r['k'] = r['k'] + ' ' + str(x['kleinkind'])[:400]
                ids.append(neu(r, 'ki'))
        except Exception: continue
    if not ids: raise HTTPException(502, 'Die KI hat nichts Brauchbares geliefert. Versuch es noch einmal.')
    return {'ids': ids}

# --- Home Assistant ---
def ha(m, pfad, **k): return httpx.request(m, HA_URL + pfad, headers={'Authorization': 'Bearer ' + HA_TOKEN}, timeout=20, **k)
def ha_fehler(e):
    if isinstance(e, httpx.HTTPStatusError):
        return {401: 'Der Token wird abgelehnt.', 404: f'Die Liste {HA_LISTE} gibt es nicht.'}.get(e.response.status_code, f'Home Assistant antwortet mit Fehler {e.response.status_code}.')
    return 'Home Assistant ist nicht erreichbar. Stimmt HA_URL?'
@app.get('/api/ha')
def ha_test():
    if not HA: return {'ok': False, 'text': 'Noch nicht eingerichtet: HA_URL, HA_TOKEN und HA_LISTE in der .env eintragen.'}
    try: a = ha('GET', '/api/states/' + HA_LISTE); a.raise_for_status(); d = a.json()
    except Exception as e: return {'ok': False, 'text': ha_fehler(e)}
    if d['state'] == 'unavailable': return {'ok': False, 'text': 'Die Liste ist in Home Assistant gerade nicht verfügbar.'}
    if not d['attributes'].get('supported_features', 0) & 1: return {'ok': False, 'text': 'Diese Liste erlaubt keine neuen Einträge von außen.'}
    return {'ok': True, 'text': 'Verbunden mit ' + d['attributes'].get('friendly_name', HA_LISTE)}
class Liste(BaseModel): items: list[str] = Field(max_length=200); ids: list[int] = []
@app.post('/api/ha')
def ha_senden(l: Liste):
    if not HA: raise HTTPException(400, 'Home Assistant ist noch nicht eingerichtet.')
    ok, fehler = [], None
    for x in l.items:
        try: ha('POST', '/api/services/todo/add_item', json={'entity_id': HA_LISTE, 'item': x[:200]}).raise_for_status(); ok.append(x)
        except Exception as e: fehler = ha_fehler(e); break
    if ok:
        for i in l.ids: q('update rezept set geplant=? where id=?', date.today().isoformat(), i)
    return {'ok': ok, 'fehler': fehler}

app.mount('/bilder', StaticFiles(directory=DATEN / 'bilder'))
app.mount('/static', StaticFiles(directory=HIER / 'static'))
@app.get('/')
def start(): return FileResponse(HIER / 'static' / 'index.html', headers={'Cache-Control': 'no-cache'})
