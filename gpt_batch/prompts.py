"""Prompt Farias et al. (ZS / FS / CoT), diterjemahkan ke bahasa Inggris dari notebook
asli (bahasa Portugis, Heuristic_evaluation_1.ipynb), plus tambahan instrumen anotasi.

Struktur dan isi mengikuti notebook Farias:
- SYSTEM_PROMPT dikirim sebagai pesan system.
- Pesan user = tugas + daftar heuristik [+ contoh few-shot teks] [+ instruksi CoT] + format output.
- Gambar dikirim setelah teks, temperature 0, maks. 2048 token output.

Varian:
- "farias"            : prompt Farias apa adanya (replikasi murni).
- "farias_instrumen"  : prompt Farias + kartu konteks + instrumen H1–H10 yang dibaca anotator.

Kalau kamu sudah punya terjemahan Inggris sendiri yang dipakai di replikasi sebelumnya,
tempel di sini supaya teksnya identik, lalu ubah PROMPT_VERSION.
"""

PROMPT_VERSION = "farias-en-v1.0"
MAX_NEW_TOKENS = 2048            # sama dengan max_completion_tokens di notebook Farias
VARIANTS = ("farias", "farias_instrumen")

HEURISTICS = [
    ("H1", "Visibility of system status",
     "The design should always keep users informed about what is going on, through appropriate feedback within a reasonable time."),
    ("H2", "Match with the real world",
     "The design should speak the users' language, with words and concepts familiar to them, following real-world conventions."),
    ("H3", "User control and freedom",
     "Users need a clearly marked emergency exit to leave unwanted actions."),
    ("H4", "Consistency and standards",
     "Users should not have to wonder whether different words, situations or actions mean the same thing."),
    ("H5", "Error prevention",
     "The best design prevents problems from occurring by eliminating error-prone conditions."),
    ("H6", "Recognition rather than recall",
     "Minimize memory load by making elements, actions and options visible."),
    ("H7", "Flexibility and efficiency of use",
     "Shortcuts allow experienced users to speed up the interaction, serving different user profiles."),
    ("H8", "Aesthetic and minimalist design",
     "Interfaces should not contain irrelevant information that competes with relevant content."),
    ("H9", "Error recognition and recovery",
     "Error messages should be in plain language, indicate the problem and suggest a solution."),
    ("H10", "Help and documentation",
     "The system should provide accessible documentation to help users complete their tasks."),
]
HEURISTICS_STR = "\n".join(f"{c} — {n}: {d}" for c, n, d in HEURISTICS)

OUTPUT_FORMAT = '''Return ONLY a valid JSON array, with no additional text, no markdown, no code blocks.
Each item must follow exactly this structure:
[
  {
    "violated_heuristic": "H[n] — [name]",
    "interface_element": "[description of the element]",
    "justification": "[explanation of the violation]",
    "improvement_suggestion": "[correction guidance]",
    "severity": [0 to 4]
  }
]
Severity: 0 = cosmetic, 1 = minor, 2 = moderate, 3 = serious, 4 = critical.
List only heuristics with identified violations.'''

SYSTEM_PROMPT = (
    "You are a usability evaluation specialist with expertise in Nielsen's "
    "10 Heuristics. Your task is to analyze digital interfaces "
    "and identify heuristic violations based on the content provided. "

    "FUNDAMENTAL RESTRICTION: Analyze exclusively what is visible and confirmed "
    "on the static screen provided. Do not infer, assume or speculate about behaviors "
    "that would occur after user interactions, such as clicks, typing, hover or navigation. "

    "Examples of what must NOT be evaluated: "
    "(1) how a form field behaves after the user starts typing; "
    "(2) whether a placeholder disappears when clicking on an input; "
    "(3) whether a menu expands on mouse hover; "
    "(4) whether an error message appears after form submission; "
    "(5) whether there is loading feedback after a button click. "

    "A violation should only be reported if the problem is directly observable "
    "in the static image, without depending on any interaction or later state of the interface. "
    "When in doubt about whether a violation depends on dynamic interaction, omit it. "

    "Do not evaluate or comment on the interface language — language is not an analysis criterion. "
    "Return only the JSON array, with no comments outside the JSON."
)

TASK = ("Perform a heuristic evaluation of the interface below "
        "based on Nielsen's 10 Heuristics.\n\n"
        "## Reference heuristics:\n" + HEURISTICS_STR)

FEW_SHOT_EXAMPLE = '''## Example of a heuristic evaluation:

Interface analyzed: product listing page in an e-commerce site.

Expected output:
[
  {
    "violated_heuristic": "H1 — Visibility of system status",
    "interface_element": "Results loading bar",
    "justification": "There is no visual indicator that the products are being loaded, leaving the user without feedback during the wait.",
    "improvement_suggestion": "Add a spinner or progress bar while the search results are loading.",
    "severity": 2
  },
  {
    "violated_heuristic": "H8 — Aesthetic and minimalist design",
    "interface_element": "Filter sidebar",
    "justification": "The sidebar displays more than 20 filter options at the same time, visually overloading the user with rarely used information.",
    "improvement_suggestion": "Collapse less-used filters into expandable groups, showing only the most relevant ones by default.",
    "severity": 2
  }
]
'''

COT_INSTRUCTION = (
    "## Step-by-step reasoning instruction:\n"
    "Before producing the final output, reason internally following these steps:\n"
    "  1. Identify the visible elements of the interface (menus, buttons, forms, texts, images, etc.).\n"
    "  2. For each element, relate possible violations to Nielsen's heuristics.\n"
    "  3. For each identified violation, formulate the justification and the improvement suggestion.\n"
    "After completing this reasoning, produce ONLY the final JSON array, "
    "without including the intermediate steps in the response."
)


def build_user_text(strategy, extra=None):
    """Susunan sama dengan construir_prompt_* di notebook Farias.
    extra: teks tambahan (kartu konteks + instrumen) untuk varian farias_instrumen."""
    parts = [TASK]
    if extra:
        parts.append("\n\n" + extra)
    if strategy == "fs":
        parts.append("\n\n" + FEW_SHOT_EXAMPLE)
    if strategy == "cot":
        parts.append("\n\n" + COT_INSTRUCTION)
    parts.append("\n\n## Output format:\n" + OUTPUT_FORMAT)
    return "".join(parts)
