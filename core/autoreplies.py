AUTOREPLIES = {
    "en": "Thanks for contacting us! We’ve received your message and will respond shortly.",
    "de": "Danke für Ihre Nachricht! Wir haben Ihre Nachricht erhalten und werden uns bald melden.",
    "it": "Grazie per averci contattato! Abbiamo ricevuto il tuo messaggio e ti risponderemo a breve.",
    "fr": "Merci de nous avoir contactés ! Nous avons bien reçu votre message et nous vous répondrons sous peu.",
    "es": "¡Gracias por contactarnos! Hemos recibido tu mensaje y te responderemos pronto.",
}

def extract_lang_code(email_addr):
    """
    Extracts the language code from an email address like customerservice+en@luxin.shop.
    Returns the language code (e.g., 'en') or None if not found.
    """
    import re
    match = re.search(r"\+([a-z]{2})@", email_addr)
    if match:
        return match.group(1)
    return None 