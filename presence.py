#!/usr/bin/env python3
"""PresencePusher : qui est au bureau, d'après les téléphones présents sur le Wi-Fi.
python presence.py, puis /ecran pour la télé, / pour s'inscrire, /bureau pour la liste, /admin sur cet ordinateur seulement."""
import html, http.server, json, os, re, socket, socketserver, subprocess, sys, threading, time, traceback, urllib.parse, urllib.request
from pathlib import Path
ICI = Path(__file__).resolve().parent; WWW = ICI / 'www'
DATA = Path(os.environ.get('PRESENCE_DATA', ICI / 'data')); FICHIER = DATA / 'inscrits.json'
PALIR, ABSENT = 120, 300      # secondes sans réponse : le nom s'assombrit, puis tombe au bas de l'écran
TOUR = 20                     # secondes entre deux vérifications
COULEURS = {'40e0d0': 'Turquoise', 'ff5a4f': 'Rouge', 'ff9f1c': 'Orange', 'ffe14d': 'Jaune', 'a8e10c': 'Lime', '2ed573': 'Vert', '4da3ff': 'Bleu', '9b8cff': 'Indigo', 'd18bff': 'Mauve', 'ff6ec7': 'Rose', 'ffb199': 'Pêche', 'ffffff': 'Blanc'}
POLICES = {'dingras': 'DIN', 'montserrat': 'Montserrat', 'playfair': 'Playfair', 'bebas': 'Bebas Neue', 'lobster': 'Lobster', 'marker': 'Marker', 'pixel': 'Pixel', 'gothique': 'Gothique', 'spacemono': 'Space Mono', 'monoton': 'Monoton', 'bungee': 'Bungee', 'orbitron': 'Orbitron', 'amatic': 'Amatic'}

def lire(f, defaut):
    try: return json.loads(Path(f).read_text(encoding='utf-8'))
    except FileNotFoundError: return defaut      # un fichier abîmé arrête le programme au lieu d'être écrasé
def mon_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.connect(('192.0.2.1', 9)); return s.getsockname()[0]      # rien n'est envoyé : demande seulement quelle carte réseau servirait
    except OSError: return '127.0.0.1'
    finally: s.close()
CFG = {'titre': 'Au bureau', 'port': 1984, 'reseau': '', 'lat': None, 'lon': None, **lire(ICI / 'config.json', {})}
IP = mon_ip(); RESEAU = CFG['reseau'] or IP.rsplit('.', 1)[0] + '.'
verrou = threading.RLock(); inscrits = lire(FICHIER, {})      # {mac: {nom, couleur, police, vu}}

def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
def garder():
    with verrou:
        DATA.mkdir(parents=True, exist_ok=True); t = FICHIER.with_suffix('.tmp')
        t.write_text(json.dumps(inscrits, ensure_ascii=False, indent=1), encoding='utf-8'); os.replace(t, FICHIER)

# ---------- réseau ----------
def voisins():
    """{ip: mac} des appareils qui ont répondu à cet ordinateur."""
    if sys.platform == 'win32': t = voisins_windows()
    elif sys.platform == 'linux':
        o = subprocess.run(['ip', '-4', 'neigh'], capture_output=True, text=True).stdout
        t = re.findall(r'^(\S+) .*lladdr (\S+).* (?:REACHABLE|STALE)', o, re.M)
    else: t = re.findall(r'\((\S+)\) at ([0-9a-f:]+) ', subprocess.run(['arp', '-an'], capture_output=True, text=True).stdout)
    return {ip: '-'.join(x.zfill(2) for x in re.split('[:-]', mac.lower())) for ip, mac in t if ip.startswith(RESEAU) and not ip.endswith('.255')}
def voisins_windows():
    """Windows liste aussi un téléphone parti tant qu'il n'a pas fini de l'attendre : on ne garde que les états 4 (périmé, mais confirmé au dernier tour) et 5 (joignable)."""
    import ctypes, struct
    L = ctypes.WinDLL('iphlpapi'); t = ctypes.c_void_p()
    if L.GetIpNetTable2(2, ctypes.byref(t)): return []
    try:
        o = []
        for k in range(ctypes.c_uint32.from_address(t.value).value):
            b = ctypes.string_at(t.value + 8 + 88 * k, 88); lg, etat = struct.unpack_from('<II', b, 72)
            if lg == 6 and etat in (4, 5): o.append(('.'.join(map(str, b[4:8])), b[40:46].hex('-')))
        return o
    finally: L.FreeMibTable(t)
