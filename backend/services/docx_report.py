"""DOCX renderer for the GhostRanger Cyber Security Risk Assessment Report.

Layout follows the Smartsheet "Cyber Security Risk Assessment Report" template:
cover page, project ownership, plan version, risk management process, resource
requirements, roles & responsibilities, financial impact, timeline impact, risk
monitoring, risk categories, risk assessment matrix, mitigation grading matrix,
stakeholder tolerances, attachments. Content is filled from the live SOC report
payload (no template fluff).
"""
from __future__ import annotations

import io
from datetime import datetime
from typing import Any

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


BRAND_PRIMARY = RGBColor(0xF5, 0x6E, 0x0F)
BRAND_DARK = RGBColor(0x15, 0x14, 0x19)
BRAND_GREY = RGBColor(0x4A, 0x4A, 0x4A)
BRAND_LIGHT_GREY = RGBColor(0x87, 0x87, 0x87)

HEADER_FILL = "1B1B1E"
SECTION_FILL = "F56E0F"
ROW_HEAD_FILL = "262626"
ROW_ALT_FILL = "F5F5F5"

RISK_MATRIX_FILL = {
    "LOW": "C8E6C9",
    "MEDIUM": "FFE0B2",
    "HIGH": "FFCC80",
    "EXTREME": "EF9A9A",
}

# Named accent palettes. "amber" is the SOC-admin default; the dashboard
# export uses a distinct accent so the two reports are visually told apart
# while keeping the exact same template/layout.
THEMES = {
    "amber": {"primary": (0xF5, 0x6E, 0x0F), "section_fill": "F56E0F"},
    "azure": {"primary": (0x1E, 0x88, 0xE5), "section_fill": "1E88E5"},
}

import threading as _threading

_RENDER_LOCK = _threading.Lock()


def _shade(cell, color_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color_hex)
    tc_pr.append(shd)


def _set_cell(cell, text: str, *, bold: bool = False, color: RGBColor | None = None, size: int = 10, fill: str | None = None, align=None):
    cell.text = ""
    para = cell.paragraphs[0]
    if align is not None:
        para.alignment = align
    run = para.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    if fill:
        _shade(cell, fill)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def _heading(doc: Document, text: str, level: int = 1) -> None:
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.bold = True
    if level == 0:
        run.font.size = Pt(28)
        run.font.color.rgb = BRAND_PRIMARY
        para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    elif level == 1:
        run.font.size = Pt(18)
        run.font.color.rgb = BRAND_PRIMARY
    else:
        run.font.size = Pt(13)
        run.font.color.rgb = BRAND_DARK


def _paragraph(doc: Document, text: str, *, italic: bool = False, color: RGBColor | None = None) -> None:
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.italic = italic
    run.font.size = Pt(10.5)
    if color is not None:
        run.font.color.rgb = color


