import logging

from telegram import InputProfilePhotoStatic, Update
from telegram.ext import ContextTypes

import database

logger = logging.getLogger("ophiuchus.profile")

# Un état temporaire par utilisateur : chacun ne peut modifier que son compte.
_waiting_for_photo = {}


def _own_connection(update: Update):
    user = update.effective_user
    if not user:
        return None
    conn = database.get_connection_by_owner(user.id)
    if not conn or not conn.get("is_enabled"):
        return None
    return conn


async def _require_own_connection(update: Update):
    conn = _own_connection(update)
    if not conn:
        await update.effective_message.reply_text(
            "❌ Aucune connexion Telegram Business active trouvée pour ton compte. "
            "Connecte ton compte dans Paramètres > Automatisation des échanges."
        )
    return conn


async def setphoto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_own_connection(update)
    if not conn:
        return
    _waiting_for_photo[update.effective_user.id] = conn["connection_id"]
    await update.effective_message.reply_text(
        "🖼️ Envoie-moi maintenant la nouvelle photo de profil en tant que photo "
        "(pas comme fichier/document). Elle sera appliquée à ton propre compte Business.\n"
        "Envoie /cancelphoto pour annuler."
    )


async def cancelphoto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user:
        _waiting_for_photo.pop(user.id, None)
    await update.effective_message.reply_text("Modification de la photo annulée.")


async def receive_profile_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    if not user or not message or user.id not in _waiting_for_photo:
        return
    if not message.photo:
        await message.reply_text("❌ Envoie une photo Telegram, ou /cancelphoto pour annuler.")
        return

    connection_id = _waiting_for_photo[user.id]
    conn = database.get_connection_by_owner(user.id)
    if not conn or not conn.get("is_enabled") or conn["connection_id"] != connection_id:
        _waiting_for_photo.pop(user.id, None)
        await message.reply_text("❌ Ta connexion Business a changé ou est inactive. Relance /setphoto.")
        return

    try:
        source = await context.bot.get_file(message.photo[-1].file_id)
        photo_bytes = await source.download_as_bytearray()
        photo = InputProfilePhotoStatic(photo=bytes(photo_bytes))
        await context.bot.set_business_account_profile_photo(
            business_connection_id=connection_id,
            photo=photo,
        )
    except Exception as exc:
        logger.exception("Échec du changement de photo Business (user_id=%s)", user.id)
        await message.reply_text(
            "❌ Telegram a refusé le changement. Vérifie que tu as accordé "
            "le droit « Modifier la photo de profil » à Ophiuchus. "
            "La demande reste en attente : tu peux renvoyer une photo après avoir accordé le droit."
        )
        return

    _waiting_for_photo.pop(user.id, None)
    await message.reply_text("✅ Photo de profil de ton compte Business mise à jour.")


async def removephoto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_own_connection(update)
    if not conn:
        return
    try:
        await context.bot.remove_business_account_profile_photo(
            business_connection_id=conn["connection_id"]
        )
        await update.effective_message.reply_text(
            "✅ Demande de suppression envoyée. Si une ancienne photo existe, Telegram peut la remettre comme photo principale."
        )
    except Exception:
        logger.exception("Échec de la suppression de photo Business (user_id=%s)", update.effective_user.id)
        await update.effective_message.reply_text(
            "❌ Impossible de supprimer la photo. Vérifie que tu as accordé "
            "le droit « Modifier la photo de profil » à Ophiuchus."
        )


async def getphoto_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_own_connection(update)
    if not conn:
        return
    try:
        photos = await context.bot.get_user_profile_photos(user_id=conn["business_user_id"], limit=1)
        if not photos.total_count or not photos.photos:
            await update.effective_message.reply_text("Aucune photo de profil récupérable n'a été trouvée.")
            return
        # Le dernier groupe contient la photo la plus récente ; prendre la plus grande taille.
        file_id = photos.photos[0][-1].file_id
        await context.bot.send_photo(
            chat_id=update.effective_chat.id,
            photo=file_id,
            caption="🖼️ Photo de profil récupérée depuis ton compte Business.",
        )
    except Exception:
        logger.exception("Échec de récupération de photo Business (user_id=%s)", update.effective_user.id)
        await update.effective_message.reply_text(
            "❌ Telegram n'a pas permis de récupérer cette photo. Réessaie plus tard."
        )


async def setbio_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_own_connection(update)
    if not conn:
        return
    bio = " ".join(context.args)
    if len(bio) > 140:
        await update.effective_message.reply_text(
            f"❌ La bio ne peut pas dépasser 140 caractères (actuellement : {len(bio)})."
        )
        return
    try:
        await context.bot.set_business_account_bio(
            business_connection_id=conn["connection_id"],
            bio=bio,
        )
        await update.effective_message.reply_text(
            "✅ Bio mise à jour." if bio else "✅ Bio supprimée."
        )
    except Exception:
        logger.exception("Échec de la modification de bio Business (user_id=%s)", update.effective_user.id)
        await update.effective_message.reply_text(
            "❌ Impossible de modifier la bio. Vérifie que tu as accordé "
            "le droit « Modifier la bio » à Ophiuchus."
        )
