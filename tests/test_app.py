import json, os, tempfile
os.environ.update(DATEN=tempfile.mkdtemp(), WIKIBOOKS='aus', HA_URL='', HA_TOKEN='', HA_LISTE='', KI_URL='', KI_MODELL='')
import pytest
from fastapi import HTTPException
import main, rezepte as R

@pytest.mark.parametrize('text,q,u,n', [
    ('500 g Kartoffeln, festkochend', 500, 'g', 'Kartoffeln'), ('1 1/2 kg Möhren', 1500, 'g', 'Möhren'),
    ('4 – 6 Knoblauchzehen', 6, '', 'Knoblauchzehen'), ('½ TL Zimt', .5, 'TL', 'Zimt'),
    ('2 Dosen Tomaten', 2, 'Dose', 'Tomaten'), ('Salz', None, '', 'Salz')])
def test_zeile(text, q, u, n): assert R.zeile(text) == {'q': q, 'u': u, 'n': n}

SEITE = "== Zutaten für 2 Personen ==\n* 300 g [[w:Wirsing|Wirsing]]\n* 1 Zwiebel\n* Salz, Pfeffer\n== Zubereitung ==\n* Alles klein schneiden\n* 20 Minuten kochen\n== Tipps ==\n* Mit Brot\n[[Kategorie:Kochbuch/ %s]]"
def test_wikibooks():
    r = R.wikibooks('Kochbuch/ Wirsingtopf', SEITE % 'Gemüsegerichte')
    assert r['p'] == 2 and len(r['ing']) == 4 and len(r['st']) == 2 and 'wirsing' in r['z']
def test_wikibooks_ohne_desserts(): assert R.wikibooks('Kochbuch/ Irgendwas', SEITE % 'Desserts') is None

def test_webseite():
    d = {'@context': 'https://schema.org', '@type': 'Recipe', 'name': 'Linsen-Dal', 'recipeIngredient': ['250 g rote Linsen', '1 Zwiebel'], 'recipeInstructions': [{'@type': 'HowToStep', 'text': 'Alles kochen.'}], 'totalTime': 'PT35M', 'recipeYield': '4 Portionen'}
    r, _ = main.aus_html(f'<html><script type="application/ld+json">{json.dumps(d)}</script></html>', 'https://example.org/dal')
    assert (r['n'], r['min'], r['p']) == ('Linsen-Dal', 35, 4)

def test_startrezepte():
    a = main.alles()['rezepte']
    assert len(a) >= 170 and len({r['n'] for r in a}) == len(a)
    assert all(r['ing'] and r['st'] and r['art'] and r['k'] for r in a)

@pytest.mark.parametrize('url', ['http://127.0.0.1/', 'http://192.168.1.1/', 'file:///etc/passwd'])
def test_import_nicht_ins_heimnetz(url):
    with pytest.raises(Exception): main.netz().get(url)

def test_eigenes_rezept():
    i = main.rez_neu(main.Rez(n='Testtopf', min=20, p=2, ing=['300 g Wirsing'], st=['Kochen']))['id']
    main.note(i, main.Note(note=-1))
    assert next(r for r in main.alles()['rezepte'] if r['id'] == i)['note'] == -1
    main.rez_weg(i); assert all(r['id'] != i for r in main.alles()['rezepte'])

def test_ohne_home_assistant():
    assert main.ha_test()['ok'] is False
    with pytest.raises(HTTPException): main.ha_senden(main.Liste(items=['Milch']))
