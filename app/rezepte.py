"""Rezepttexte lesen, Mengen erkennen, Gerichte für die Fragerunde einsortieren."""
import re
from zutaten import ZUTATEN, FLEISCH

BRUCH = {'½':'1/2','¼':'1/4','¾':'3/4','⅓':'1/3','⅔':'2/3','⅛':'1/8'}
EINHEIT = {}
for ziel, namen in {
    'g':'g gr gramm','kg':'kg kilo kilogramm','ml':'ml milliliter','l':'l liter ltr','cl':'cl','dl':'dl',
    'EL':'el esslöffel essl','TL':'tl teelöffel teel','Tasse':'tasse tassen','Dose':'dose dosen','Glas':'glas gläser',
    'Pck':'pck päckchen packung packungen pack pkt paket p pkg beutel','Bund':'bund bd','Prise':'prise prisen msp messerspitze',
    'Scheibe':'scheibe scheiben','Becher':'becher','Zehe':'zehe zehen','Würfel':'würfel','Stange':'stange stangen','Zweig':'zweig zweige','Handvoll':'handvoll',
    '':'st stk stück stücke'}.items():
    for n in namen.split(): EINHEIT[n] = ziel
ADJ = re.compile(r'^((mittel)?gro(ß|ss)e[rns]?|klein(e[rns]?)?|mittlere[rns]?|frisch(e[rns]?)?|frisch gemahlene[rns]?|gehackte[rns]?|gewürfelte[rns]?|geriebene[rns]?|fein|grob|festkochende|mehligkochende|vorwiegend|ca\.?|etwa|etwas|evtl\.?|reife[rns]?|geschälte[rns]?|dicke[rn]?|weiche[rns]?)\s+', re.I)
PLURAL = [(r'^(speise)?zwiebeln?$','Zwiebeln'),(r'^(ei|eier|hühnereier)$','Eier'),(r'^(möhren?|karotten?|mohrrüben?)$','Möhren'),
 (r'^(knoblauchzehen?|knoblauch|zehen? knoblauch)$','Knoblauchzehen'),(r'^kartoffeln?$','Kartoffeln'),(r'^tomaten?$','Tomaten'),
 (r'^zitronen?$','Zitronen'),(r'^paprika(schoten?)?$','Paprika'),(r'^(porree|lauchstangen?|stangen? lauch|lauch)$','Lauch'),
 (r'^(süße |süß)?sahne$|^schlagsahne$','Sahne'),(r'^\w+brühe$|^brühe$','Brühe'),(r'^(rinder|gemischtes |schweine)?hack(fleisch)?$','Hackfleisch'),
 (r'^champignons?$','Champignons'),(r'^lorbeerbl(att|ätter)$','Lorbeerblätter'),(r'^schalotten?$','Schalotten'),(r'^(apfel|äpfel)$','Äpfel'),(r'^auberginen?$','Auberginen'),(r'^fladenbrote?$','Fladenbrot'),(r'^limetten?$','Limetten'),(r'^orangen?$','Orangen'),(r'^avocados?$','Avocados'),(r'^(rote |rote-)be+te$','Rote Bete')]
GEMUESE = re.compile(r'zwiebel|schalotte|knoblauch|petersilie|schnittlauch|basilikum|dill|salbei|thymian|rosmarin|koriandergrün|ingwer|zitrone|limette|orange|apfel|äpfel|birne|minze|chilischote|radieschen|avocado|frühlings|pak.?choi|granatapfel|steckrübe|kohl|salat', re.I)
KUEHL = re.compile(r'sahne|milch(?!reis)|butter(?!schmalz)|käse|joghurt|jogurt|quark|schmand|cr[eè]me|parmesan|mozzarella|ricotta|mascarpone|gouda|emmentaler|gorgonzola|gruy|cheddar|gnocchi|spätzle|teig(?!waren)|\btk\b|tiefkühl|\beier\b|hefe$', re.I)
KUEHLKEYS = FLEISCH | {'lachs','garnelen','feta','tofu','ei'}

def zahl(s):
    s = s.replace(',', '.')
    t = 0
    for x in s.split():
        if '/' in x:
            a, b = x.split('/'); t += float(a) / float(b) if float(b) else 0
        else: t += float(x)
    return round(t, 3)

def kanon(n):
    n = re.sub(r'\([^)]*\)|\([^)]*$', ' ', n)
    n = re.split(r',|;|\s+à\s|\s+zum\s|\s+nach\s|\s+oder\s|\s+mit\s|\s+für\s|\s+–\s|\s+-\s', n)[0]
    n = re.sub(r'\s+', ' ', n).strip(' .*:')
    while ADJ.match(n): n = ADJ.sub('', n, 1)
    for r, z in PLURAL:
        if re.match(r, n, re.I): return z
    return n[:1].upper() + n[1:]

