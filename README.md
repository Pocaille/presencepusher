# PresencePusher
Un écran qui montre qui est au bureau, d'après les téléphones présents sur le Wi-Fi.

![L'écran, avec des noms inventés](docs/ecran.png)

Chacun s'inscrit lui-même en scannant le QR code, puis choisit sa couleur et sa typo. Les noms des présents sont au milieu. Après 2 minutes sans réponse du téléphone, le nom s'assombrit ; après 5 minutes, il tombe au bas de l'écran. Au retour, il remonte et bouscule les autres. Le décor suit la météo.

## Démarrer
Il faut Python 3.9 ou plus récent, sur un ordinateur toujours allumé et branché au même réseau que le Wi-Fi du bureau.

```
pip install -r requirements.txt
python presence.py
```

| Page | Pour |
|---|---|
| `/ecran` | la télé, dans un navigateur en plein écran |
| `/` | s'inscrire ou se retirer, avec son propre téléphone |
| `/bureau` | la liste des présents |
| `/admin` | retirer quelqu'un, seulement sur l'ordinateur lui-même (`http://localhost:1984/admin`) |

Réglages facultatifs : copier `config.exemple.json` sous le nom `config.json`.
- `titre` et `port` : le titre des pages et le port.
- `reseau` : le début des adresses, par exemple `"192.168.1."`. Vide, il est trouvé tout seul.
- `lat` et `lon` : la position pour la météo (open-meteo.com). Sans elles, il n'y a ni météo ni décor.

## Comment ça marche
Toutes les 20 secondes, le programme envoie un paquet vide aux téléphones inscrits (à tout le réseau aux 2 minutes) et regarde lesquels ont répondu au niveau du réseau local (ARP). Rien n'est à installer sur les téléphones.

## Limites
- Réseau de 254 adresses (/24), sans isolation entre les appareils Wi-Fi.
- La détection est éprouvée sous Windows. Sur Mac et Linux, elle lit la table ARP du système et un départ peut prendre plus de temps à paraître.
- Un téléphone qui change d'adresse Wi-Fi privée doit être réinscrit. Sur iPhone, choisir « Fixe » pour ce réseau.
- Les pages sont en HTTP, sans mot de passe : quiconque est sur le réseau voit les noms.

## Vie privée
L'inscription est volontaire et chacun peut se retirer. Le nom, la couleur, la typo, l'adresse Wi-Fi du téléphone et sa dernière présence restent dans `data/inscrits.json`, hors de git. Il n'y a pas d'historique.

## Essai
`python tests/test_presence.py` vérifie tout sans téléphone ni réseau.

Les polices sont libres, voir [leurs licences](www/polices/LICENCES.md).
