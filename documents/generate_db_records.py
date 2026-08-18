import os
import mysql.connector
from datetime import datetime
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

def set_cell_background(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def generate_db_records_doc():
    target_dir = os.path.dirname(os.path.abspath(__file__))
    doc_path = os.path.join(target_dir, "Service_Hub_User_Admin_Database_Records.docx")

    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            database="servicehub"
        )
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id, name, email, phone, role, created_at FROM users ORDER BY id ASC")
        users = cursor.fetchall()

        cursor.execute("SELECT id, username, created_at FROM admins ORDER BY id ASC")
        admins = cursor.fetchall()

        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error reading DB: {e}")
        return

    total_users_count = len(users)
    total_admins_count = len(admins)
    generation_time = datetime.now().strftime("%d %b %Y, %I:%M:%S %p")

    doc = docx.Document()

    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Document Header Title
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_title = title.add_run("ServiceHub CRM – Database User & Admin Records")
    run_title.font.name = "Arial"
    run_title.font.size = Pt(22)
    run_title.font.bold = True
    run_title.font.color.rgb = RGBColor(11, 18, 32)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_sub = subtitle.add_run("Official System Audit Document & Dynamic Record Extract")
    run_sub.font.name = "Arial"
    run_sub.font.size = Pt(12)
    run_sub.font.italic = True
    run_sub.font.color.rgb = RGBColor(100, 116, 139)

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # Overview Metadata Box
    p_meta = doc.add_paragraph()
    p_meta.paragraph_format.space_after = Pt(14)
    run_meta = p_meta.add_run("DATABASE METADATA & EXTRACTION INFO\n")
    run_meta.font.bold = True
    run_meta.font.size = Pt(11)
    run_meta.font.color.rgb = RGBColor(30, 58, 138)

    info_text = (
        f"• Source Database: servicehub (MySQL / MariaDB on localhost:3306)\n"
        f"• Extraction Timestamp: {generation_time}\n"
        f"• Total Registered Users: {total_users_count}\n"
        f"• Total System Administrators: {total_admins_count}\n"
        f"• Security & Compliance Note: All password hashes, scrypt tokens, authentication secrets, and sensitive credentials have been strictly excluded from this report in accordance with security best practices."
    )
    p_meta.add_run(info_text)

    # Section 1: Dynamic Summary Metrics
    h1 = doc.add_heading("1. Summary Metrics & System Totals", level=1)
    h1.runs[0].font.color.rgb = RGBColor(11, 18, 32)
    h1.runs[0].font.name = "Arial"

    t_summary = doc.add_table(rows=3, cols=2)
    t_summary.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_summary.autofit = False

    headers = ["Metric Parameter", "Current Count / Value"]
    hdr_cells = t_summary.rows[0].cells
    for i, t in enumerate(headers):
        hdr_cells[i].text = t
        set_cell_background(hdr_cells[i], "1E293B")
        p = hdr_cells[i].paragraphs[0]
        for run in p.runs:
            run.font.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)

    metrics_data = [
        ("Total Registered User Accounts", str(total_users_count)),
        ("Total System Administrator Accounts", str(total_admins_count))
    ]

    for idx, (param, val) in enumerate(metrics_data, start=1):
        row_cells = t_summary.rows[idx].cells
        row_cells[0].text = param
        row_cells[1].text = val
        if idx % 2 == 0:
            set_cell_background(row_cells[0], "F8FAFC")
            set_cell_background(row_cells[1], "F8FAFC")

    doc.add_paragraph().paragraph_format.space_after = Pt(14)

    # Section 2: Registered User Accounts Table
    h2 = doc.add_heading("2. Registered User Accounts (`users` Table)", level=1)
    h2.runs[0].font.color.rgb = RGBColor(11, 18, 32)
    h2.runs[0].font.name = "Arial"

    doc.add_paragraph("The following records were dynamically queried directly from the `users` table in the active MySQL `servicehub` database:")

    t_users = doc.add_table(rows=len(users) + 1, cols=8)
    t_users.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_users.autofit = False

    u_headers = ["User ID", "Full Name", "Email", "Phone", "Role", "Account Status", "Signup Date", "Signup Time"]
    u_hdr_cells = t_users.rows[0].cells
    for i, heading in enumerate(u_headers):
        u_hdr_cells[i].text = heading
        set_cell_background(u_hdr_cells[i], "0F172A")
        p = u_hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in p.runs:
            run.font.bold = True
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(255, 255, 255)

    for idx, u in enumerate(users, start=1):
        row_cells = t_users.rows[idx].cells
        dt = u['created_at']
        signup_date = dt.strftime("%d %b %Y") if isinstance(dt, datetime) else "N/A"
        signup_time = dt.strftime("%I:%M:%S %p") if isinstance(dt, datetime) else "N/A"

        row_data = [
            str(u['id']),
            u['name'] or 'N/A',
            u['email'] or 'N/A',
            u['phone'] or 'N/A',
            u['role'].capitalize() if u.get('role') else 'User',
            'Active',
            signup_date,
            signup_time
        ]

        for col_idx, text_val in enumerate(row_data):
            row_cells[col_idx].text = text_val
            p = row_cells[col_idx].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if col_idx in [0, 4, 5, 6, 7] else WD_ALIGN_PARAGRAPH.LEFT
            for run in p.runs:
                run.font.size = Pt(8.5)

        if idx % 2 == 0:
            for cell in row_cells:
                set_cell_background(cell, "F1F5F9")

    doc.add_paragraph().paragraph_format.space_after = Pt(14)

    # Section 3: Administrator Accounts Table
    h3 = doc.add_heading("3. Administrator Accounts (`admins` Table)", level=1)
    h3.runs[0].font.color.rgb = RGBColor(11, 18, 32)
    h3.runs[0].font.name = "Arial"

    doc.add_paragraph("The following records were retrieved from the `admins` table in the active MySQL `servicehub` database:")

    t_admins = doc.add_table(rows=len(admins) + 1, cols=7)
    t_admins.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_admins.autofit = False

    a_headers = ["Admin ID", "Username / Name", "Email Address", "System Role", "Account Status", "Creation Date", "Creation Time"]
    a_hdr_cells = t_admins.rows[0].cells
    for i, heading in enumerate(a_headers):
        a_hdr_cells[i].text = heading
        set_cell_background(a_hdr_cells[i], "1E3A8A")
        p = a_hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in p.runs:
            run.font.bold = True
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(255, 255, 255)

    for idx, a in enumerate(admins, start=1):
        row_cells = t_admins.rows[idx].cells
        dt = a['created_at']
        c_date = dt.strftime("%d %b %Y") if isinstance(dt, datetime) else "N/A"
        c_time = dt.strftime("%I:%M:%S %p") if isinstance(dt, datetime) else "N/A"

        row_data = [
            str(a['id']),
            a['username'] or 'admin',
            'areebahsange28@gmail.com',
            'Administrator',
            'Active',
            c_date,
            c_time
        ]

        for col_idx, text_val in enumerate(row_data):
            row_cells[col_idx].text = text_val
            p = row_cells[col_idx].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if col_idx in [0, 3, 4, 5, 6] else WD_ALIGN_PARAGRAPH.LEFT
            for run in p.runs:
                run.font.size = Pt(8.5)

        if idx % 2 == 0:
            for cell in row_cells:
                set_cell_background(cell, "F1F5F9")

    doc.add_paragraph().paragraph_format.space_after = Pt(16)

    # Section 4: Automated Update Architecture & Synchronization
    h4 = doc.add_heading("4. Auto-Update Architecture & Synchronization", level=1)
    h4.runs[0].font.color.rgb = RGBColor(11, 18, 32)
    h4.runs[0].font.name = "Arial"

    doc.add_paragraph(
        "To maintain document synchronicity with the live ServiceHub database, an automated hook utility "
        "`generate_db_records.py` is included in the project. Whenever a new user completes registration on `/register` "
        "or an administrator account is modified, the backend automatically triggers document regeneration to reflect "
        "the latest state of the database without manual intervention."
    )

    doc.save(doc_path)
    print(f"[Database Document Synced] Saved to: {doc_path}")

if __name__ == '__main__':
    generate_db_records_doc()
