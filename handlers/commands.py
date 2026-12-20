import logging

from telegram import Update
from telegram.ext import ContextTypes

import config
import database

logger = logging.getLogger("ophiuchus.commands")

# État en mémoire : quel utilisateur attend d'envoyer quoi (message d'absence, sticker...)
# Clé : user_id Telegram -> "absence_message" | "sticker" | None
_awaiting_input = {}


def _get_own_connection(update: Update):
    """
    Chaque utilisateur qui a connecté SON PROPRE compte au bot ne gère que sa
    propre connexion — retrouvée via business_user_id == son id Telegram.
    C'est ce qui permet à chacun de définir un message/sticker d'absence qui
    lui est propre, indépendamment des autres utilisateurs du bot.
    """
    if update.effective_user is None:
        return None
    return database.get_connection_by_owner(update.effective_user.id)


async def _require_connection(update: Update):
    conn = _get_own_connection(update)
    if not conn:
        await update.message.reply_text(
            "❌ Aucune connexion active trouvée pour ton compte.\n"
            "Connecte d'abord ton compte à ce bot via "
            "Paramètres > Automatisation des échanges."
        )
        return None
    return conn


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎩 Ophiuchus est en ligne.\n\n"
        "Connecte ton compte Telegram à ce bot depuis "
        "Paramètres > Automatisation des échanges, puis utilise /status "
        "pour vérifier la connexion.\n\n"
        "Commandes disponibles (une fois connecté·e) :\n"
        "/status — état de ta connexion et de tes réglages\n"
        "/ai_on /ai_off — activer/désactiver l'IA\n"
        "/automode /manualmode — mode automatique ou manuel\n"
        "/setprompt <texte> — changer le prompt système\n"
        "/absence_on /absence_off — activer/désactiver le mode Absence\n"
        "/setabsencemessage <texte> — définir ton message d'absence\n"
        "/setsticker — envoie ensuite un sticker à utiliser en mode Absence\n"
        "/setdelay <secondes> — délai avant réponse\n"
        "/setmodel <modèle> — changer le modèle Groq\n"
        "/takeover <chat_id> — reprendre la main sur une conversation\n"
        "/release <chat_id> — rendre la main à Ophiuchus pour cette conversation\n"
        "/setphoto — remplacer ta photo de profil (envoie ensuite une photo)\n"
        "/removephoto — supprimer ta photo de profil\n"
        "/getphoto — récupérer ta photo de profil\n"
        "/setbio <texte> — modifier ta bio (max. 140 caractères) ; /setbio seul l’efface\n"
        "/cancelphoto — annuler le changement de photo"
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return

    delay = database.get_setting("reply_delay", config.DEFAULT_REPLY_DELAY)
    model = database.get_setting("groq_model", config.DEFAULT_GROQ_MODEL)
    max_ctx = database.get_setting("max_context", config.DEFAULT_MAX_CONTEXT)
    absence_msg = conn.get("absence_message") or config.DEFAULT_ABSENCE_MESSAGE

    text = (
        f"🎩 *État d'Ophiuchus*\n\n"
        f"🔗 Connexion : `{conn['connection_id']}`\n"
        f"{'🟢 Active' if conn['is_enabled'] else '🔴 Inactive'}\n"
        f"✍️ Droit de répondre : {'🟢 Accordé' if conn['can_reply'] else '🔴 Non accordé'}\n"
        f"🤖 IA : {'🟢 ON' if conn['ai_enabled'] else '🔴 OFF'}\n"
        f"⚙️ Mode : {conn['mode']}\n"
        f"🕶️ Mode Absence : {'🟢 ON' if conn.get('absence_mode') else '🔴 OFF'}\n"
        f"✏️ Message d'absence :\n_{absence_msg}_\n"
        f"🎭 Sticker d'absence : {'défini ✅' if conn.get('absence_sticker_file_id') else 'non défini ❌'}\n"
        f"⏱️ Délai de réponse : {delay}s\n"
        f"🧠 Modèle : `{model}`\n"
        f"💬 Contexte max : {max_ctx} messages\n"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def ai_on_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    database.set_connection_field(conn["connection_id"], "ai_enabled", 1)
    await update.message.reply_text("🤖 IA activée.")


async def ai_off_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    database.set_connection_field(conn["connection_id"], "ai_enabled", 0)
    await update.message.reply_text("🤖 IA désactivée.")


async def automode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    database.set_connection_field(conn["connection_id"], "mode", "auto")
    await update.message.reply_text("⚙️ Mode automatique activé.")


async def manualmode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    database.set_connection_field(conn["connection_id"], "mode", "manual")
    await update.message.reply_text("⚙️ Mode manuel activé — Ophiuchus n'enverra plus de réponses IA automatiques.")


async def setprompt_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    new_prompt = " ".join(context.args)
    if not new_prompt:
        await update.message.reply_text("Usage : /setprompt <ton texte>")
        return
    database.set_connection_field(conn["connection_id"], "system_prompt", new_prompt)
    await update.message.reply_text("✏️ Prompt système mis à jour.")


async def absence_on_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    database.set_connection_field(conn["connection_id"], "absence_mode", 1)
    await update.message.reply_text(
        "🕶️ Mode Absence activé — chaque correspondant recevra ton message "
        "(et ton sticker, s'il est défini) au plus une fois par heure."
    )


async def absence_off_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    database.set_connection_field(conn["connection_id"], "absence_mode", 0)
    await update.message.reply_text("🕶️ Mode Absence désactivé.")


async def setabsencemessage_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    new_message = " ".join(context.args)
    if not new_message:
        await update.message.reply_text("Usage : /setabsencemessage <ton texte>")
        return
    database.set_connection_field(conn["connection_id"], "absence_message", new_message)
    await update.message.reply_text("✏️ Message d'absence mis à jour.")


async def setsticker_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    _awaiting_input[update.effective_user.id] = "sticker"
    await update.message.reply_text("🎭 Envoie-moi maintenant le sticker à utiliser pour ton mode Absence.")


async def capture_sticker(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Capture le sticker envoyé juste après /setsticker (en DM direct au bot, hors Secretary Mode)."""
    user_id = update.effective_user.id if update.effective_user else None
    if user_id is None or _awaiting_input.get(user_id) != "sticker":
        return
    conn = database.get_connection_by_owner(user_id)
    if not conn:
        await update.message.reply_text("❌ Aucune connexion active trouvée pour ton compte.")
        _awaiting_input.pop(user_id, None)
        return
    file_id = update.message.sticker.file_id
    database.set_connection_field(conn["connection_id"], "absence_sticker_file_id", file_id)
    _awaiting_input.pop(user_id, None)
    await update.message.reply_text("🎭 Sticker enregistré pour ton mode Absence.")


async def setdelay_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage : /setdelay <secondes>")
        return
    try:
        delay = float(context.args[0])
    except ValueError:
        await update.message.reply_text("Valeur invalide. Exemple : /setdelay 3")
        return
    database.set_setting("reply_delay", delay)
    await update.message.reply_text(f"⏱️ Délai de réponse réglé sur {delay}s.")


async def setmodel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage : /setmodel <nom_du_modele_groq>")
        return
    model = context.args[0]
    database.set_setting("groq_model", model)
    await update.message.reply_text(f"🧠 Modèle Groq réglé sur `{model}`.", parse_mode="Markdown")


async def setmaxcontext_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage : /setmaxcontext <nombre>")
        return
    try:
        n = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Valeur invalide. Exemple : /setmaxcontext 20")
        return
    database.set_setting("max_context", n)
    await update.message.reply_text(f"💬 Contexte max réglé sur {n} messages.")


async def takeover_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    if not context.args:
        await update.message.reply_text("Usage : /takeover <chat_id>")
        return
    chat_id = context.args[0]
    database.pause_chat(conn["connection_id"], chat_id)
    await update.message.reply_text(f"🖐️ Ophiuchus met en pause les réponses automatiques pour {chat_id}.")


async def release_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = await _require_connection(update)
    if not conn:
        return
    if not context.args:
        await update.message.reply_text("Usage : /release <chat_id>")
        return
    chat_id = context.args[0]
    database.resume_chat(conn["connection_id"], chat_id)
    await update.message.reply_text(f"🎩 Ophiuchus reprend la main sur {chat_id}.")


async def refund_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Rembourse un paiement Stars, uniquement sur demande du propriétaire du bot."""
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return
    if user.id != config.OWNER_ID:
        await message.reply_text("⛔ Cette commande est réservée au propriétaire du bot.")
        return
    if len(context.args) != 2:
        await message.reply_text(
            "Usage : /refund <user_id> <telegram_payment_charge_id>\\n\\n"
            "Exemple : /refund 123456789 AbCdEf...\\n"
            "L'identifiant de transaction doit provenir de l'achat Stars concerné."
        )
        return
    try:
        buyer_id = int(context.args[0])
        if buyer_id <= 0:
            raise ValueError
    except ValueError:
        await message.reply_text("❌ L'identifiant de l'acheteur doit être un ID Telegram numérique valide.")
        return
    charge_id = context.args[1].strip()
    if not charge_id or len(charge_id) > 256:
        await message.reply_text("❌ Identifiant de transaction invalide.")
        return
    try:
        refunded = await context.bot.refund_star_payment(
            user_id=buyer_id,
            telegram_payment_charge_id=charge_id,
        )
        if refunded:
            await message.reply_text(
                f"✅ Remboursement confirmé par Telegram pour l'utilisateur {buyer_id}. "
                "Les Stars sont retournées à l'acheteur."
            )
        else:
            await message.reply_text("⚠️ Telegram n'a pas confirmé le remboursement. Vérifie la transaction.")
    except Exception as exc:
        logger.exception("Échec du remboursement Stars demandé par owner_id=%s", user.id)
        await message.reply_text(
            "❌ Telegram a refusé le remboursement. Vérifie l'ID de l'acheteur, "
            "l'identifiant de transaction et que le paiement n'a pas déjà été remboursé."
        )


async def startransactions_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Affiche les derniers paiements entrants pour retrouver leur charge ID."""
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return
    if user.id != config.OWNER_ID:
        await message.reply_text("⛔ Cette commande est réservée au propriétaire du bot.")
        return
    try:
        result = await context.bot.get_star_transactions(limit=100)
        transactions = getattr(result, "transactions", []) or []
        lines = []
        for tx in transactions:
            source = getattr(tx, "source", None)
            if not source or getattr(source, "type", None) != "user":
                continue
            if getattr(source, "transaction_type", None) != "paid_media_payment":
                continue
            buyer = getattr(source, "user", None)
            buyer_id = getattr(buyer, "id", None)
            if buyer_id is None:
                continue
            lines.append(
                f"• Acheteur : {buyer_id} | Montant : {getattr(tx, 'amount', '?')} Stars\n"
                f"  Charge ID : {getattr(tx, 'id', '')}"
            )
            if len(lines) >= 15:
                break
        if not lines:
            await message.reply_text("Aucun paiement de média payant entrant trouvé dans les 100 dernières transactions.")
            return
        await message.reply_text(
            "💎 Paiements de médias payants récents\n\n" + "\n\n".join(lines) +
            "\n\nPour rembourser : /refund <user_id> <charge_id>"
        )
    except Exception:
        logger.exception("Impossible de lire les transactions Stars")
        await message.reply_text("❌ Impossible de récupérer les transactions Stars pour le moment.")
