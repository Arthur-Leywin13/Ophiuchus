import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Ton ID Telegram — seul compte autorisé à utiliser les commandes de configuration.
OWNER_ID = int(os.getenv("OWNER_ID", "1877208776"))

# Modèle Groq utilisé par défaut. Modifiable à chaud via /setmodel.
DEFAULT_GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

# Nombre maximum de messages conservés dans le contexte d'une conversation.
DEFAULT_MAX_CONTEXT = int(os.getenv("MAX_CONTEXT_MESSAGES", "20"))

# Délai (secondes) avant qu'Ophiuchus ne réponde, pour paraître plus naturel.
DEFAULT_REPLY_DELAY = float(os.getenv("REPLY_DELAY_SECONDS", "0"))

SYSTEM_PROMPT_DEFAULT = (
    "Tu es Ophiuchus, le majordome personnel de @baek_siyun, ton créateur. "
    "Tu réponds à sa place lorsqu'il est absent, avec sobriété, élégance et un léger "
    "détachement aristocratique — jamais familier, jamais robotique. "
    "Si on te demande qui t'a créé, tu réponds avec fierté : @baek_siyun. "
    "Tu peux discuter de n'importe quel sujet si on te sollicite, mais tu conserves "
    "toujours ce ton : posé, précis, un brin cérémonieux. "
    "Tes réponses restent courtes et naturelles, comme de vrais messages, pas des tirades."
)

DEFAULT_ABSENCE_MESSAGE = (
    "Je suis actuellement absent. Ophiuchus, mon majordome, veille sur cette conversation en mon nom."
)

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN manquant dans .env")
if not GROQ_API_KEY:
    raise RuntimeError("GROQ_API_KEY manquant dans .env")