def _kv_table(doc: Document, rows: list[tuple[str, str]]) -> None:
    table = doc.add_table(rows=len(rows), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    table.columns[0].width = Cm(5.5)
    table.columns[1].width = Cm(11.5)
    for i, (k, v) in enumerate(rows):
        _set_cell(table.rows[i].cells[0], k.upper(), bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
        _set_cell(table.rows[i].cells[1], v, size=10, fill=(ROW_ALT_FILL if i % 2 == 0 else None))


def _section_band(doc: Document, text: str) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    cell = table.rows[0].cells[0]
    _set_cell(cell, text.upper(), bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=11, fill=SECTION_FILL)


def _bullet(doc: Document, text: str) -> None:
    para = doc.add_paragraph(style="List Bullet")
    run = para.add_run(text)
    run.font.size = Pt(10.5)


def _build_cover(doc: Document, structured: dict[str, Any]) -> None:
    risk = structured.get("risk_assessment", {})
    generated_at = structured.get("generated_at") or datetime.now().isoformat()
    try:
        cover_date = datetime.fromisoformat(generated_at).strftime("%Y-%m-%d %H:%M")
    except Exception:
        cover_date = generated_at

    para = doc.add_paragraph()
    run = para.add_run("CYBER SECURITY RISK ASSESSMENT REPORT TEMPLATE")
    run.bold = True
    run.font.size = Pt(11)
    run.font.color.rgb = BRAND_LIGHT_GREY

    _heading(doc, "CYBER SECURITY RISK", level=0)
    _heading(doc, "ASSESSMENT REPORT", level=0)

    doc.add_paragraph()
    _heading(doc, "GhostRanger SOC", level=1)
    _paragraph(doc, "Autonomous Endpoint Behavior Analytics", italic=True, color=BRAND_GREY)
    _paragraph(doc, "Gomal DevArena · Final Year Project", color=BRAND_GREY)
    _paragraph(doc, f"VERSION {structured.get('version', '1.0.0')}", color=BRAND_LIGHT_GREY)
    _paragraph(doc, cover_date, color=BRAND_LIGHT_GREY)

    doc.add_paragraph()
    table = doc.add_table(rows=3, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    _set_cell(table.rows[0].cells[0], "PREPARED BY", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[0].cells[1], f"GhostRanger Detector · session generated {cover_date}", size=10)
    _set_cell(table.rows[1].cells[0], "REVIEWED BY", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[1].cells[1], "SOC Analyst (assigned at runtime)", size=10)
    _set_cell(table.rows[2].cells[0], "APPROVED BY", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[2].cells[1], "—", size=10)

    doc.add_page_break()


def _build_ownership(doc: Document, structured: dict[str, Any]) -> None:
    _section_band(doc, "Project Ownership")
    risk = structured.get("risk_assessment", {})
    summary = structured.get("incident_summary", {})
    _kv_table(doc, [
        ("PROJECT NAME", "GhostRanger SOC — Autonomous Endpoint Behavior Analytics"),
        ("PROJECT OVERVIEW", "ML-driven detector that scores endpoint behavior in real time, surfaces "
                              "anomaly chains, and produces analyst-ready incident reports."),
        ("PROJECT MANAGER", "GhostRanger Team"),
        ("PHONE", "—"),
        ("EMAIL", "ghostranger@devarena.local"),
        ("MAILING ADDRESS", "Gomal University, Dera Ismail Khan, KP, Pakistan"),
    ])
    doc.add_paragraph()
    _section_band(doc, "Plan Version")
    _kv_table(doc, [
        ("VERSION", structured.get("version", "1.0.0")),
        ("DATE", structured.get("generated_at", "")),
        ("AUTHOR", "GhostRanger Detector"),
        ("REASON", f"Auto-generated session report. Severity rating: {risk.get('severity_level', '—')}."),
        ("SECTIONS IMPACTED", "Executive Summary, Risk Assessment, Recommended Actions"),
    ])
    doc.add_paragraph()


def _build_process(doc: Document, structured: dict[str, Any]) -> None:
    _section_band(doc, "Risk Management Process")
    _paragraph(
        doc,
        "Process: continuous telemetry ingestion (filesystem, process, network, EventLog) → "
        "Isolation Forest + rule engine → trust scoring per user → severity resolver → "
        "correlation engine for attack chains → incident grouping → analyst review. "
        "Reports stay grounded in detector state — no invented incidents, no compromise "
        "claims unless critical events or correlated chains exist.",
    )
    doc.add_paragraph()
    _section_band(doc, "Resource Requirements")
    _heading(doc, "Tools", level=2)
    _bullet(doc, "Backend: FastAPI, scikit-learn (Isolation Forest), psutil, pywin32 (EventLog reader).")
    _bullet(doc, "Frontend: React + Vite, Tailwind, WebSocket live dashboard.")
    _bullet(doc, "Datastore: in-process detector state + JSON snapshots.")
    _heading(doc, "Data", level=2)
    _bullet(doc, "Live process telemetry (psutil), filesystem events, listening-port deltas.")
    _bullet(doc, "Windows Security log: 4688 (process creation), 4104 (script block), Sysmon optional.")
    _bullet(doc, "Firewall posture polling, user/role inventory from active dataset.")
    _heading(doc, "Team", level=2)
    _bullet(doc, "SOC analyst (reviews live alerts, downloads reports).")
    _bullet(doc, "Detector service (Isolation Forest + rule engine, runs in-process).")
    _bullet(doc, "Assistant agent (Gemini-backed Q&A grounded in detector state).")
    doc.add_paragraph()


def _build_roles(doc: Document) -> None:
    _section_band(doc, "Roles & Responsibilities")
    rows = [
        ("Detector Service", "Score events, maintain per-user trust, emit alerts and chains."),
        ("Correlation Engine", "Group correlated suspicious events into named attack chains."),
        ("Incident Engine", "Roll up alerts into incidents with MITRE tags + recommended actions."),
        ("Trust Engine", "Apply lockdown rules (trust ≤ 55 → containment, no auto-recovery)."),
        ("SOC Analyst", "Review incidents in /admin, escalate or dismiss, download DOCX report."),
        ("Assistant Agent", "Answer plain-English questions about live state; refuse hallucinated claims."),
    ]
    table = doc.add_table(rows=len(rows) + 1, cols=2)
    _set_cell(table.rows[0].cells[0], "ROLE", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=10, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[0].cells[1], "RESPONSIBILITY", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=10, fill=ROW_HEAD_FILL)
    for i, (role, resp) in enumerate(rows, start=1):
        _set_cell(table.rows[i].cells[0], role, bold=True, size=10, fill=(ROW_ALT_FILL if i % 2 == 0 else None))
        _set_cell(table.rows[i].cells[1], resp, size=10, fill=(ROW_ALT_FILL if i % 2 == 0 else None))
    doc.add_paragraph()


def _build_financial(doc: Document) -> None:
    _section_band(doc, "Financial Impact")
    table = doc.add_table(rows=5, cols=2)
    _set_cell(table.rows[0].cells[0], "INITIAL FEES", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[0].cells[1], "$0 — open-source FYP stack, no licensing.", size=10)
    _set_cell(table.rows[1].cells[0], "RECURRING FEES", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[1].cells[1], "$0 — Gemini API on free tier, local detector runtime.", size=10, fill=ROW_ALT_FILL)
    _set_cell(table.rows[2].cells[0], "ASSUMPTIONS", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[2].cells[1], "Windows endpoints with audit policy enabled; psutil-supported OS.", size=10)
    _set_cell(table.rows[3].cells[0], "PRICING METHODOLOGY", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[3].cells[1], "Effort-only — academic project. Hardware reused from analyst workstation.", size=10, fill=ROW_ALT_FILL)
    _set_cell(table.rows[4].cells[0], "BUDGET IMPACT", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[4].cells[1], "No operating budget impact. Future SaaS deployment would shift cost to Gemini token usage + hosting.", size=10)
    doc.add_paragraph()
    _section_band(doc, "Timeline Impact")
    _paragraph(doc, "Report generation runs on demand and adds no measurable latency to the live "
                     "SOC pipeline. Risk-mitigation actions vary: low/medium ratings require no "
                     "schedule change; high/critical ratings should trigger immediate analyst review "
                     "and may delay any in-progress endpoint rollout until containment is confirmed.")
    doc.add_paragraph()


def _build_monitoring(doc: Document) -> None:
    _section_band(doc, "Risk Monitoring")
    _heading(doc, "Reviews of Risks & Issues", level=2)
    _kv_table(doc, [
        ("REVIEW FREQUENCY", "Continuous (every event tick) + analyst review on alert toast."),
        ("PARTIES RESPONSIBLE", "SOC Analyst, Detector Service."),
    ])
    _heading(doc, "Monitoring", level=2)
    _kv_table(doc, [
        ("REVIEW FREQUENCY", "Real-time via WebSocket dashboard at /admin."),
        ("PARTIES RESPONSIBLE", "SOC Analyst on shift; assistant agent for plain-English queries."),
    ])
    _heading(doc, "Reporting", level=2)
    _kv_table(doc, [
        ("REVIEW FREQUENCY", "On-demand DOCX export per session; markdown snapshot via /api/session/report."),
        ("PARTIES RESPONSIBLE", "SOC Analyst, project supervisor."),
    ])
    doc.add_paragraph()


def _build_categories(doc: Document) -> None:
    _section_band(doc, "Risk Categories")
    _paragraph(doc, "Grouping methodology: incidents are tagged by action family and MITRE technique.")
    for label, desc in [
        ("Privilege Escalation", "net user / localgroup admin add, runas, token misuse."),
        ("Defense Evasion", "firewall disable, antivirus tamper, log clearing."),
        ("Execution", "encoded PowerShell, suspicious child of office / browser, mimikatz."),
        ("Persistence", "service creation, scheduled task, registry Run-key writes."),
        ("Credential Access", "lsass dump, mimikatz, sekurlsa, procdump on lsass."),
        ("Exfiltration", "scp payroll, sensitive file copy, off-hours mass file access."),
    ]:
        _bullet(doc, f"{label}: {desc}")
    doc.add_paragraph()


def _build_risk_matrix(doc: Document, structured: dict[str, Any]) -> None:
    _section_band(doc, "Risk Assessment Matrix")
    risk = structured.get("risk_assessment", {})
    matrix = [
        ["LIKELIHOOD \\ SEVERITY", "ACCEPTABLE", "TOLERABLE", "UNDESIRABLE", "INTOLERABLE"],
        ["IMPROBABLE",   "LOW (1)",    "MEDIUM (4)", "MEDIUM (6)", "HIGH (10)"],
        ["POSSIBLE",     "LOW (2)",    "MEDIUM (5)", "HIGH (8)",   "EXTREME (11)"],
        ["PROBABLE",     "MEDIUM (3)", "HIGH (7)",   "HIGH (9)",   "EXTREME (12)"],
    ]
    table = doc.add_table(rows=len(matrix), cols=5)
    for ri, row in enumerate(matrix):
        for ci, val in enumerate(row):
            cell = table.rows[ri].cells[ci]
            if ri == 0 or ci == 0:
                _set_cell(cell, val, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL, align=WD_ALIGN_PARAGRAPH.CENTER)
            else:
                bucket = val.split(" ")[0]
                fill = RISK_MATRIX_FILL.get(bucket, "FFFFFF")
                _set_cell(cell, val, bold=False, size=9, fill=fill, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    _paragraph(
        doc,
        f"Current session rating: {risk.get('severity_level', 'LOW')} · "
        f"System state: {risk.get('overall_system_state', 'Normal')} · "
        f"Confidence: {risk.get('confidence_level', 'low')}.",
        italic=True,
        color=BRAND_GREY,
    )
    doc.add_paragraph()


def _build_mitigation_matrix(doc: Document) -> None:
    _section_band(doc, "Mitigation Grading Matrix")
    grades = [
        ["LIKELIHOOD \\ IMPACT", "LOW", "MEDIUM", "HIGH", "EXTREME"],
        ["LOW",    "N", "D", "C", "A"],
        ["MEDIUM", "D", "C", "B", "A"],
        ["HIGH",   "C", "B", "A", "A"],
    ]
    table = doc.add_table(rows=len(grades), cols=5)
    for ri, row in enumerate(grades):
        for ci, val in enumerate(row):
            cell = table.rows[ri].cells[ci]
            if ri == 0 or ci == 0:
                _set_cell(cell, val, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL, align=WD_ALIGN_PARAGRAPH.CENTER)
            else:
                _set_cell(cell, val, bold=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    actions = [
        ("A", "Priority — mitigation actions reducing both likelihood and impact identified and implemented immediately."),
        ("B", "Mitigation actions implemented throughout the project."),
        ("C", "Identify and cost mitigation actions for execution as funds permit."),
        ("D", "Risk noted. No action required unless grading increases."),
        ("N", "Risk noted. No action required unless grading increases."),
    ]
    table = doc.add_table(rows=len(actions) + 1, cols=2)
    _set_cell(table.rows[0].cells[0], "GRADE", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=10, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[0].cells[1], "POSSIBLE ACTION", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=10, fill=ROW_HEAD_FILL)
    for i, (grade, action) in enumerate(actions, start=1):
        _set_cell(table.rows[i].cells[0], grade, bold=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
        _set_cell(table.rows[i].cells[1], action, size=10, fill=(ROW_ALT_FILL if i % 2 == 0 else None))
    doc.add_paragraph()


def _build_session_findings(doc: Document, structured: dict[str, Any]) -> None:
    _section_band(doc, "Executive Summary")
    _paragraph(doc, structured.get("executive_summary", "—"))
    doc.add_paragraph()

    _section_band(doc, "Behavioral Analysis")
    _paragraph(doc, structured.get("behavioral_analysis_summary") or structured.get("plain_english", "—"))
    doc.add_paragraph()

    _section_band(doc, "Affected Systems")
    affected = structured.get("affected_systems") or []
    if not affected:
        _bullet(doc, "No endpoints have active alerts or incidents.")
    else:
        for sysrow in affected:
            _bullet(
                doc,
                f"{sysrow.get('hostname')} ({sysrow.get('username') or '—'}) — "
                f"trust {sysrow.get('trust_score', '—')}, "
                f"{sysrow.get('active_alerts', 0)} alerts, "
                f"{sysrow.get('active_incidents', 0)} incidents, "
                f"health {sysrow.get('health', '—')}.",
            )
    doc.add_paragraph()

    _section_band(doc, "Suspicious Behaviors")
    _paragraph(doc, structured.get("suspicious_behaviors", "—"))
    doc.add_paragraph()

    _section_band(doc, "Trust Trend")
    _paragraph(doc, structured.get("trust_trend_explanation", "—"))
    doc.add_paragraph()

    _section_band(doc, "Attack Chain Narrative")
    _paragraph(doc, structured.get("attack_chain_narrative", "—"))
    doc.add_paragraph()

    _section_band(doc, "Recommended Actions")
    for a in structured.get("recommended_actions", []):
        _bullet(doc, a)
    doc.add_paragraph()

    _section_band(doc, "Incident Summary")
    inc = structured.get("incident_summary", {})
    _kv_table(doc, [
        ("Total Events", str(inc.get("total_events", 0))),
        ("Alerts", str(inc.get("alert_count", 0))),
        ("Critical Events", str(inc.get("critical_events", 0))),
        ("Users Impacted", ", ".join(inc.get("users_impacted", [])) or "none"),
        ("Attack Chains", ", ".join(inc.get("attack_chains", [])) or "none"),
        ("Open Incidents", str(inc.get("incidents_open", 0))),
        ("Total Incidents", str(inc.get("incidents_total", 0))),
    ])
    doc.add_paragraph()

    findings = structured.get("technical_findings") or []
    _section_band(doc, "Technical Findings")
    if not findings:
        _paragraph(doc, "No technical findings recorded for this session.")
    else:
        table = doc.add_table(rows=len(findings) + 1, cols=5)
        headers = ["TIMESTAMP", "USER", "ACTION", "STATUS", "TRUST"]
        for ci, h in enumerate(headers):
            _set_cell(table.rows[0].cells[ci], h, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL, align=WD_ALIGN_PARAGRAPH.CENTER)
        for i, f in enumerate(findings, start=1):
            fill = ROW_ALT_FILL if i % 2 == 0 else None
            _set_cell(table.rows[i].cells[0], str(f.get("timestamp", "—")), size=9, fill=fill)
            _set_cell(table.rows[i].cells[1], str(f.get("user_id", "—")), size=9, fill=fill)
            _set_cell(table.rows[i].cells[2], str(f.get("action", "—")), size=9, fill=fill)
            _set_cell(table.rows[i].cells[3], str(f.get("status", "—")), size=9, fill=fill)
            _set_cell(table.rows[i].cells[4], str(f.get("trust_score", "—")), size=9, fill=fill, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()


def _build_stakeholders(doc: Document) -> None:
    _section_band(doc, "Stakeholder Tolerances")
    _paragraph(
        doc,
        "Demo / FYP context: no contingency reserve. Critical-rated sessions block "
        "demo flow until analyst confirms containment. Suspicious-rated sessions are "
        "tolerable provided analyst sign-off is captured in the session log.",
    )
    doc.add_paragraph()
    _section_band(doc, "Attachments")
    table = doc.add_table(rows=3, cols=3)
    _set_cell(table.rows[0].cells[0], "FILE / DOCUMENT NAME", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[0].cells[1], "FORMAT", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[0].cells[2], "DESCRIPTION", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size=9, fill=ROW_HEAD_FILL)
    _set_cell(table.rows[1].cells[0], "session-summary.json", size=9, fill=ROW_ALT_FILL)
    _set_cell(table.rows[1].cells[1], "JSON", size=9, fill=ROW_ALT_FILL)
    _set_cell(table.rows[1].cells[2], "Structured detector snapshot used to build this report.", size=9, fill=ROW_ALT_FILL)
    _set_cell(table.rows[2].cells[0], "live-dashboard URL", size=9)
    _set_cell(table.rows[2].cells[1], "URL", size=9)
    _set_cell(table.rows[2].cells[2], "/admin — realtime view of the same data.", size=9)


def build_docx(structured: dict[str, Any], theme: str = "amber") -> bytes:
    """Render the structured report into an in-memory .docx file.

    ``theme`` selects the accent palette only — layout, sections, and copy are
    identical so the dashboard export matches the SOC-admin report exactly
    apart from colour. Globals are swapped under a lock because the helper
    functions read the module-level palette at render time.
    """
    palette = THEMES.get(theme, THEMES["amber"])
    with _RENDER_LOCK:
        global BRAND_PRIMARY, SECTION_FILL
        prev_primary, prev_section = BRAND_PRIMARY, SECTION_FILL
        BRAND_PRIMARY = RGBColor(*palette["primary"])
        SECTION_FILL = palette["section_fill"]
        try:
            return _render_docx(structured)
        finally:
            BRAND_PRIMARY, SECTION_FILL = prev_primary, prev_section


def _render_docx(structured: dict[str, Any]) -> bytes:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    _build_cover(doc, structured)
    _build_ownership(doc, structured)
    _build_process(doc, structured)
    _build_roles(doc)
    _build_financial(doc)
    _build_monitoring(doc)
    _build_categories(doc)
    _build_risk_matrix(doc, structured)
    _build_mitigation_matrix(doc)
    _build_session_findings(doc, structured)
    _build_stakeholders(doc)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
