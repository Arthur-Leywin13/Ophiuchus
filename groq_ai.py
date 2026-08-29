import logging
import asyncio

from groq import Groq, APIStatusError, APIConnectionError

import config

logger = logging.getLogger("ophiuchus.groq_ai")

_client = Groq(api_key=config.GROQ_API_KEY)


async def generate_reply(system_prompt: str, history: list[dict], incoming_message: str, model: str) -> str | None:
    """
    Génère une réponse via Groq. Retourne None en cas d'échec définitif
    (l'appelant décide alors de ne pas répondre plutôt que d'envoyer une erreur au client).
    """
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend({"role": h["role"], "content": h["content"]} for h in history)
    messages.append({"role": "user", "content": incoming_message})

    max_retries = 3
    backoff = 2.0

    for attempt in range(1, max_retries + 1):
        try:
            # Le SDK Groq est synchrone : on l'exécute dans un thread pour ne pas
            # bloquer la boucle asyncio du bot.
            completion = await asyncio.to_thread(
                _client.chat.completions.create,
                model=model,
                messages=messages,
                temperature=0.8,
                max_tokens=300,
            )
            content = completion.choices[0].message.content
            return content.strip() if content else None

        except APIStatusError as e:
            if e.status_code == 429:
                # Rate limit — on respecte le backoff avant de réessayer
                logger.warning("Rate limit Groq (tentative %s/%s), pause %.1fs", attempt, max_retries, backoff)
                await asyncio.sleep(backoff)
                backoff *= 2
                continue
            logger.error("Erreur API Groq (status %s): %s", e.status_code, e.message)
            return None

        except APIConnectionError as e:
            logger.warning("Erreur de connexion à Groq (tentative %s/%s): %s", attempt, max_retries, e)
            await asyncio.sleep(backoff)
            backoff *= 2
            continue

        except Exception:
            logger.exception("Erreur inattendue lors de la génération de réponse Groq")
            return None

    logger.error("Échec définitif de la génération de réponse après %s tentatives", max_retries)
    return None