NUM = r'\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?(?:\s+\d+/\d+)?'
def zeile(t):
    """'4 – 6 Knoblauchzehen' -> {q, u, n}. Bei Spannen zählt der höhere Wert."""
    for k, v in BRUCH.items(): t = t.replace(k, ' ' + v)
    t = re.sub(r'\s+', ' ', t).strip(' *•-–')
    t = re.sub(r'^(ca\.?|etwa|circa|je)\s+', '', t, flags=re.I)
    t = re.sub(r'^(\d+) \w+ oder \d+ (?:kleine|große|mittlere)\w* ', r'\1 ', t)
    m = re.match(rf'({NUM})(?:\s*(?:-|–|bis)\s*({NUM}))?\s*(.*)$', t)
    if not m: return {'q': None, 'u': '', 'n': kanon(t)}
    q = zahl(re.sub(r'\s*/\s*', '/', m[2] or m[1])); rest = m[3]
    w = re.match(r'([A-Za-zÄÖÜäöüß]+)\.?(?:\s+|$)(.*)$', rest); u = ''
    if w and w[1].lower() in EINHEIT and w[2]: u, rest = EINHEIT[w[1].lower()], w[2]
    f = {'kg': ('g', 1000), 'l': ('ml', 1000), 'cl': ('ml', 10), 'dl': ('ml', 100)}.get(u)
    if f: u, q = f[0], round(q * f[1], 1)
    n = kanon(rest)
    if u in ('Zehe', '') and n == 'Knoblauchzehen': u = ''
    if u == 'Stange' and n == 'Lauch': u = ''
    return {'q': q, 'u': u, 'n': n}

def zutaten(zeilen):
    out = []
    for t in zeilen:
        t = t.strip()
        teile = [t]
        if not re.match(r'^\W*(\d|[½¼¾⅓⅔⅛]|ca)', t) and ',' in re.sub(r'\([^)]*\)', '', t):
            teile = re.sub(r'\([^)]*\)', '', t).split(',')
        for x in teile:
            z = zeile(x)
            if 1 < len(z['n']) <= 80: out.append(z)
    return out[:60]

def keys(ing):
    k = []
    for z in ing:
        for key, (_, _, _, _, rx) in ZUTATEN.items():
            if re.search(rx, z['n'], re.I):
                if key == 'tomate' and (z['u'] in ('Dose', 'Glas') or re.search(r'passiert|gehackt|stückig|getrocknet|dose', z['n'], re.I)): key = 'tomatendose'
                if key == 'wurst' and re.search(r'brühwürf', z['n'], re.I): continue
                if key in ('haehnchen','rind','lachs') and re.search(r'brühe|fond|hühnerei', z['n'], re.I): continue
                if key not in k: k.append(key)
    return k

def gang(n):
    k = keys([{'n': n, 'u': ''}])
    if any(x in KUEHLKEYS for x in k) or KUEHL.search(n) and not re.search('kokosmilch|erdnussbutter', n, re.I): return 1
    if re.search(r'pulver|getrocknet|passiert|mark\b|konserve|bohnen|linsen|erbsen|öl\b|essig|sauce|brühe', n, re.I) and 'bohnen' not in k: return 2
    if GEMUESE.search(n) or any(ZUTATEN[x][1] for x in k): return 0
    return 2

RICHTUNG = [
 ('asiatisch', r'asia|chin|thai|indisch|indien|japan|viet|korea|indones|curry|wok|sojasauce|sojasoße|kokosmilch|ramen|udon|miso|biryani|masala'),
 ('orientalisch', r'orient|türk|arab|marokk|persi|libanes|israel|tahini|couscous|kreuzkümmel|tajine|falafel|köfte|bulgur'),
 ('mexikanisch', r'mexi|tortilla|taco|burrito|enchilada|chili con|tex-mex'),
 ('italienisch', r'itali|pasta|spaghetti|penne|lasagne|risotto|gnocchi|pizza|parmesan|mozzarella|tagliatelle|bolognese|cannelloni|ravioli|pesto'),
 ('mediterran', r'griech|spani|portug|mediterran|feta|paella|zaziki|gyros|moussaka|tapas'),
 ('franzoesisch', r'franz|frankreich|quiche|ratatouille|gratin|coq au|confit|provenc'),
 ('deutsch', r'deutsch|österreich|schweiz|bayer|bayr|schwäb|hessisch|sächs|fränk|nordd|pfälz|wien|schnitzel|knödel|klöße|spätzle|sauerkraut|kohl|kartoffel|maultasch|roulade|eintopf|frikadelle'),
]
def einordnen(name, ing, steps, extra=''):
    k = keys(ing); t = f'{name} {extra}'.lower(); zt = ' '.join(z['n'] for z in ing).lower(); st = ' '.join(steps).lower()
    ri = next((r for r, rx in RICHTUNG if re.search(rx, t)), None) or next((r for r, rx in RICHTUNG if re.search(rx, zt)), 'international')
    a = []
    if re.search(r'suppe|eintopf|brühe$|ramen|minestrone|bouillon|gulaschsuppe', t): a.append('suppe')
    if re.search(r'backofen|im ofen|ofen vorheiz|überback|gratinier|\d+ ?°|\d+ ?grad', st) or re.search(r'auflauf|ofen|gratin|lasagne|quiche|pizza|flammkuchen', t): a.append('ofen')
    if re.search(r'chili|sambal|sriracha|harissa|jalape|currypaste|cayenne|scharf', zt + t): a.append('scharf')
    if re.search(r'sahne|cr[eè]me|frischkäse|kokosmilch|schmand|mascarpone|schmelzkäse|risotto', zt + ' ' + t): a.append('cremig')
    if set(k) & {'hack','wurst','rind','schwein','wild'} or re.search(r'eintopf|auflauf|knödel|käse', t): a.append('deftig')
    if 'salat' in t or not set(a) & {'cremig', 'deftig'}: a.append('leicht')
    return k, a, ri

