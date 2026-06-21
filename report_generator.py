import os
import tempfile
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image,
    HRFlowable, KeepTogether,
)
from pdf_processor import save_page_as_image

# ── Severity colour mapping ────────────────────────────────────────────────
SEVERITY_COLORS = {
    "critical": colors.HexColor("#C0392B"),
    "high":     colors.HexColor("#E67E22"),
    "medium":   colors.HexColor("#F1C40F"),
    "low":      colors.HexColor("#27AE60"),
}


def _severity_color(severity_text: str):
    """Returns a reportlab color for the given severity string."""
    key = severity_text.lower().split()[0] if severity_text else ""
    return SEVERITY_COLORS.get(key, colors.grey)


def _build_styles():
    """Returns a dict of named ParagraphStyles."""
    base = getSampleStyleSheet()
    styles = {
        "title":    base["Heading1"],
        "section":  base["Heading2"],
        "sub":      base["Heading3"],
        "body":     base["Normal"],
        "italic":   ParagraphStyle(
            "italic", parent=base["Normal"], textColor=colors.grey,
            fontName="Helvetica-Oblique"
        ),
        "severity": ParagraphStyle(
            "severity", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=9
        ),
        "bullet":   ParagraphStyle(
            "bullet", parent=base["Normal"],
            leftIndent=16, spaceAfter=4
        ),
    }
    return styles


def _safe_text(value, fallback="Not Available") -> str:
    """Returns string value or fallback if None/empty."""
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def create_ddr_pdf(
    json_data: dict,
    thermal_pdf_path: str,
    output_filename: str = "Final_DDR.pdf",
) -> str:
    """
    Compiles the DDR JSON and thermal images into a professional PDF report.

    All JSON keys use snake_case to match the LLM prompt schema.

    Args:
        json_data:          Parsed DDR dict from llm_client.generate_ddr_json().
        thermal_pdf_path:   Path to the original thermal PDF (for image extraction).
        output_filename:    Output PDF path.

    Returns:
        Path to the generated PDF.
    """
    doc = SimpleDocTemplate(
        output_filename,
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = _build_styles()
    story = []
    temp_images = []   # track temp files for cleanup

    # ── Title ──────────────────────────────────────────────────────────────
    story.append(Paragraph("Detailed Diagnostic Report (DDR)", styles["title"]))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#2C3E50")))
    story.append(Spacer(1, 0.2 * inch))

    # ── 1. Property Issue Summary ──────────────────────────────────────────
    story.append(Paragraph("1. Property Issue Summary", styles["section"]))
    story.append(Paragraph(
        _safe_text(json_data.get("property_issue_summary")),
        styles["body"]
    ))
    story.append(Spacer(1, 0.25 * inch))

    # ── 2. Area-wise Observations ──────────────────────────────────────────
    story.append(Paragraph("2. Area-wise Observations", styles["section"]))

    for obs in json_data.get("area_wise_observations", []):
        area      = _safe_text(obs.get("area"), "Unknown Area")
        details   = _safe_text(obs.get("observation"))
        severity  = _safe_text(obs.get("severity"), "Not Available")
        img_ref   = obs.get("thermal_image_reference", "Image Not Available")

        # Group each observation so it doesn't split across pages awkwardly
        block = []

        block.append(Paragraph(f"<b>Area: {area}</b>", styles["sub"]))

        # Severity badge
        sev_color = _severity_color(severity)
        block.append(Paragraph(
            f'<font color="{sev_color.hexval() if hasattr(sev_color, "hexval") else "#555555"}">'
            f'<b>Severity:</b></font> {severity}',
            styles["severity"]
        ))

        block.append(Paragraph(details, styles["body"]))
        block.append(Spacer(1, 0.1 * inch))

        # Thermal image placement
        if isinstance(img_ref, str) and img_ref.startswith("thermal_page_"):
            try:
                page_num = int(img_ref.split("_")[-1])
                tmp = tempfile.NamedTemporaryFile(
                    delete=False, suffix=".png", prefix=f"thermal_p{page_num}_"
                )
                tmp.close()
                temp_images.append(tmp.name)

                success = save_page_as_image(thermal_pdf_path, page_num, tmp.name)

                if success and os.path.getsize(tmp.name) > 0:
                    img = Image(tmp.name)
                    img.drawHeight = 3.0 * inch
                    img.drawWidth  = 4.0 * inch
                    block.append(img)
                    block.append(Paragraph(
                        f"<i>Thermal image — {img_ref}</i>", styles["italic"]
                    ))
                else:
                    block.append(Paragraph(
                        "<i>[Thermal image could not be extracted]</i>", styles["italic"]
                    ))
            except (ValueError, IndexError) as e:
                block.append(Paragraph(
                    f"<i>[Invalid image reference: {img_ref}]</i>", styles["italic"]
                ))
            except Exception as e:
                block.append(Paragraph(
                    f"<i>[Error placing image: {e}]</i>", styles["italic"]
                ))
        else:
            block.append(Paragraph("<i>[Image Not Available]</i>", styles["italic"]))

        block.append(Spacer(1, 0.05 * inch))
        block.append(HRFlowable(width="100%", thickness=0.5, color=colors.lightgrey))
        block.append(Spacer(1, 0.15 * inch))

        story.append(KeepTogether(block))

    # ── 3. Probable Root Cause ─────────────────────────────────────────────
    story.append(Paragraph("3. Probable Root Cause", styles["section"]))
    root_cause = _safe_text(json_data.get("probable_root_cause"))
    # Render multi-cause lines (prefixed with '-') as bullet points
    for line in root_cause.splitlines():
        line = line.strip()
        if line.startswith("-"):
            story.append(Paragraph(f"• {line[1:].strip()}", styles["bullet"]))
        elif line:
            story.append(Paragraph(line, styles["body"]))
    story.append(Spacer(1, 0.25 * inch))

    # ── 4. Severity Assessment ─────────────────────────────────────────────
    story.append(Paragraph("4. Severity Assessment", styles["section"]))
    story.append(Paragraph(
        _safe_text(json_data.get("severity_assessment")), styles["body"]
    ))
    story.append(Spacer(1, 0.25 * inch))

    # ── 5. Recommended Actions ─────────────────────────────────────────────
    story.append(Paragraph("5. Recommended Actions", styles["section"]))
    actions = json_data.get("recommended_actions", [])
    if isinstance(actions, list):
        for action in actions:
            story.append(Paragraph(f"• {_safe_text(action)}", styles["bullet"]))
    else:
        # Graceful fallback if model returned a string despite instructions
        story.append(Paragraph(_safe_text(str(actions)), styles["body"]))
    story.append(Spacer(1, 0.25 * inch))

    # ── 6. Additional Notes ────────────────────────────────────────────────
    story.append(Paragraph("6. Additional Notes", styles["section"]))
    story.append(Paragraph(
        _safe_text(json_data.get("additional_notes")), styles["body"]
    ))
    story.append(Spacer(1, 0.25 * inch))

    # ── 7. Missing or Unclear Information ─────────────────────────────────
    story.append(Paragraph("7. Missing or Unclear Information", styles["section"]))
    story.append(Paragraph(
        _safe_text(json_data.get("missing_or_unclear_information")), styles["body"]
    ))

    # ── Build PDF ──────────────────────────────────────────────────────────
    doc.build(story)

    # Cleanup temp image files
    for path in temp_images:
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass

    return output_filename