def appeler(ips):
    """Un paquet UDP vide vers chaque adresse : le système doit alors vérifier que l'appareil répond (ARP), même s'il ignore le ping. Réponse lue au tour suivant."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for ip in ips:
        try: s.sendto(b'', (ip, 9))
        except OSError: pass
        time.sleep(.005)
    s.close()
def tour(e={'ips': set(), 'complet': False, 'balaye': 0, 'appel': 0}):
    """Lit qui a répondu au dernier appel, puis rappelle les téléphones inscrits ; tout le réseau aux 2 minutes."""
    now = time.time()
    if now - e['appel'] < 300:      # après une veille de l'ordinateur, les vieilles réponses ne comptent pas
        net = voisins()
        with verrou:
            for ip, m in net.items():
                if m in inscrits and (ip in e['ips'] or e['complet']): inscrits[m]['vu'] = now; e['ips'].add(ip)
            garder()
    e['complet'] = now - e['balaye'] > 120
    if e['complet']: e['balaye'] = now; appeler(RESEAU + str(i) for i in range(1, 255))
    else: appeler(list(e['ips']))
    e['appel'] = time.time()

# ---------- météo (facultative : lat et lon dans config.json) ----------
ciel = {'texte': '', 't': 0, 'ciel': {}}
def meteo():
    if CFG['lat'] is None or CFG['lon'] is None or time.time() - ciel['t'] < 900: return
    ciel['t'] = time.time() - 600      # en cas d'échec, nouvel essai dans 5 minutes
    q = urllib.parse.urlencode({'latitude': CFG['lat'], 'longitude': CFG['lon'], 'current': 'temperature_2m,weather_code,is_day,wind_speed_10m', 'daily': 'weather_code,temperature_2m_max', 'forecast_days': 2, 'timezone': 'auto'})
    with urllib.request.urlopen('https://api.open-meteo.com/v1/forecast?' + q, timeout=10) as r: j = json.load(r)
    c, d = j['current'], j['daily']
    t = lambda w: next(n for lim, n in ((0, 'ciel dégagé'), (2, 'quelques nuages'), (3, 'couvert'), (48, 'brouillard'), (57, 'bruine'), (67, 'pluie'), (77, 'neige'), (82, 'averses'), (86, 'averses de neige'), (99, 'orage')) if w <= lim)
    ciel.update(t=time.time(), ciel={'code': c['weather_code'], 'jour': c['is_day'], 'vent': c['wind_speed_10m']},
                texte=[f"{round(c['temperature_2m'])} °C, {t(c['weather_code'])}", f"Demain : {round(d['temperature_2m_max'][1])} °C, {t(d['weather_code'][1])}"])

# ---------- état montré à l'écran ----------
def etat():
    now = time.time(); g = {}
    with verrou:
        for r in sorted(inscrits.values(), key=lambda r: r['vu']): g[r['nom']] = dict(r)      # deux appareils au même nom : le plus récent compte
    o = {'t': now, 'titre': CFG['titre'], 'meteo': ciel['texte'] or ['', ''], 'ciel': ciel['ciel'], 'presents': [], 'partis': [], 'qr': qr()}
    for n in sorted(g):
        r = g[n]; age = now - r['vu']; x = {'nom': n, 'couleur': '#' + r['couleur'], 'police': r['police']}
        if age < ABSENT: o['presents'].append({**x, 'signal': round(min(1, (ABSENT - age) / (ABSENT - PALIR)), 2)})
        else: o['partis'].append(x)
    return o
def qr(c={}):
    if 'm' not in c:
        try: import segno; c['m'] = [''.join('1' if v else '0' for v in l) for l in segno.make(f"http://{IP}:{CFG['port']}/").matrix]
        except ImportError: c['m'] = []; log('segno absent : pas de QR code à l\'écran (pip install segno)')
    return c['m']

# ---------- pages ----------
PAGE = '''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>%s</title><style>''' % html.escape(CFG['titre']) + \
    ''.join('@font-face{font-family:%s;src:url(/polices/%s.woff2)}' % (k, k) for k in ['din', *POLICES]) + '''
body{background:#111;color:#eee;font:18px din,system-ui;max-width:520px;margin:auto;padding:20px}a{color:#40e0d0}small{color:#aaa}.c,.f{display:grid;grid-template-columns:repeat(6,1fr);gap:8px}.f{grid-template-columns:1fr 1fr}
input,button{font:inherit;width:100%;box-sizing:border-box;margin:6px 0;padding:12px;border-radius:8px;border:1px solid #555;background:#222;color:#eee}button{background:#ff3b30;border:0;font-weight:700}.g{background:#444}
.c input,.f input{position:absolute;opacity:0;width:1px;height:1px}.c span{display:block;aspect-ratio:1;border-radius:50%;border:3px solid #111}.f span{display:block;padding:12px 8px;background:#222;border:2px solid #222;border-radius:8px;overflow:hidden;white-space:nowrap;font-size:20px;line-height:28px;height:28px}
.c :checked+span{outline:3px solid #fff}.f :checked+span{border-color:#fff}input:focus-visible+span{outline:3px solid #4da3ff}.n{font-size:32px;line-height:1.3;margin:10px 0;overflow-wrap:anywhere}</style>'''
FORM = '''<form method="post" action="/presence"><h2>S'identifier</h2><input name="nom" maxlength="40" required aria-label="Ton nom" placeholder="Ton nom"><p>Ta couleur à l'écran</p><div class="c">''' + \
    ''.join(f'<label><input type="radio" name="couleur" value="{k}" aria-label="{v}"{" checked" if k == "40e0d0" else ""}><span style="background:#{k}"></span></label>' for k, v in COULEURS.items()) + '</div><p>Ta typo à l\'écran</p><div class="f">' + \
    ''.join(f'<label><input type="radio" name="police" value="{k}" aria-label="{v}"{" checked" if k == "dingras" else ""}><span title="{v}" style="font-family:{k}">{v}</span></label>' for k, v in POLICES.items()) + '''</div>
<button>Associer ce téléphone</button><small>Avec ton propre téléphone, sur le Wi-Fi du bureau. Ton nom s'affiche à l'écran et sur la <a href="/bureau">page « Au bureau »</a> quand ton téléphone est connecté. C'est facultatif. Si quelqu'un a déjà ton nom, ajoute une initiale.</small></form>
<form method="post" action="/retrait"><button class="g">Me retirer</button></form>
<script>var N=document.querySelector('[name=nom]'),S=document.querySelectorAll('.f span');function voir(){var c=document.querySelector('[name=couleur]:checked').value;S.forEach(function(s){s.textContent=N.value.trim()||s.title;s.style.color='#'+c})}
N.oninput=voir;document.querySelectorAll('[name=couleur]').forEach(function(x){x.onchange=voir});voir()</script>'''
RETOUR = '<p><a href="/">Retour</a></p>'
recent = {}
class Page(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'; timeout = 30; server_version = 'PresencePusher'; sys_version = ''
    def log_message(self, *a): pass
    def out(self, code, body, ctype='text/html; charset=utf-8', cache='no-store'):
        self.send_response(code)
        for k, v in (('Content-Type', ctype), ('Content-Length', str(len(body))), ('Cache-Control', cache), ('X-Content-Type-Options', 'nosniff'), ('X-Frame-Options', 'DENY')): self.send_header(k, v)
        self.send_header('Connection', 'close'); self.close_connection = True      # une connexion gardée puis expirée pendant qu'on remplit le formulaire ferait rater l'envoi
        self.end_headers(); self.wfile.write(body)
    def page(self, code, s): self.out(code, (PAGE + s).encode())
    def local(self):
        """Cet ordinateur, par son adresse locale : une page web d'ailleurs ne peut pas se faire passer pour lui."""
        return self.client_address[0] == '127.0.0.1' and self.headers.get('Host', '').rsplit(':', 1)[0] in ('localhost', '127.0.0.1')
    def do_GET(self):
        a = self.path.split('?')[0]; m = re.match(r'^/polices/([a-z]{2,20}\.woff2)$', a)
        if self.client_address[0] != '127.0.0.1' and not self.client_address[0].startswith(RESEAU): return self.page(403, 'Réservé au réseau du bureau.')
        if a == '/': return self.page(200, FORM)
        if a == '/ecran': return self.out(200, (WWW / 'ecran.html').read_bytes())
        if a == '/etat.json': return self.out(200, json.dumps(etat(), ensure_ascii=False).encode(), 'application/json')
        if m and (WWW / 'polices' / m.group(1)).exists(): return self.out(200, (WWW / 'polices' / m.group(1)).read_bytes(), 'font/woff2', 'max-age=86400')
        if a == '/bureau':
            L = etat()['presents']
            return self.page(200, '<meta http-equiv="refresh" content="30"><h2>%s%s</h2>%s<small>Les personnes inscrites dont le téléphone est sur le Wi-Fi du bureau, à environ %d minutes près.</small>' % (html.escape(CFG['titre']), f' ({len(L)})' if L else '',
                ''.join('<p class="n" style="font-family:%s,din;color:%s">%s</p>' % (x['police'], x['couleur'], html.escape(x['nom'])) for x in L) or '<p>Personne pour l\'instant.</p>', ABSENT // 60))
        if a == '/admin' and self.local():
            with verrou: L = sorted(inscrits.items(), key=lambda x: -x[1]['vu'])
            return self.page(200, '<h2>Inscrits</h2>' + (''.join('<form method="post" action="/oublier"><input type="hidden" name="mac" value="%s"><p>%s, vu %s</p><button class="g">Retirer</button></form>' % (m, html.escape(r['nom']), time.strftime('%d/%m à %H:%M', time.localtime(r['vu']))) for m, r in L) or '<p>Personne.</p>'))
        self.page(404, 'Page inconnue.')
    def do_POST(self):
        try: n = int(self.headers.get('Content-Length', ''))
        except ValueError: n = -1
        if not 0 <= n <= 4096: self.close_connection = True; return self.page(413, 'Trop long.')
        q = urllib.parse.parse_qs(self.rfile.read(n).decode('utf-8', 'replace')); g = lambda k, l: re.sub(r'\s+', ' ', q.get(k, [''])[0]).strip()[:l]
        ip, now = self.client_address[0], time.time(); o = self.headers.get('Origin')
        if o and o != 'http://' + self.headers.get('Host', ''): return self.page(403, 'Refusé.')
        if self.path == '/oublier' and self.local():
            with verrou: inscrits.pop(g('mac', 20), None); garder()
            return self.page(200, '<h2>Retiré.</h2><p><a href="/admin">Retour</a></p>')
        with verrou:
            h = recent[ip] = [x for x in recent.get(ip, []) if now - x < 600]
            if len(h) >= 20: return self.page(429, 'Doucement ! Réessaie dans 10 minutes.')
            h.append(now)
        if self.path not in ('/presence', '/retrait') or self.path == '/presence' and not g('nom', 40): return self.page(400, 'Il manque quelque chose.' + RETOUR)
        for _ in range(4):      # le système peut être en train de vérifier l'adresse de ce téléphone
            mac = voisins().get(ip)
            if mac: break
            appeler([ip]); time.sleep(.7)
        if not mac: return self.page(409, '<h2>Téléphone introuvable.</h2><p>Connecte-toi au Wi-Fi du bureau avec ton téléphone, sans VPN, puis réessaie.</p>' + RETOUR)
        with verrou:
            if self.path == '/retrait': inscrits.pop(mac, None)
            else: inscrits[mac] = {'nom': g('nom', 40), 'couleur': g('couleur', 6) if g('couleur', 6) in COULEURS else '40e0d0', 'police': g('police', 20) if g('police', 20) in POLICES else 'dingras', 'vu': now}
            garder()
        self.page(200, ('<h2>C\'est noté.</h2><p>Ton téléphone est associé. Pour voir qui est là : <a href="/bureau">Au bureau</a></p>' if self.path == '/presence' else '<h2>Tu es retiré de la liste.</h2>') + RETOUR)

class Serveur(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    request_queue_size = 128      # 5 par défaut : un seul téléphone qui ouvre la page (14 polices) se ferait refuser des connexions
    allow_reuse_address = sys.platform != 'win32'      # sous Windows, cette option laisserait deux copies tourner ensemble
    def handle_error(self, *a): pass
def main():
    s = Serveur(('', CFG['port']), Page); threading.Thread(target=s.serve_forever, daemon=True).start()
    log(f"écran http://{IP}:{CFG['port']}/ecran, inscription http://{IP}:{CFG['port']}/, administration http://localhost:{CFG['port']}/admin, réseau {RESEAU}0/24")
    while True:
        for f in (tour, meteo):
            try: f()
            except Exception: traceback.print_exc()
        time.sleep(TOUR)
if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: pass