def minuten(t):
    if not t: return None
    t = str(t).lower().replace(',', '.').replace('½', '.5')
    n = 0
    for a, b, e in re.findall(r'(\d*\.?\d+)(?:\s*(?:-|–|bis)\s*(\d*\.?\d+))?\s*(std|stunde|h\b|min|m\b)', t):
        n += float(b or a) * (60 if e[0] in 'sh' else 1)
    return int(n) or None
def schaetzen(steps): return max(15, min(240, round(((minuten(' '.join(steps)) or 15) + 15) / 5) * 5))

def hinweis(ing):
    t = ' '.join(z['n'] for z in ing).lower(); h = ['Portion vor dem Salzen und scharfen Würzen abnehmen, weich garen und klein schneiden.']
    if re.search(r'\bwein|wein\b|weißwein|rotwein|bier\b|rum\b|sherry|cognac|weinbrand|schnaps|likör', t): h.append('Enthält Alkohol, der verkocht nicht vollständig: ohne zubereiten.')
    if re.search(r'nuss|nüss|mandel|cashew|pistazie|kerne', t): h.append('Ganze Nüsse und Kerne weglassen (Verschlucken).')
    if re.search(r'matjes|räucherlachs|graved|sushi|sashimi', t): h.append('Roher oder gesalzener Fisch ist nichts für Kleinkinder: Beilagen pur geben.')
    if re.search(r'fisch|lachs|forelle|kabeljau', t): h.append('Fisch auf Gräten prüfen.')
    return ' '.join(h)

def bauen(name, zeilen, steps, portionen=None, zeit=None, extra='', **mehr):
    """Einheitliches Rezept. None, wenn Name, Zutaten oder Schritte fehlen."""
    ing = zutaten(zeilen); steps = [re.sub(r'\s+', ' ', s).strip()[:1500] for s in steps if s and s.strip()][:40]
    name = re.sub(r'\s+', ' ', name or '').strip()[:120]
    if not name or not ing or not steps: return None
    k, a, ri = einordnen(name, ing, steps, extra)
    r = {'n': name, 'min': zeit or schaetzen(steps), 'ca': not zeit, 'p': max(1, min(50, portionen or 4)),
         'art': a, 'ri': ri, 'z': k, 'ing': ing, 'st': steps, 'k': hinweis(ing), 'auto': True}
    r.update({x: y for x, y in mehr.items() if y}); return r

