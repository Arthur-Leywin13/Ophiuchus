import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    BusinessConnectionHandler,
    BusinessMessagesDeletedHandler,
    filters,
)

import config
import database
from handlers import commands, messages
import paid_media
import profile

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
# On évite de logguer le contenu brut des requêtes HTTP (peut contenir des tokens/clés)
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger("ophiuchus.bot")


def main():
    database.init_db()

    app = Application.builder().token(config.BOT_TOKEN).build()

    # --- Commandes de configuration (chacun gère sa propre connexion) ---
    app.add_handler(CommandHandler("start", commands.start_command))
    app.add_handler(CommandHandler("status", commands.status_command))
    app.add_handler(CommandHandler("ai_on", commands.ai_on_command))
    app.add_handler(CommandHandler("ai_off", commands.ai_off_command))
    app.add_handler(CommandHandler("automode", commands.automode_command))
    app.add_handler(CommandHandler("manualmode", commands.manualmode_command))
    app.add_handler(CommandHandler("setprompt", commands.setprompt_command))
    app.add_handler(CommandHandler("absence_on", commands.absence_on_command))
    app.add_handler(CommandHandler("absence_off", commands.absence_off_command))
    app.add_handler(CommandHandler("setabsencemessage", commands.setabsencemessage_command))
    app.add_handler(CommandHandler("setsticker", commands.setsticker_command))
    app.add_handler(CommandHandler("setdelay", commands.setdelay_command))
    app.add_handler(CommandHandler("setmodel", commands.setmodel_command))
    app.add_handler(CommandHandler("setmaxcontext", commands.setmaxcontext_command))
    app.add_handler(CommandHandler("takeover", commands.takeover_command))
    app.add_handler(CommandHandler("release", commands.release_command))

    # --- Envoi de médias payants via Telegram Business ---
    app.add_handler(CommandHandler("paidmedia", paid_media.start_paid_media))
    app.add_handler(CommandHandler("paidmedia_cancel", paid_media.cancel_paid_media))\n    app.add_handler(CommandHandler("refund", commands.refund_command))
    app.add_handler(CommandHandler("startransactions", commands.startransactions_command))

    # --- Gestion du profil du compte Telegram Business de chaque utilisateur ---
    app.add_handler(CommandHandler("setphoto", profile.setphoto_command))
    app.add_handler(CommandHandler("cancelphoto", profile.cancelphoto_command))
    app.add_handler(CommandHandler("removephoto", profile.removephoto_command))
    app.add_handler(CommandHandler("getphoto", profile.getphoto_command))
    app.add_handler(CommandHandler("setbio", profile.setbio_command))

    # Capture de la photo envoyée après /setphoto, en DM direct avec le bot.
    app.add_handler(MessageHandler(filters.PHOTO & filters.ChatType.PRIVATE, profile.receive_profile_photo), group=-1)

    # Capture du sticker envoyé juste après /setsticker, en DM direct avec le bot.
    app.add_handler(MessageHandler(filters.Sticker.ALL & filters.ChatType.PRIVATE, commands.capture_sticker))

    # Le média source et les étapes destinataire/prix sont reçus en DM direct avec le bot.
    app.add_handler(MessageHandler(
        (filters.PHOTO | filters.VIDEO) & filters.ChatType.PRIVATE,
        paid_media.receive_paid_media,
    ))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE,
        paid_media.receive_paid_media_text,
    ))

    # --- Updates Secretary Mode (ex-Telegram Business) ---
    app.add_handler(BusinessConnectionHandler(messages.handle_business_connection))
    app.add_handler(BusinessMessagesDeletedHandler(messages.handle_business_messages_deleted))
    app.add_handler(MessageHandler(filters.UpdateType.BUSINESS_MESSAGES, messages.handle_business_message))

    logger.info("🎩 Ophiuchus (Secretary Mode) démarre...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
