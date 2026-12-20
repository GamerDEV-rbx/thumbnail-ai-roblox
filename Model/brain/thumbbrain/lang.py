"""Language detection (no model needed) and the brain's own UI strings in pt/en/es."""

from __future__ import annotations

import re
import unicodedata

_WORDS = {
    "pt": {"que", "uma", "um", "não", "nao", "com", "para", "pra", "faz", "faça", "quero", "meu", "minha", "jogo",
           "imagem", "muda", "coloca", "deixa", "mais", "isso", "essa", "esse", "você", "voce", "tá", "ta", "cara",
           "segunda", "primeira", "também", "tambem", "fundo", "ícone", "icone", "pode", "como", "porque", "é"},
    "en": {"the", "a", "an", "make", "with", "for", "my", "game", "image", "change", "this", "that", "please",
           "want", "can", "you", "is", "and", "of", "second", "first", "background", "icon", "more", "what", "how"},
    "es": {"el", "la", "los", "las", "una", "hacer", "haz", "quiero", "juego", "imagen", "cambia", "fondo", "por",
           "favor", "más", "segunda", "también", "qué", "cómo", "y", "del"},
}


def detect_language(text: str, default: str = "pt") -> str:
    words = re.findall(r"[a-zà-ÿ]+", (text or "").lower())
    if not words:
        return default
    scores = {lang: sum(1 for w in words if w in vocab) for lang, vocab in _WORDS.items()}
    if re.search(r"[ãõç]", text.lower()):
        scores["pt"] += 2
    if re.search(r"[ñ¿¡]", text.lower()):
        scores["es"] += 2
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else default


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", (text or "").lower()) if not unicodedata.combining(c))


STRINGS = {
    "understanding": {"pt": "Entendendo o pedido", "en": "Understanding the request", "es": "Entendiendo el pedido"},
    "reading_knowledge": {"pt": "Lendo as regras de CTR e o glossário de Roblox", "en": "Reading the CTR rules and the Roblox glossary", "es": "Leyendo las reglas de CTR y el glosario de Roblox"},
    "reading_refs": {"pt": "Lendo referências de jogos parecidos", "en": "Reading references from similar games", "es": "Leyendo referencias de juegos parecidos"},
    "analyzing_place": {"pt": "Analisando a place", "en": "Analyzing the place", "es": "Analizando la place"},
    "analyzing_rbxl": {"pt": "Analisando o arquivo .rbxl", "en": "Analyzing the .rbxl file", "es": "Analizando el archivo .rbxl"},
    "rbxl_missing": {"pt": "A análise de .rbxl ainda não está instalada; sigo sem ela", "en": "The .rbxl analyzer is not installed yet; continuing without it", "es": "El analizador de .rbxl aún no está instalado; sigo sin él"},
    "searching": {"pt": "Pesquisando na internet", "en": "Searching the web", "es": "Buscando en internet"},
    "planning": {"pt": "Planejando a thumbnail", "en": "Planning the thumbnail", "es": "Planificando la miniatura"},
    "loading_llm": {"pt": "Carregando o modelo de linguagem", "en": "Loading the language model", "es": "Cargando el modelo de lenguaje"},
    "writing_caption": {"pt": "Escrevendo a descrição da cena", "en": "Writing the scene description", "es": "Escribiendo la descripción de la escena"},
    "generating": {"pt": "Gerando a imagem", "en": "Generating the image", "es": "Generando la imagen"},
    "editing": {"pt": "Editando a imagem selecionada", "en": "Editing the selected image", "es": "Editando la imagen seleccionada"},
    "ab": {"pt": "Gerando as variações do teste A/B", "en": "Generating the A/B test variations", "es": "Generando las variaciones del test A/B"},
    "reviewing": {"pt": "Revisando em tamanho pequeno (como no Roblox)", "en": "Reviewing at small size (as on Roblox)", "es": "Revisando en tamaño pequeño (como en Roblox)"},
    "retrying": {"pt": "Refazendo para corrigir", "en": "Regenerating to fix", "es": "Rehaciendo para corregir"},
}


def t(key: str, lang: str) -> str:
    entry = STRINGS.get(key, {})
    return entry.get(lang) or entry.get("en") or key
