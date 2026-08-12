"""Genera un acta de reunión en PDF: limpia, sobria y sin adornos."""

from __future__ import annotations

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.models import Meeting

_MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

# Reemplazos para que el texto entre en la fuente estándar (Latin-1).
_REPLACEMENTS = {
    "—": "-", "–": "-", "•": "-", "…": "...",
    "“": '"', "”": '"', "‘": "'", "’": "'",
    "«": '"', "»": '"', " ": " ",
}


def _clean(text: str | None) -> str:
    if not text:
        return ""
    for src, dst in _REPLACEMENTS.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", "replace").decode("latin-1")


def _format_date(meeting: Meeting) -> str:
    dt = meeting.scheduled_at
    if dt is None:
        return ""
    return f"{dt.day} de {_MESES[dt.month - 1]} de {dt.year}, {dt.strftime('%H:%M')}"


class _Acta(FPDF):
    doc_title: str = ""

    def header(self) -> None:  # noqa: D401 - fpdf hook
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "", 8)
        self.set_text_color(120)
        self.cell(0, 8, _clean(self.doc_title), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)
        self.set_text_color(0)

    def footer(self) -> None:  # noqa: D401 - fpdf hook
        self.set_y(-14)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(120)
        self.cell(0, 8, f"Pagina {self.page_no()}", align="C")
        self.set_text_color(0)

    def body(self, text: str, size: float = 10.5, gray: int | None = None) -> None:
        self.set_font("Helvetica", "", size)
        if gray is not None:
            self.set_text_color(gray)
        self.multi_cell(0, 5.6, _clean(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if gray is not None:
            self.set_text_color(0)

    def heading(self, text: str) -> None:
        self.ln(3)
        self.set_font("Helvetica", "B", 11.5)
        self.multi_cell(0, 7, _clean(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)


def build_meeting_pdf(meeting: Meeting) -> bytes:
    pdf = _Acta(format="A4")
    pdf.doc_title = f"Acta - {meeting.title}"
    pdf.set_title(pdf.doc_title)
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(20, 16, 20)
    pdf.add_page()

    # Encabezado
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(120)
    pdf.multi_cell(0, 6, "Acta de reunion", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_color(0)
    pdf.set_font("Helvetica", "B", 17)
    pdf.multi_cell(0, 8, _clean(meeting.title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)

    meta = _format_date(meeting)
    if meeting.location:
        meta = f"{meta}   -   {meeting.location}" if meta else meeting.location
    if meta:
        pdf.body(meta, size=10, gray=90)

    names = [p.user.full_name for p in meeting.participants if p.user]
    if names:
        pdf.body("Participantes: " + ", ".join(names), size=10, gray=90)

    # Resumen
    if meeting.summary:
        pdf.heading("Resumen")
        pdf.body(meeting.summary)

    # Decisiones
    decisions = [d.strip() for d in (meeting.decisions or "").split("\n") if d.strip()]
    if decisions:
        pdf.heading("Decisiones")
        for item in decisions:
            pdf.body(f"- {item}")

    # Tareas
    if meeting.tasks:
        pdf.heading("Tareas asignadas")
        for task in meeting.tasks:
            responsable = task.assignee.full_name if task.assignee else "Sin asignar"
            pdf.set_font("Helvetica", "B", 10.5)
            pdf.multi_cell(
                0, 5.6, _clean(f"- {task.title}  ({responsable})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT
            )
            if task.description:
                pdf.body(f"   {task.description}", size=10, gray=70)

    # Transcripcion
    if meeting.transcript:
        pdf.heading("Transcripcion")
        pdf.body(meeting.transcript)

    return bytes(pdf.output())
