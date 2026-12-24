"""English and Portuguese text for the window.

The language comes from --lang en|pt, then the system language (LANGUAGE, LC_ALL, LC_MESSAGES, LANG).
"""
import os

LANGUAGES = ("en", "pt")

STRINGS = {
    "en": {
        "select_image": "Select Image",
        "no_image": "No image selected",
        "data_placeholder": "Text or URL to encode",
        "error_label": "Error correction (higher = more robust)",
        "levels": {"l": "Low (7%)", "m": "Medium (15%)", "q": "Quartile (25%)", "h": "High (30%)"},
        "detail_label": "Image detail",
        "details": {2: "Normal", 4: "Fine"},
        "colorful": "Colorful",
        "margin": "White margin (for dark backgrounds)",
        "brightness": "Brightness (black-and-white): {value:+d}",
        "strength": "Dot strength (colorful): {value}",
        "save": "Save as...",
        "preview_hint": "Select an image and enter some text\nto see a preview",
        "generating": "Generating...",
        "ratings": {
            "good": "Scans well",
            "fair": "Scans, but sensitive to blur",
            "poor": "Scans only when sharp",
            "fails": "Doesn't scan",
        },
        "cant_generate": "Can't generate",
        "result_line": "Survives camera blur up to {blur} px  |  {width} x {height} px",
        "saved": "Saved {path}",
        "too_long": "The data is too long for a QR code at error correction level {level}. "
                    "Shorten it or choose a lower level.",
        "need_image": "Select an input image.",
        "need_data": "Enter the text or URL to encode.",
        "open_failed": "Could not open the image:\n{error}",
        "save_failed": "Could not save the QR code:\n{error}",
        "dialog_open": "Select Image",
        "dialog_save": "Save QR code",
        "filetype_images": "Images",
        "filetype_all": "All files",
        "filetype_png": "PNG image",
    },
    "pt": {
        "select_image": "Escolher imagem",
        "no_image": "Nenhuma imagem escolhida",
        "data_placeholder": "Texto ou URL para codificar",
        "error_label": "Correção de erros (maior = mais robusto)",
        "levels": {"l": "Baixa (7%)", "m": "Média (15%)", "q": "Quartil (25%)", "h": "Alta (30%)"},
        "detail_label": "Detalhe da imagem",
        "details": {2: "Normal", 4: "Fino"},
        "colorful": "Colorido",
        "margin": "Margem branca (para fundos escuros)",
        "brightness": "Brilho (preto e branco): {value:+d}",
        "strength": "Força dos pontos (colorido): {value}",
        "save": "Salvar como...",
        "preview_hint": "Escolha uma imagem e digite um texto\npara ver a prévia",
        "generating": "Gerando...",
        "ratings": {
            "good": "Lê bem",
            "fair": "Lê, mas é sensível a desfoque",
            "poor": "Só lê quando está nítido",
            "fails": "Não lê",
        },
        "cant_generate": "Não foi possível gerar",
        "result_line": "Resiste a desfoque de até {blur} px  |  {width} x {height} px",
        "saved": "Salvo em {path}",
        "too_long": "O texto é longo demais para um QR code com correção de erros {level}. "
                    "Encurte o texto ou escolha um nível mais baixo.",
        "need_image": "Escolha uma imagem.",
        "need_data": "Digite o texto ou URL para codificar.",
        "open_failed": "Não foi possível abrir a imagem:\n{error}",
        "save_failed": "Não foi possível salvar o QR code:\n{error}",
        "dialog_open": "Escolher imagem",
        "dialog_save": "Salvar QR code",
        "filetype_images": "Imagens",
        "filetype_all": "Todos os arquivos",
        "filetype_png": "Imagem PNG",
    },
}

LEVEL_NAMES = {"en": {"l": "L", "m": "M", "q": "Q", "h": "H"},
               "pt": {"l": "Baixa", "m": "Média", "q": "Quartil", "h": "Alta"}}


def system_language():
    """'pt' if the system language is Portuguese, otherwise 'en'."""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return "pt" if value.lower().startswith("pt") else "en"
    return "en"


def number(value, lang):
    """1.5 -> '1.5' in English, '1,5' in Portuguese."""
    text = f"{value:g}"
    return text.replace(".", ",") if lang == "pt" else text
