import logging

from telegram import InputPaidMediaPhoto, InputPaidMediaVideo, Update
from telegram.ext import ContextTypes

import database

logger = logging.getLogger("ophiuchus.paid_media")

# État temporaire du petit assistant d'envoi. Il est volontairement en mémoire :
# si le processus redémarre, l'utilisateur devra recommencer la préparation.
_pending = {}
MAX_STARS = 25000


def _connection_for(user_id):
    conn = database.get_connection_by_owner(user_id)
    if not conn or not conn.get("is_enabled") or not conn.get("can_reply"):
        return None
    return conn


async def start_paid_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not user:
        return
    conn = _connection_for(user.id)
    if not conn:
        await update.effective_message.reply_text(
            "❌ Aucune connexion Business active avec le droit de répondre. "
            "Vérifie /status et les autorisations Telegram."
        )
        return
    _pending[user.id] = {"connection_id": conn["connection_id"], "step": "media"}
    await update.effective_message.reply_text(
        "💎 Préparation d'un média payant\n\n"
        "Envoie-moi maintenant une photo ou une vidéo. "
        "Elle ne sera pas publiée dans cette conversation : je la préparerai "
        "pour l'envoyer au destinataire choisi.\n\n"
        "Envoi annulable avec /paidmedia_cancel."
    )


async def cancel_paid_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user:
        _pending.pop(user.id, None)
    await update.effective_message.reply_text("Préparation du média payant annulée.")


async def receive_paid_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    if not user or not message or user.id not in _pending:
        return

    state = _pending[user.id]
    if state.get("step") != "media":
        return

    if message.photo:
        state["media"] = InputPaidMediaPhoto(media=message.photo[-1].file_id)
        state["step"] = "recipient"
        await message.reply_text("Photo reçue. Envoie maintenant l'identifiant numérique ou le @username du destinataire.")
    elif message.video:
        state["media"] = InputPaidMediaVideo(media=message.video.file_id)
        state["step"] = "recipient"
        await message.reply_text("Vidéo reçue. Envoie maintenant l'identifiant numérique ou le @username du destinataire.")
    else:
        await message.reply_text("Format non pris en charge. Envoie une photo ou une vidéo, ou utilise /paidmedia_cancel.")


async def receive_paid_media_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    if not user or not message or user.id not in _pending:
        return

    state = _pending[user.id]
    value = (message.text or "").strip()

    if state.get("step") == "recipient":
        if not value or value.startswith("/"):
            await message.reply_text("Envoie un identifiant numérique ou un @username valide.")
            return
        if value.lstrip("-").isdigit():
            state["recipient"] = int(value)
        elif value.startswith("@") and len(value) > 1:
            state["recipient"] = value
        else:
            await message.reply_text("Format invalide. Utilise un ID numérique ou un @username.")
            return
        state["step"] = "price"
        await message.reply_text(f"Destinataire enregistré : {value}\nIndique le prix en Telegram Stars (de 1 à {MAX_STARS}).")
        return

    if state.get("step") != "price":
        return

    try:
        stars = int(value)
    except ValueError:
        await message.reply_text("Le prix doit être un nombre entier de Stars.")
        return
    if not 1 <= stars <= MAX_STARS:
        await message.reply_text(f"Le prix doit être compris entre 1 et {MAX_STARS} Stars.")
        return

    conn = _connection_for(user.id)
    if not conn or conn["connection_id"] != state.get("connection_id"):
        _pending.pop(user.id, None)
        await message.reply_text("❌ La connexion Business n'est plus active ou n'a plus le droit de répondre. Recommence avec /paidmedia.")
        return

    try:
        await context.bot.send_paid_media(
            chat_id=state["recipient"],
            star_count=stars,
            media=[state["media"]],
            business_connection_id=state["connection_id"],
        )
    except Exception:
        logger.exception("Échec de l'envoi du média payant pour user_id=%s", user.id)
        await message.reply_text(
            "❌ Telegram n'a pas accepté l'envoi. Vérifie le destinataire, "
            "la connexion Business et ses autorisations. La préparation est conservée : "
            "tu peux réessayer en envoyant à nouveau le prix."
        )
        return

    _pending.pop(user.id, None)
    await message.reply_text(
        f"✅ Média payant envoyé au destinataire {state['recipient']} "
        f"pour {stars} Telegram Stars, au nom de ton compte Business."
    )
