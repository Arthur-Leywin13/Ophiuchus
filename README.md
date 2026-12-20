# Ophiuchus 🎩 — Majordome IA via Telegram Secretary Mode

Assistant IA de @baek_siyun basé sur le **Secretary Mode** de Telegram
(Bot API ≥ 9.0, généralisé à tous les comptes — Premium ou non — depuis
Bot API 10.0, mai 2026) et l'API **Groq**.

Quand tu connectes ton compte Telegram à ce bot (Paramètres >
**Automatisation des échanges**), il devient ton secrétaire virtuel : il
reçoit tes messages privés, génère une réponse via Groq, et répond **en
ton nom** (pas comme un message venant du bot).

**Aucun compte Telegram Premium n'est nécessaire** — c'est la nouveauté
introduite par Telegram en 2026 : *"Allowed Secretary Bots to manage
accounts of users without a Telegram Premium subscription."*

---

## 1. Activer "Secretary Mode" dans @BotFather

1. Ouvre [@BotFather](https://t.me/BotFather)
2. `/mybots` → sélectionne ton bot
3. **Bot Settings → Secretary Mode**
4. Active la fonctionnalité

## 2. Connecter ton compte au bot

1. Sur ton téléphone : **Paramètres → Automatisation des échanges**
2. Renseigne le nom d'utilisateur de ton bot
3. Choisis les **échanges auxquels le bot a accès** :
   - *Tous les échanges privés, sauf...* (avec une liste d'exclusions)
   - *Uniquement les échanges sélectionnées*
4. Valide

Le bot reçoit alors un update `business_connection` avec un
`connection_id`, et un objet `rights` précisant les permissions accordées
(notamment `can_reply` — répondre en ton nom).

## 3. Installation

```bash
pip install -r requirements.txt
cp .env.example .env
```

Remplis `.env` :
- `BOT_TOKEN` : le token donné par @BotFather
- `GROQ_API_KEY` : ta clé sur [console.groq.com](https://console.groq.com)
- `OWNER_ID` : déjà pré-rempli avec ton ID (1877208776)

## 4. Lancer le bot

```bash
python bot.py
```

## 5. Tester

1. Envoie `/start` au bot en DM (toi, le propriétaire) → il t'accueille.
2. Connecte ton compte au bot (étape 2 ci-dessus).
3. Envoie `/status` → tu dois voir la connexion active et le droit de
   répondre accordé (`can_reply`).
4. Demande à quelqu'un de t'écrire un message privé — Ophiuchus doit
   répondre automatiquement à ta place.

---

## Commandes disponibles (réservées à ton compte)

| Commande | Effet |
|---|---|
| `/status` | État de la connexion, droits accordés, modes, config actuelle |
| `/ai_on` / `/ai_off` | Active/désactive l'IA |
| `/automode` / `/manualmode` | Mode automatique ou manuel |
| `/setprompt <texte>` | Change le prompt système d'Ophiuchus |
| `/setdelay <secondes>` | Délai avant l'envoi de la réponse |
| `/setmodel <modèle>` | Change le modèle Groq utilisé |
| `/setmaxcontext <n>` | Nombre de messages conservés en contexte |
| `/takeover <chat_id>` | Met en pause les réponses auto pour une conversation précise |
| `/release <chat_id>` | Rend la main à Ophiuchus pour cette conversation |

## Médias payants dans les DM

Ophiuchus peut préparer puis envoyer une photo ou une vidéo payante au nom
du compte Business connecté, grâce à la méthode Telegram Bot API
`sendPaidMedia`.

1. Envoie `/paidmedia` au bot en conversation privée.
2. Envoie une photo ou une vidéo au bot.
3. Indique l'ID numérique Telegram du destinataire.
4. Indique le prix en Telegram Stars (1 à 25 000).

Le bot envoie ensuite le média dans la conversation privée via la
`business_connection_id` de ton compte. Utilise `/paidmedia_cancel` pour
annuler la préparation.

**Important :** le média source doit être envoyé au bot avant la vente.
Un média déjà envoyé gratuitement dans un DM ne peut pas être transformé
rétroactivement en média payant. Cette première version gère une photo ou
une vidéo par envoi, pas les albums. La préparation en cours est conservée
en mémoire uniquement et sera perdue si le bot redémarre.

L'envoi dépend des droits accordés à la Business Connection et de
l'acceptation de la requête par Telegram. Les Telegram Stars reçues lors
d'un envoi privé sont créditées au solde du bot selon les règles de
Telegram, pas automatiquement au solde Stars du compte Business.

## Gestion du profil Telegram Business

Chaque utilisateur qui connecte son propre compte peut gérer uniquement ce profil :

1. `/setphoto` puis envoie une photo au bot pour remplacer la photo de profil.
2. `/removephoto` pour demander la suppression de la photo principale.
3. `/getphoto` pour récupérer et recevoir la photo de profil la plus récente accessible.
4. `/setbio <texte>` pour modifier la bio (maximum 140 caractères). Utilise `/setbio` sans texte pour l'effacer.
5. `/cancelphoto` pour annuler une modification de photo en attente.

Pour modifier la photo, accorde à Ophiuchus le droit Business **Modifier la photo de profil** (`can_edit_profile_photo`). Pour la bio, accorde **Modifier la bio** (`can_edit_bio`). La récupération utilise `getUserProfilePhotos`; Telegram peut ne pas rendre une photo accessible dans certains cas. La Bot API ne fournit pas de méthode permettant de lire directement la bio actuelle.

Les commandes retrouvent la connexion via l'identifiant Telegram du propriétaire : elles ne permettent pas de modifier le profil d'un autre utilisateur. La photo envoyée après `/setphoto` est temporairement conservée en mémoire pendant l'opération ; après un redémarrage, il faut relancer la commande.

---
 
## Notes techniques

- **business_connection_id** : chaque update (`business_message`,
  `edited_business_message`, `business_connection`) porte cet identifiant,
  repassé à `bot.send_message(..., business_connection_id=...)` pour
  répondre au nom du compte connecté.
- **rights.can_reply** : le champ moderne (remplace l'ancien `can_reply`
  déprécié en Bot API 9.0) indiquant si le bot peut répondre. Le bot
  vérifie ce droit avant chaque tentative de réponse.
- **Rate limits Groq** : gérés avec backoff exponentiel (3 tentatives) sur
  les erreurs 429 ; en cas d'échec définitif, Ophiuchus ne répond pas plutôt
  que d'envoyer un message d'erreur.
- **Logs** : aucun contenu de token/clé API n'est loggé.
- **Persistance** : SQLite (`ophiuchus.db`), une ligne par connexion,
  historique limité par `max_context` messages par conversation.


## Remboursements Telegram Stars

La commande `/refund <user_id> <telegram_payment_charge_id>` appelle la méthode officielle Telegram `refundStarPayment`. Elle est réservée au propriétaire du bot (variable `OWNER_ID`). Les deux valeurs sont obligatoires : l'ID Telegram de l'acheteur et l'identifiant exact de la transaction. Le remboursement ne peut pas être déclenché avec le seul ID de l'acheteur. Il ne faut annoncer un remboursement qu'après confirmation positive de Telegram. Une transaction déjà remboursée ou un identifiant incorrect sera refusé par l'API.

Pour les achats de médias payants, l'update `purchased_paid_media` fournit l'acheteur et le payload, mais pas à lui seul le `telegram_payment_charge_id`. Utilise d’abord `/startransactions` pour lister les 100 dernières transactions et retrouver l’ID de l’acheteur et le charge ID correspondant, puis utilise la commande de remboursement. Les Stars remboursées retournent à l'acheteur selon le mécanisme de Telegram.
