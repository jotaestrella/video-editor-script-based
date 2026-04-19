import re
from docx import Document


def _normalize_header(text: str) -> str:
    return re.sub(r'\s+', '', text).lower()


def parse_roteiro(path: str) -> list[str]:
    """
    Extract all lines from the 'Diálogo' column of every table in a DOCX file.
    Returns a flat list of non-empty dialogue strings.
    """
    doc = Document(path)
    dialogues: list[str] = []

    for table in doc.tables:
        if not table.rows:
            continue

        # Locate the dialogue column from the header row
        header_row = table.rows[0]
        dialogue_col: int | None = None

        for i, cell in enumerate(header_row.cells):
            normalized = _normalize_header(cell.text)
            if 'diálogo' in normalized or 'dialogo' in normalized:
                dialogue_col = i
                break

        if dialogue_col is None:
            continue

        # Extract text from every data row
        for row in table.rows[1:]:
            if dialogue_col >= len(row.cells):
                continue
            text = re.sub(r'\s+', ' ', row.cells[dialogue_col].text).strip()
            if text:
                dialogues.append(text)

    return dialogues
