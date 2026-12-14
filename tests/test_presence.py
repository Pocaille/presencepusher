"""Essai complet sans téléphone ni réseau : python tests/test_presence.py"""
import json, os, pathlib, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
os.environ['PRESENCE_DATA'] = tempfile.mkdtemp(); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import presence as P
appels = []; P.RESEAU = '127.0.0.'; P.voisins = lambda: dict(net); P.appeler = lambda ips: appels.append(list(ips)); net = {'127.0.0.1': '02-00-00-00-00-01'}
s = P.Serveur(('127.0.0.1', 0), P.Page); threading.Thread(target=s.serve_forever, daemon=True).start(); U = f'http://127.0.0.1:{s.server_port}'
def lire(a, d=None, **h):
    try:
        with urllib.request.urlopen(urllib.request.Request(U + a, urllib.parse.urlencode(d).encode() if d is not None else None, h)) as r: return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def vieillir(n):
    for r in P.inscrits.values(): r['vu'] = time.time() - n
etat = lambda: json.loads(lire('/etat.json')[1]); noms = lambda k: [x['nom'] for x in etat()[k]]
def ok(t, v): print('ok  ' if v else 'RATÉ', t); R.append(v)
R = []
ok('inscription', lire('/presence', {'nom': ' <b>Léa</b> ', 'couleur': 'ff9f1c', 'police': 'bungee'})[0] == 200 and noms('presents') == ['<b>Léa</b>'])
ok('nom protégé dans la page', '<b>Léa' not in lire('/bureau')[1] and '&lt;b&gt;Léa' in lire('/bureau')[1])
ok('gardé sur le disque', json.loads(P.FICHIER.read_text(encoding='utf-8'))['02-00-00-00-00-01']['couleur'] == 'ff9f1c')
vieillir(210); ok('pâlit après 2 minutes', .4 < etat()['presents'][0]['signal'] < .6)
vieillir(301); ok('parti après 5 minutes', noms('partis') == ['<b>Léa</b>'] and not noms('presents'))
P.tour(); ok('premier tour : balaye tout le réseau', len(appels[-1]) == 254 and not noms('presents'))
P.tour(); ok('de retour au tour suivant', noms('presents') == ['<b>Léa</b>'] and appels[-1] == ['127.0.0.1'])
net.clear(); vieillir(301); P.tour(); ok('reste parti sans réponse', noms('partis') == ['<b>Léa</b>'])
ok('téléphone inconnu du réseau refusé', lire('/presence', {'nom': 'X'})[0] == 409)
ok('envoi depuis un autre site refusé', lire('/oublier', {'mac': '02-00-00-00-00-01'}, Origin='http://exemple.com')[0] == 403 and P.inscrits)
ok('administration cachée sous un autre nom', lire('/admin', Host='exemple.com')[0] == 404 and lire('/oublier', {'mac': '02-00-00-00-00-01'}, Host='exemple.com')[0] != 200 and P.inscrits)
ok('administration locale', lire('/admin')[0] == 200 and lire('/oublier', {'mac': '02-00-00-00-00-01'})[0] == 200 and not P.inscrits)
essais = []; P.voisins = lambda: essais.append(1) or ({'127.0.0.1': '02-00-00-00-00-01'} if len(essais) > 2 else {})
ok('téléphone trouvé seulement au 3e essai', lire('/presence', {'nom': 'Léa'})[0] == 200 and noms('presents') == ['Léa']); P.voisins = lambda: dict(net); net['127.0.0.1'] = '02-00-00-00-00-01'
def ouvrir(p): codes.append(lire(p)[0])
codes = []; T = [threading.Thread(target=ouvrir, args=(p,)) for p in ['/', *['/polices/%s.woff2' % f for f in P.POLICES]] * 8]; [t.start() for t in T]; [t.join() for t in T]
ok('8 téléphones ouvrent la page en même temps', codes == [200] * len(T))
lire('/presence', {'nom': 'Léa'}); ok('se retirer soi-même', lire('/retrait', {})[0] == 200 and not P.inscrits)
ok('fichiers hors de www refusés', lire('/../config.json')[0] == 404 and lire('/polices/../presence.py')[0] == 404 and lire('/polices/din.woff2')[0] == 200)
ok('limite d\'envois', [lire('/presence', {'nom': 'X'})[0] for _ in range(21)][-1] == 429)
P.RESEAU = '10.0.0.'; net.clear(); print('TOUT PASSE' if all(R) else 'ÉCHEC'); sys.exit(not all(R))
