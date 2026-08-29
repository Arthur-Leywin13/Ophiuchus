"""
Utilitaires pour la gestion du Secretary Mode Telegram (updates Business).

Rappels sur le fonctionnement officiel (Bot API >= 9.0, mai 2026) :
- Le réglage s'active côté développeur dans @BotFather : "Secretary Mode".
  Depuis Bot API 10.0, cette fonctionnalité NE nécessite PLUS que l'utilisateur
  ait Telegram Premium.
- Quand un utilisateur connecte son compte au bot (ou modifie les droits
  accordés) via Paramètres > Automatisation des échanges, le bot reçoit un
  update `business_connection` contenant un objet BusinessConnection
  (id, user, user_chat_id, date, is_enabled, rights).
- Les messages envoyés par les correspondants arrivent via des updates
  `business_message` (et `edited_business_message`), chacun portant un champ
  `business_connection_id`.
- Pour répondre AU NOM du compte connecté, on passe ce même
  `business_connection_id` à `bot.send_message(...)`.
- Le champ `rights.can_reply` (remplace l'ancien `can_reply` déprécié en
  Bot API 9.0) indique si le bot est autorisé à répondre. Le bot ne doit
  jamais tenter d'agir sans ce droit — Telegram rejette de toute façon la
  requête côté serveur, mais on vérifie côté bot pour éviter des appels
  inutiles et logguer proprement.
"""

import logging

import database

logger = logging.getLogger("ophiuchus.business")


def connection_allows_reply(connection: dict) -> bool:
    """Vérifie qu'une connexion est active ET que le droit de répondre a été accordé."""
    if not connection:
        return False
    return bool(connection.get("is_enabled")) and bool(connection.get("can_reply"))


def handle_connection_update(connection_id: str, business_user_id: int, is_enabled: bool, can_reply: bool):
    """Enregistre/actualise l'état d'une connexion Secretary Mode."""
    database.upsert_business_connection(connection_id, business_user_id, is_enabled, can_reply)
    if is_enabled:
        logger.info(
            "Connexion Secretary Mode active : %s (user_id=%s, can_reply=%s)",
            connection_id, business_user_id, can_reply
        )
    else:
        logger.info("Connexion Secretary Mode désactivée/déconnectée : %s", connection_id)


def get_or_create_defaults(connection_id: str) -> dict:
    """Renvoie la config d'une connexion, avec valeurs par défaut si absente."""
    conn = database.get_business_connection(connection_id)
    if conn is None:
        return {
            "connection_id": connection_id,
            "is_enabled": 1,
            "ai_enabled": 1,
            "mode": "auto",
            "system_prompt": None,
        }
    return conn
