"""Tambahan prompt dari instrumen anotasi (heuristics.ts v1.0 + panduan), untuk ditempel
ke prompt replikasi Farias (ZS / FS / CoT).

Isinya terjemahan bahasa Inggris dari teks yang dibaca anotator, tanpa contoh temuan,
supaya informasi model setara dengan anotator.

Pakai:
    from prompt_addon import INSTRUMENT_EN, context_card
    prompt = FARIAS_PROMPT + "\n\n" + context_card(row) + "\n\n" + INSTRUMENT_EN
"""

INSTRUMENT_VERSION = "v1.0"

RULES_EN = """Evaluation rules:
- Judge only what is visible in the screenshot. Do not guess what happens after a click or other interaction.
- Judge the screen exactly as shown, including any pop-up that is currently open.
- The interface language and currency stated in the context card are capture settings, not problems.
- Personal taste (disliking a colour, an old-fashioned style) is not a problem.
- Parts of the screenshot that belong to the browser (address bar, extension icons, link preview in a corner) are not part of the website and must not be judged."""

HEURISTICS_EN = [
    ("H1", "Visibility of system status",
     "From this screen, can the user tell where they are and which options are currently active?",
     ["Is the menu item or tab currently open marked (underline, colour, bold)?",
      "Do active choices (language, filter, service type) look different from the others?",
      "In a multi-step process, is the current step visible?"],
     "Not assessable if what must be judged only appears after an action, e.g. a loading animation or a 'saved' notification."),
    ("H2", "Match between system and the real world",
     "Are the words, icons and formats on this screen easy for ordinary people to understand?",
     ["Are there technical terms, abbreviations or codes that confuse lay users?",
      "Are there icons whose meaning is hard to guess without a label?",
      "Do date, price or unit formats feel odd for the intended users?",
      "Is the information ordered in a way that matches how people think in the real world?"],
     "Rarely used for H2: only if the text in the image is unreadable."),
    ("H3", "User control and freedom",
     "If the user takes a wrong step on this screen, is it easy to go back, cancel or leave?",
     ["Can pop-ups or overlays be closed clearly?",
      "In a multi-step process, is there a back or cancel button?",
      "Can selections or inputs (cart, filters, guest counts) be changed or removed?"],
     "Not assessable if the way out only becomes visible after trying, e.g. whether an 'undo' appears after deleting."),
    ("H4", "Consistency and standards",
     "Are the visuals and terms on this screen consistent, and do they follow common web conventions?",
     ["Do elements with the same function look the same?",
      "Is the same thing always called by the same name?",
      "Do links look clickable? Are common icons (search, cart, account) where users expect them?"],
     "Rarely used for H4: almost everything in H4 can be judged from the image."),
    ("H5", "Error prevention",
     "Does the design of this screen help users avoid mistakes in the first place?",
     ["Is the expected format of input fields clear (dates, phone numbers, etc.)?",
      "Are limited options offered as choices rather than free text?",
      "Are dangerous buttons (delete, cancel order) separated from and different from ordinary buttons?"],
     "Rarely used for H5: if the screen has no inputs or actions that could be done wrongly, it has no H5 problem. Confirmation dialogs that only appear after clicking are not judged."),
    ("H6", "Recognition rather than recall",
     "Can the user rely on what they see on this screen without having to memorise anything?",
     ["Do field labels stay visible (not only placeholders that disappear while typing)?",
      "Do icons for uncommon functions have text labels?",
      "Are important features visible rather than hidden so the user must remember where they are?"],
     "Not assessable if judging requires knowing what happened on a previous page or after a click."),
    ("H7", "Flexibility and efficiency of use",
     "Can frequent tasks on this screen be done quickly?",
     ["Do long lists have search, filters or sorting?",
      "Do long forms have autofill or sensible defaults?",
      "Is there a shortcut for the most frequent task on this page?"],
     "Not assessable if efficiency can only be judged by trying the flow. A simple page that needs no shortcuts has no H7 problem."),
    ("H8", "Aesthetic and minimalist design",
     "Is the content of this screen focused, without unnecessary things?",
     ["Do promotions or decorations cover or distract from the main content?",
      "Is any text too long or repeated?",
      "Is the main button hard to find because too many elements compete for attention?"],
     "Rarely used for H8: only if the image is cropped so the main content is not visible."),
    ("H9", "Help users recognize, diagnose, and recover from errors",
     "If there is an error message on this screen, is it clear and does it help fix the problem?",
     ["Does the message explain why the error happened?",
      "Does it tell the user how to fix it?",
      "Does it point to the field or part that is wrong?"],
     "Not assessable if there is no error message in the image at all."),
    ("H10", "Help and documentation",
     "If part of this screen is complicated, is help easy to find?",
     ["Do complex forms or settings have explanations, tooltips or examples?",
      "Do pages that may confuse users give access to an FAQ or contact?"],
     "Not assessable if help may exist but only appears after a click or hover. A simple page without help has no H10 problem."),
]


def _heuristic_block():
    out = []
    for code, name, question, checks, hint in HEURISTICS_EN:
        out.append(f"{code} - {name}\nQuestion: {question}\nCheck:\n" +
                   "\n".join(f"- {c}" for c in checks) + f"\nNote: {hint}")
    return "\n\n".join(out)


INSTRUMENT_EN = RULES_EN + "\n\nHeuristics:\n\n" + _heuristic_block()


def context_card(row):
    """row: dict dengan kolom dari ekspor tabel screens."""
    return (
        "Context card (same information the human annotators saw):\n"
        f"- Page: {row['title']}\n"
        f"- Description: {row['page_description']}\n"
        f"- Intended users: {row['target_users']}\n"
        f"- User goal: {row['user_goal']}\n"
        f"- Capture settings: {row['capture_settings']}"
    )


if __name__ == "__main__":
    print(INSTRUMENT_EN)
    print(f"\n[{len(INSTRUMENT_EN)} karakter]")
