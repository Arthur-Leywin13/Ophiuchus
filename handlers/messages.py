import asyncio
import logging
import time

from telegram import Update
from telegram.ext import ContextTypes

import config
import database
import business
import groq_ai

logger = logging.getLogger("ophiuchus.messages")


async def handle_business_connection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Déclenché quand un compte Business connecte, déconnecte, ou modifie les
    droits accordés au bot. Objet : update.business_connection (BusinessConnection).
    """
    bc = update.business_connection
    if bc is None:
        return

    # rights.can_reply remplace l'ancien champ can_reply (déprécié en Bot API 9.0)
    can_reply = bool(bc.rights.can_reply) if bc.rights else False

    business.handle_connection_update(
        connection_id=bc.id,
        business_user_id=bc.user.id,
        is_enabled=bc.is_enabled,
        can_reply=can_reply,
    )

    # Notifie le propriétaire du bot (pas le compte Business lui-même)
    try:
        if bc.is_enabled:
            await context.bot.send_message(
                chat_id=config.OWNER_ID,
                text=f"🔗 Nouvelle Business Connection active : `{bc.id}`\n"
                     f"Compte : {bc.user.first_name} (id {bc.user.id})",
                parse_mode="Markdown",
            )
        else:
            await context.bot.send_message(
                chat_id=config.OWNER_ID,
                text=f"🔌 Business Connection désactivée : `{bc.id}`",
                parse_mode="Markdown",
            )
    except Exception:
        logger.exception("Impossible de notifier le propriétaire de la Business Connection")


async def handle_business_messages_deleted(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Update reçu quand des messages Business sont supprimés — on logue seulement."""
    deleted = update.deleted_business_messages
    if deleted:
        logger.info(
            "Messages Business supprimés : connection=%s chat=%s ids=%s",
            deleted.business_connection_id, deleted.chat.id, deleted.message_ids
        )


ABSENCE_THROTTLE_SECONDS = 3600  # 1 heure


async def handle_business_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Déclenché pour chaque message dans une conversation Secretary Mode
    (update.business_message) — aussi bien les messages reçus des
    correspondants que ceux envoyés par le propriétaire lui-même depuis son
    propre Telegram. On ignore les messages édités ici — gérés séparément
    si besoin.
    """
    message = update.business_message
    if message is None:
        return

    connection_id = message.business_connection_id
    if not connection_id:
        return

    conn = database.get_business_connection(connection_id)
    if not business.connection_allows_reply(conn):
        if conn and conn.get("is_enabled") and not conn.get("can_reply"):
            logger.info(
                "Connexion %s active mais sans droit 'can_reply' accordé, message ignoré.",
                connection_id
            )
        else:
            logger.info("Connexion %s inactive ou inconnue, message ignoré.", connection_id)
        return

    # Ne jamais réagir aux messages envoyés par le propriétaire lui-même
    # depuis son propre Telegram — seuls les messages des correspondants
    # doivent déclencher l'absence ou l'IA.
    if message.from_user and message.from_user.id == conn.get("business_user_id"):
        return

    text = message.text
    if not text:
        return  # médias, stickers, etc. non traités par l'IA pour l'instant

    chat_id = message.chat_id
    now = int(time.time())

    # --- Mode Absence : message + sticker, au plus une fois par heure et par correspondant ---
    if conn.get("absence_mode"):
        last_sent = database.get_last_absence_sent(connection_id, chat_id)
        if last_sent is None or (now - last_sent) >= ABSENCE_THROTTLE_SECONDS:
            absence_message = conn.get("absence_message") or config.DEFAULT_ABSENCE_MESSAGE
            try:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=absence_message,
                    business_connection_id=connection_id,
                )
                sticker_id = conn.get("absence_sticker_file_id")
                if sticker_id:
                    await context.bot.send_sticker(
                        chat_id=chat_id,
                        sticker=sticker_id,
                        business_connection_id=connection_id,
                    )
                database.set_last_absence_sent(connection_id, chat_id, now)
            except Exception:
                logger.exception(
                    "Échec de l'envoi du message d'absence (connection=%s, chat=%s)",
                    connection_id, chat_id
                )

    if not conn.get("ai_enabled"):
        return  # IA désactivée pour cette connexion

    if conn.get("mode") == "manual":
        return  # le propriétaire gère manuellement

    if database.is_chat_paused(connection_id, chat_id):
        return  # le propriétaire a repris la main sur cette conversation précise

    max_context = int(database.get_setting("max_context", config.DEFAULT_MAX_CONTEXT))
    system_prompt = conn.get("system_prompt") or config.SYSTEM_PROMPT_DEFAULT
    model = database.get_setting("groq_model", config.DEFAULT_GROQ_MODEL)
    delay = float(database.get_setting("reply_delay", config.DEFAULT_REPLY_DELAY))

    database.add_history(connection_id, chat_id, "user", text, max_context)
    history = database.get_history(connection_id, chat_id)

    reply = await groq_ai.generate_reply(system_prompt, history[:-1], text, model)
    if not reply:
        logger.warning("Aucune réponse générée pour connection=%s chat=%s", connection_id, chat_id)
        return

    if delay > 0:
        await asyncio.sleep(delay)

    try:
        # Le paramètre business_connection_id est ce qui permet d'envoyer
        # le message AU NOM du compte connecté, et non comme un message du bot.
        await context.bot.send_message(
            chat_id=chat_id,
            text=reply,
            business_connection_id=connection_id,
        )
        database.add_history(connection_id, chat_id, "assistant", reply, max_context)
    except Exception:
        logger.exception(
            "Échec de l'envoi de la réponse (connection=%s, chat=%s)",
            connection_id, chat_id
        )