# --- Wikibooks -------------------------------------------------------------
NICHT = re.compile(r'gebäck|kuchen|torte(?!l)|dessert|pudding|getränk|cocktail|marmelade|konfitüre|plätzchen|\bbrot|brötchen|süß(?!kart)|(?<!r)eis\b|soßen|saucen|dips|füllung|gewürz|likör|bowle|frühstück|aufstrich|chutney|vorspeise|beilage|grundrezept|teig|konserv|babykost|tierfutter|müsli|pralinen|konfekt', re.I)
NICHTNAME = re.compile(r'gebäck|(?<!pfann)(?<!kartoffel)(?<!zwiebel)(?<!düppe)kuchen|(?<!brokkoli)torte(?!l)|likör|konfitüre|marmelade|chutney|brötchen|müsli|muffin|^(?!.*\b(mit|in|an)\b).*(sauce|soße)$|brühe$|paste$|masala$|pesto|klößchen|crumpets|raita|adventskalender|druckversion|sauerteig|apfelpfannkuchen|kaiserschmarr|gurkensalat', re.I)
# Seiten ohne passende Kategorie, die kein Hauptgericht sind (Süßes, Beilagen, Eingelegtes, Rohes)
NICHTTITEL = set("""Kekse Boston|Buchteln|Boterkoek|Cacık|Far Breton|Dampfnudeln Bayerisch|Dampfnudeln|Förtchen|Germknödel|Frittaten|Knödelschneemänner|Leberwurst|Limetten-Möhren|Poffertjes|Powidldatschgerl|Reindling|Eiermäuschen|roter Salat|Schmalznudeln|Schwämmchen|Senfgurken|Schüttelgurken|Spätzle|Struwen|Strudel|tschechische Knödel|Utopenci|Süßkartoffeln in Sirup|Tsatsiki|Böhmische Serviettenknödel|Rollmops|Graved Lachs|Sashimi vom Thunfisch|Quarkklöße nach Oma Liermann|Käsereiz0r|Knochensalat|Ananas-Insel|Vogel-Sternmieren-Salat|Frühlingssalat mit Löwenzahnblüten|Weißkohlsalat|Selleriesalat|Paprikasalat mit Honigsoße|Randengemüse|Möhrengemüse|Paprikagemüse|Grüne Bohnen|Grünes Gemüse|Käsefladen|Kölscher Kaviar|Buttermais|Blumenkohl|Kaspreßknödel|Leberknödel|Hering blau|Palatschinken|Heißes Wasser|Roux|Butterschmalz|Alternativer Sauerrahm|Schoko-Kirsch Muffins|Rote Grütze|Tarte Tatin|Weincreme|Haferbrei|Fleischbrühe|Rheintaler Ribel""".lower().split('|'))
def putzen(t):
    t = re.sub(r'<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>|<gallery.*?</gallery>', '', t, flags=re.S)
    while True:
        n = re.sub(r'\{\{[^{}]*\}\}', '', t)
        if n == t: break
        t = n
    t = re.sub(r'\[\[(?:Datei|Bild|File|Image):(?:[^\[\]]|\[\[[^\]]*\]\])*\]\]', '', t, flags=re.I)
    t = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', t)
    t = re.sub(r'\[https?://\S+ ?([^\]]*)\]', r'\1', t)
    t = re.sub(r"'{2,}|<[^>]+>|__\w+__", '', t)
    return t.replace('&nbsp;', ' ').replace('&frac12;', '1/2')
WORT = {'eine':1,'ein':1,'zwei':2,'drei':3,'vier':4,'fünf':5,'sechs':6,'acht':8}
def anzahl(t):
    m = re.search(r'\d+', t or '')
    if m: return int(m[0])
    return next((v for k, v in WORT.items() if re.search(rf'\b{k}\b', (t or '').lower())), None)

def wikibooks(titel, text):
    name = titel.split('/')[-1].strip()
    kats = [re.sub(r'^Kochbuch/\s*', '', k) for k in re.findall(r'\[\[Kategorie:([^|\]]+)', text)]
    if any(NICHT.search(k) for k in kats) or NICHTNAME.search(name) or name.lower() in NICHTTITEL: return None
    box = dict(re.findall(r'^\s*\|\s*(\w[\w ]*?)\s*=\s*(.*?)\s*$', text, re.M))
    if NICHT.search(box.get('Kategorie', '')): return None
    text = re.sub(r'\[\[(Kategorie|[a-z]{2,3}):[^\]]*\]\]', '', text)
    ing, st, modus, tiefe, port = [], [], None, 9, anzahl(box.get('Portionen'))
    for l in putzen(text).split('\n'):
        l = l.strip(); h = re.match(r'^(={2,5})\s*(.*?)\s*\1$', l)
        if h:
            d, t = len(h[1]), h[2].lower()
            if 'zutaten' in t: modus, tiefe = 'i', d; port = port or anzahl(t)
            elif re.search(r'zubereitung|rezept|anleitung', t): modus, tiefe = 's', d
            elif d <= tiefe: modus = None
            continue
        if modus == 'i' and re.match(r'[*#]|[\d½¼¾]', l): ing.append(l.lstrip('*#: '))
        elif modus == 's' and len(l) > 8 and not re.match(r'^[{|!]', l): st.append(l.lstrip('*#:; '))
    if len(st) <= 2 and sum(map(len, st)) > 250:
        s = [x for y in st for x in re.split(r'(?<=[a-zäöüß)][.!])\s+(?=[A-ZÄÖÜ])', y)]
        st = [' '.join(s[i:i+2]) for i in range(0, len(s), 2)]
    r = bauen(name, ing, st, port, minuten(box.get('Zubereitungszeit')), ' '.join(kats))
    return r if r and len(r['ing']) >= 3 and r['z'] else None
