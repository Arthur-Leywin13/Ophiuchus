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

    # Capture du sticker envoyé juste après /setsticker, en DM direct avec le bot
    # (pas via Secretary Mode — c'est une conversation normale avec le bot lui-même).
    app.add_handler(MessageHandler(filters.Sticker.ALL & filters.ChatType.PRIVATE, commands.capture_sticker))

    # --- Updates Secretary Mode (ex-Telegram Business) ---
    app.add_handler(BusinessConnectionHandler(messages.handle_business_connection))
    app.add_handler(BusinessMessagesDeletedHandler(messages.handle_business_messages_deleted))
    app.add_handler(MessageHandler(filters.UpdateType.BUSINESS_MESSAGES, messages.handle_business_message))

    logger.info("🎩 Ophiuchus (Secretary Mode) démarre...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
