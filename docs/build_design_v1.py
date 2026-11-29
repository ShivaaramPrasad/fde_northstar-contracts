"""Northstar Renewal MVP design artifacts, V1: adds department-based access control.
Writes HTML; print to PDF with headless Edge."""
import html
import json
import sys

OUT = sys.argv[1]

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: 'Segoe UI', Arial, sans-serif; color: #1f2d3d; font-size: 10.5pt; }
.page { position: relative; width: 210mm; height: 297mm; padding: 16mm 15mm 18mm; page-break-after: always; overflow: hidden; }
.page:last-child { page-break-after: auto; }
.page::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 4mm; background: #0b7f73; }
.kicker { font-size: 8.5pt; font-weight: 700; color: #0b7f73; letter-spacing: .04em; }
.section { font-size: 8.5pt; font-weight: 700; color: #5b6b7a; margin-top: 3mm; }
.tag { display: inline-block; font-size: 7pt; font-weight: 700; padding: .3mm 1.8mm; border-radius: 1mm; margin-left: 2mm; color: #fff; letter-spacing: .04em; }
.NEW { background: #b83a46; } .UPD { background: #a86414; }
h1 { font-size: 24pt; color: #152a3f; margin: 1mm 0 0; }
.sub { color: #5b6b7a; margin: 1mm 0 5mm; }
h2 { font-size: 13pt; color: #152a3f; margin: 4mm 0 2mm; }
p { margin: 0 0 2mm; line-height: 1.45; }
ul { margin: 0 0 2mm; padding-left: 5mm; line-height: 1.45; }
li { margin-bottom: 1mm; }
table { width: 100%; border-collapse: collapse; font-size: 9pt; table-layout: fixed; }
table.tight td { padding: 1mm 2.5mm; }
.dim { color: #5b6b7a; font-size: 8.3pt; font-weight: 400; }
th { background: #152a3f; color: #fff; text-align: left; padding: 2mm 2.5mm; font-weight: 600; }
td { padding: 1.3mm 2.5mm; border-bottom: 1px solid #dde3e8; vertical-align: top; line-height: 1.35; }
tr:nth-child(even) td { background: #f3f6f8; }
td.c { text-align: center; }
.y { color: #0b7f73; font-weight: 700; } .n { color: #b83a46; font-weight: 700; }
.note { background: #f1f5f7; border-radius: 2mm; padding: 3mm 4mm; color: #4d5d6c; font-size: 9pt; margin-top: 4mm; line-height: 1.4; }
.warn { background: #fbf1e4; border-left: 1.2mm solid #a86414; }
.hero { background: #152a3f; color: #fff; border-radius: 2.5mm; padding: 4mm 5mm; margin-bottom: 4mm; }
.hero b { color: #8fd8cc; font-size: 8.5pt; letter-spacing: .04em; }
.hero p { margin: 1.5mm 0 0; font-size: 10pt; }
.footer { position: absolute; left: 15mm; right: 15mm; bottom: 8mm; border-top: 1px solid #dde3e8; padding-top: 2mm;
          font-size: 8pt; color: #5b6b7a; display: flex; justify-content: space-between; }
.footer b { color: #0b7f73; }
code, .mono { font-family: Consolas, 'Courier New', monospace; font-size: 8.6pt; }
.m { display: inline-block; min-width: 13mm; text-align: center; border-radius: 1mm; padding: .3mm 1.2mm;
     font: 700 7.8pt Consolas, monospace; color: #fff; }
.GET { background: #2563a6; } .POST { background: #0b7f73; } .PUT { background: #a86414; } .DELETE { background: #b83a46; }
.cols { display: flex; gap: 4mm; align-items: flex-start; }
.col { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3mm; }
.ex { border: 1px solid #dde3e8; border-radius: 2mm; overflow: hidden; break-inside: avoid; }
.ex h3 { margin: 0; padding: 1.6mm 2.5mm; font-size: 9pt; background: #eef3f6; color: #152a3f; }
.ex .lbl { font-size: 7.5pt; font-weight: 700; color: #5b6b7a; padding: 1.2mm 2.5mm 0; text-transform: uppercase; letter-spacing: .04em; }
.ex pre { margin: 0; padding: 1mm 2.5mm 2mm; font: 7.4pt/1.3 Consolas, monospace; color: #1f2d3d; white-space: pre-wrap; }
.code { margin: 0; padding: 3mm 4mm; font: 7.9pt/1.38 Consolas, monospace; background: #f3f6f8; border: 1px solid #dde3e8;
        border-radius: 2mm; white-space: pre; color: #1f2d3d; }
.code .cm { color: #0b7f73; }
svg text { font-family: 'Segoe UI', Arial, sans-serif; }
"""

NAVY, TEAL, GREY, LINE = '#152a3f', '#0b7f73', '#5b6b7a', '#5b6b7a'
RED, AMBER, BLUE = '#b83a46', '#a86414', '#2563a6'
Y_, N_ = '<span class="y">✓</span>', '<span class="n">✗</span>'


def page(no, section, title, sub, body, tag=None):
    t = f'<span class="tag {tag}">{"NEW IN V1" if tag == "NEW" else "UPDATED IN V1"}</span>' if tag else ''
    return f"""<div class="page">
<div class="kicker">NORTHSTAR &nbsp;/&nbsp; CONTRACT LIFECYCLE MANAGEMENT</div>
<div class="section">{section}{t}</div>
<h1>{title}</h1><div class="sub">{sub}</div>
{body}
<div class="footer"><span>FDE WEEK 8 &bull; RENEWAL MVP &nbsp;/&nbsp; DESIGN ARTIFACTS V1</span><b>{no:02d}</b></div>
</div>"""


def table(headers, rows, widths=None, cls=''):
    cols_ = ''.join(f'<col style="width:{w}">' for w in widths) if widths else ''
    head = ''.join(f'<th>{h}</th>' for h in headers)
    rows = [[str(c).replace('CLM-', 'CLM&#8209;') for c in r] for r in rows]
    body = ''.join('<tr>' + ''.join(f'<td>{c}</td>' if not str(c).startswith('§') else f'<td class="c">{c[1:]}</td>'
                                    for c in r) + '</tr>' for r in rows)
    return f'<table class="{cls}"><colgroup>{cols_}</colgroup><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


# ---------------------------------------------------------------- SVG helpers
def box(x, y, w, h, stroke, fill='#fff', dash=False, r=6, sw=1.2):
    d = ' stroke-dasharray="5 4"' if dash else ''
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'


def text(x, y, s, size=11, weight=400, color=NAVY, anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{html.escape(s)}</text>'


def arrow(x1, y1, x2, y2):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{LINE}" stroke-width="1.4" marker-end="url(#ah)"/>'


DEFS = f'''<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
<path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker></defs>'''


def architecture_svg():
    s = [DEFS]
    s.append(box(20, 10, 640, 100, BLUE))
    s.append(text(36, 34, 'Frontend: React + TypeScript (Vite)', 13, 700))
    screens = ['Due renewals', 'Contract detail', 'Renewal form', 'My reviews', 'Renewal history', 'Access admin']
    for i, p in enumerate(screens):
        x = 36 + i * 102
        new = p == 'Access admin'
        s.append(box(x, 46, 96, 26, RED if new else BLUE, '#fbeef0' if new else '#eef4fb', r=4))
        s.append(text(x + 48, 63, p, 9.8, 600, RED if new else BLUE, 'middle'))
    s.append(text(36, 96, 'React Router  •  fetch client adds the JWT  •  menus shown by role from /auth/me (server re-checks everything)', 10, 400, GREY))
    s.append(arrow(340, 110, 340, 148))
    s.append(text(350, 133, 'HTTPS  •  JSON REST  •  Authorization: Bearer <JWT>', 10, 600, GREY))
    # Backend
    s.append(box(20, 150, 640, 312, TEAL, '#f4f8f8'))
    s.append(text(36, 174, 'Backend: FastAPI (Python)', 13, 700))
    s.append(box(36, 186, 608, 30, TEAL, r=4))
    s.append(text(48, 205, 'Routers', 10.5, 700))
    s.append(text(108, 205, '/auth  /dashboard  /contracts  /documents  /renewals  /reviews  /admin   +  Pydantic models', 10, 400, GREY))
    s.append(box(36, 224, 608, 40, TEAL, r=4))
    s.append(text(48, 241, 'Auth dependency: get_current_user()', 10.5, 700))
    s.append(text(48, 256, 'Verify JWT (holds user id only) → reload role, department and is_active from DB on every request', 10, 400, GREY))
    s.append(box(36, 272, 608, 40, RED, '#fbeef0', r=4, sw=1.6))
    s.append(text(48, 289, 'Access policy: visible_contract_ids(user)   — one rule for every query', 10.5, 700))
    s.append(text(48, 304, 'Home department  •  department grant  •  contract grant  •  owner.   RESTRICTED needs a contract grant.   Out of scope → 404', 9.6, 400, GREY))
    services = [('Contract service', 'Due / overdue list, detail,', 'versions, PDF streaming'),
                ('Renewal service', 'Drafts, date/reason checks,', 'duplicates, revisions'),
                ('Approval engine', 'State machine, join gate, no', 'self-approval, in-scope assignees'),
                ('Audit service', 'Append-only events incl.', 'grant / revoke / denied')]
    for i, (t, l1, l2) in enumerate(services):
        x = 36 + i * 154
        s.append(box(x, 320, 146, 62, TEAL, r=4))
        s.append(text(x + 10, 339, t, 10.5, 700))
        s.append(text(x + 10, 355, l1, 9.2, 400, GREY))
        s.append(text(x + 10, 369, l2, 9.2, 400, GREY))
    s.append(box(36, 390, 608, 30, TEAL, r=4))
    s.append(text(48, 409, 'Repository layer', 10.5, 700))
    s.append(text(150, 409, 'SQL via psycopg  •  every contract query joins visible_contract_ids()  •  FOR UPDATE on writes', 10, 400, GREY))
    s.append(text(36, 446, 'Services call each other in-process (modular monolith); only the repository layer touches the database.', 10, 400, GREY))
    s.append(f'<path d="M340,462 V484 M180,484 H500" stroke="{LINE}" stroke-width="1.4" fill="none"/>')
    s.append(arrow(180, 484, 180, 512))
    s.append(arrow(500, 484, 500, 512))
    s.append(box(20, 514, 320, 66, NAVY))
    s.append(text(36, 536, 'PostgreSQL', 13, 700))
    s.append(text(36, 553, 'departments, users, access grants, suppliers, contracts,', 10, 400, GREY))
    s.append(text(36, 568, 'versions, renewal requests / revisions, review tasks, audit', 10, 400, GREY))
    s.append(box(360, 514, 300, 66, NAVY))
    s.append(text(376, 536, 'Local document store', 13, 700))
    s.append(text(376, 553, 'Seeded contract PDFs (./storage), keyed by file_key', 10, 400, GREY))
    s.append(text(376, 568, 'Never public: streamed only after the access check', 10, 400, GREY))
    return f'<svg viewBox="0 0 680 586" width="100%">{"".join(s)}</svg>'


# ---------------------------------------------------------------- ER diagram
A, B, C = 18, 248, 480
W, HDR, ROW = 190, 22, 15
Y1, Y2, Y3 = 10, 262, 482

TABLES = {
    'suppliers': (A, Y1, [('PK', 'id', 'serial'), ('UQ', 'supplier_code', 'varchar'), ('', 'name', 'varchar'),
                          ('', 'category', 'varchar'), ('', 'is_active', 'boolean')]),
    'departments': (A, 136, [('PK', 'id', 'serial'), ('UQ', 'dept_code', 'varchar'), ('', 'name', 'varchar'),
                             ('', 'is_active', 'boolean')]),
    'contracts': (B, Y1, [('PK', 'id', 'serial'), ('UQ', 'contract_code', 'varchar'), ('FK', 'supplier_id', 'int'),
                          ('FK', 'owning_department_id', 'int'), ('FK', 'owner_id', 'int'), ('FK', 'approved_version_id', 'int'),
                          ('', 'title', 'varchar'), ('', 'category', 'varchar'), ('', 'confidentiality', 'varchar'),
                          ('', 'status', 'varchar'), ('', 'effective_date', 'date'),
                          ('', 'expiry_date', 'date'), ('', 'notice_deadline', 'date')]),
    'contract_versions': (C, Y1, [('PK', 'id', 'serial'), ('FK', 'contract_id', 'int'), ('', 'version_no', 'int'),
                                  ('', 'file_name', 'varchar'), ('', 'file_key', 'varchar'), ('', 'sha256', 'char(64)'),
                                  ('', 'status', 'varchar'), ('', 'uploaded_at', 'timestamptz')]),
    'users': (A, Y2, [('PK', 'id', 'serial'), ('UQ', 'email', 'varchar'), ('', 'full_name', 'varchar'),
                      ('FK', 'department_id', 'int'), ('', 'role', 'varchar'), ('', 'password_hash', 'varchar'),
                      ('', 'is_active', 'boolean')]),
    'renewal_requests': (B, Y2, [('PK', 'id', 'serial'), ('UQ', 'request_code', 'varchar'), ('FK', 'contract_id', 'int'),
                                 ('FK', 'created_by', 'int'), ('', 'cycle_key', 'varchar'), ('', 'status', 'varchar'),
                                 ('', 'current_revision', 'int'), ('', 'row_version', 'int'),
                                 ('', 'created_at', 'timestamptz'), ('', 'updated_at', 'timestamptz')]),
    'renewal_revisions': (C, Y2, [('PK', 'id', 'serial'), ('FK', 'request_id', 'int'), ('FK', 'contract_version_id', 'int'),
                                  ('FK', 'submitted_by', 'int'), ('', 'revision_no', 'int'), ('', 'proposed_start', 'date'),
                                  ('', 'proposed_end', 'date'), ('', 'proposed_value', 'numeric'), ('', 'currency', 'char(3)'),
                                  ('', 'reason', 'text'), ('', 'submitted_at', 'timestamptz')]),
    'access_grants': (A, Y3, [('PK', 'id', 'serial'), ('FK', 'user_id', 'int'), ('FK', 'department_id', 'int'),
                              ('FK', 'contract_id', 'int'), ('FK', 'granted_by', 'int'), ('', 'reason', 'text'),
                              ('', 'granted_at', 'timestamptz'), ('', 'expires_at', 'timestamptz'),
                              ('', 'revoked_at', 'timestamptz'), ('FK', 'revoked_by', 'int')]),
    'audit_events': (B, Y3, [('PK', 'id', 'bigserial'), ('FK', 'actor_id', 'int'), ('FK', 'contract_id', 'int'),
                             ('FK', 'request_id', 'int'), ('FK', 'revision_id', 'int'), ('', 'action', 'varchar'),
                             ('', 'old_status', 'varchar'), ('', 'new_status', 'varchar'), ('', 'remarks', 'text'),
                             ('', 'correlation_id', 'uuid'), ('', 'created_at', 'timestamptz')]),
    'review_tasks': (C, Y3, [('PK', 'id', 'serial'), ('FK', 'revision_id', 'int'), ('FK', 'assignee_id', 'int'),
                             ('', 'stage', 'varchar'), ('', 'status', 'varchar'), ('', 'decision_reason', 'text'),
                             ('', 'decided_at', 'timestamptz'), ('UQ', 'idempotency_key', 'varchar'),
                             ('', 'created_at', 'timestamptz')]),
}
NEW_TABLES = {'departments', 'access_grants'}
NEW_FIELDS = {('contracts', 'owning_department_id'), ('contracts', 'confidentiality'), ('users', 'department_id')}
KEY_COLOR = {'PK': AMBER, 'FK': BLUE, 'UQ': TEAL, 'PK FK': AMBER}


def tbox(name):
    x, y, fields = TABLES[name]
    return x, y, HDR + len(fields) * ROW + 6


def row_y(name, field):
    x, y, fields = TABLES[name]
    i = [f[1] for f in fields].index(field)
    return y + HDR + i * ROW + ROW / 2 + 1


def er_svg():
    s = [DEFS]
    for name, (x, y, fields) in TABLES.items():
        h = HDR + len(fields) * ROW + 6
        new = name in NEW_TABLES
        s.append(f'<rect x="{x}" y="{y}" width="{W}" height="{h}" rx="5" fill="#fff" stroke="{RED if new else TEAL}" stroke-width="{1.8 if new else 1.2}"/>')
        s.append(f'<path d="M{x},{y + HDR} V{y + 5} Q{x},{y} {x + 5},{y} H{x + W - 5} Q{x + W},{y} {x + W},{y + 5} V{y + HDR} Z" fill="{RED if new else NAVY}"/>')
        s.append(text(x + 8, y + 15.5, name + ('   NEW' if new else ''), 11, 700, '#fff'))
        for i, (key, fname, ftype) in enumerate(fields):
            ty = y + HDR + i * ROW + 12
            if (name, fname) in NEW_FIELDS:
                s.append(f'<rect x="{x + 2}" y="{ty - 11}" width="{W - 4}" height="{ROW - 1}" fill="#fbeef0"/>')
            if key:
                s.append(text(x + 6, ty, key, 7.8, 700, KEY_COLOR[key]))
            s.append(text(x + 38, ty, fname, 9.6, 600 if key.startswith('PK') or (name, fname) in NEW_FIELDS else 400,
                          RED if (name, fname) in NEW_FIELDS else NAVY))
            s.append(text(x + W - 6, ty, ftype, 8.6, 400, '#8795a1', 'end'))

    def card(x, y, label, anchor='middle'):
        return text(x, y, label, 9, 700, RED, anchor)

    def ortho(x1, y1, gx, x2, y2, dash=False):
        d = ' stroke-dasharray="5 3"' if dash else ''
        return f'<path d="M{x1},{y1} H{gx} V{y2} H{x2}" fill="none" stroke="{LINE}" stroke-width="1.2"{d}/>'

    def vline(name_top, name_bottom):
        x, y, h = tbox(name_top)
        _, y2, _ = tbox(name_bottom)
        return [f'<line x1="{x + W / 2}" y1="{y + h}" x2="{x + W / 2}" y2="{y2}" stroke="{LINE}" stroke-width="1.2"/>',
                card(x + W / 2 + 5, y + h + 11, '1', 'start'), card(x + W / 2 + 5, y2 - 4, 'N', 'start')]

    # suppliers 1 — N contracts
    y1, y2 = row_y('suppliers', 'id'), row_y('contracts', 'supplier_id')
    s += [ortho(A + W, y1, 216, B, y2), card(A + W + 4, y1 - 3, '1', 'start'), card(B - 4, y2 - 3, 'N', 'end')]
    # departments 1 — N contracts (owning department)
    y1, y2 = row_y('departments', 'id'), row_y('contracts', 'owning_department_id')
    s += [ortho(A + W, y1, 224, B, y2), card(A + W + 4, y1 - 3, '1', 'start'), card(B - 4, y2 - 3, 'N', 'end')]
    # users 1 — N contracts (owner) and renewal_requests (created_by)
    yu = row_y('users', 'id')
    y2 = row_y('contracts', 'owner_id')
    s += [ortho(A + W, yu, 232, B, y2), card(B - 4, y2 - 3, 'N', 'end'), card(A + W + 4, yu - 3, '1', 'start')]
    y2 = row_y('renewal_requests', 'created_by')
    s += [ortho(A + W, yu, 232, B, y2), card(B - 4, y2 - 3, 'N', 'end')]
    # departments 1 — N users
    s += vline('departments', 'users')
    # users 1 — N access_grants
    s += vline('users', 'access_grants')
    # departments 1 — N access_grants (left edge)
    y1, y2 = row_y('departments', 'id'), row_y('access_grants', 'department_id')
    s += [f'<path d="M{A},{y1} H6 V{y2} H{A}" fill="none" stroke="{LINE}" stroke-width="1.2" stroke-dasharray="5 3"/>',
          card(A - 2, y1 - 3, '1', 'end'), card(A - 2, y2 - 3, 'N', 'end')]
    # contracts 1 — N access_grants (dashed: optional)
    y1, y2 = row_y('contracts', 'notice_deadline'), row_y('access_grants', 'contract_id')
    s += [ortho(B, y1, 240, A + W, y2, dash=True), card(B - 4, y1 - 3, '1', 'end'), card(A + W + 4, y2 - 3, 'N', 'start')]
    # contracts 1 — N contract_versions
    y1, y2 = row_y('contracts', 'id'), row_y('contract_versions', 'contract_id')
    s += [ortho(B + W, y1, 458, C, y2), card(B + W + 4, y1 - 3, '1', 'start'), card(C - 4, y2 - 3, 'N', 'end')]
    # contracts.approved_version_id → contract_versions (0..1)
    y1 = row_y('contracts', 'approved_version_id')
    s += [f'<line x1="{B + W}" y1="{y1}" x2="{C}" y2="{y1}" stroke="{LINE}" stroke-width="1.2" stroke-dasharray="5 3"/>',
          card(C - 4, y1 - 3, '1', 'end'), card(B + W + 4, y1 - 3, '0..1', 'start')]
    s += vline('contracts', 'renewal_requests')
    s += vline('contract_versions', 'renewal_revisions')
    y1, y2 = row_y('renewal_requests', 'id'), row_y('renewal_revisions', 'request_id')
    s += [ortho(B + W, y1, 458, C, y2), card(B + W + 4, y1 - 3, '1', 'start'), card(C - 4, y2 - 3, 'N', 'end')]
    s += vline('renewal_revisions', 'review_tasks')
    s += vline('renewal_requests', 'audit_events')
    return f'<svg viewBox="0 0 680 688" width="100%">{"".join(s)}</svg>'


# ---------------------------------------------------------------- API examples
CODE_WIDTH = 57


def fmt(v, ind=0, lead=0):
    one = json.dumps(v, ensure_ascii=False, separators=(', ', ': '))
    if not isinstance(v, (dict, list)) or lead + len(one) <= CODE_WIDTH:
        return one
    pad, inner = ' ' * ind, ' ' * (ind + 2)
    if isinstance(v, dict):
        items = []
        for k, x in v.items():
            prefix = f'{inner}{json.dumps(k)}: '
            items.append(prefix + fmt(x, ind + 2, len(prefix)))
        return '{\n' + ',\n'.join(items) + '\n' + pad + '}'
    items = [inner + fmt(x, ind + 2, ind + 2) for x in v]
    return '[\n' + ',\n'.join(items) + '\n' + pad + ']'


def cols(left, right):
    return f'<div class="cols"><div class="col">{"".join(left)}</div><div class="col">{"".join(right)}</div></div>'


def ex(title, method, path, req=None, resp=None, status='200 OK', note=None):
    parts = [f'<div class="ex"><h3><span class="m {method}">{method}</span> <code>{html.escape(path)}</code></h3>']
    if title:
        parts.append(f'<div class="lbl" style="text-transform:none;letter-spacing:0;font-weight:600">{title}</div>')
    if req is not None:
        parts.append(f'<div class="lbl">Request body</div><pre>{html.escape(fmt(req))}</pre>')
    if resp is not None:
        body = resp if isinstance(resp, str) else fmt(resp)
        parts.append(f'<div class="lbl">Response &nbsp;{status}</div><pre>{html.escape(body)}</pre>')
    if note:
        parts.append(f'<div class="lbl" style="text-transform:none;letter-spacing:0;font-weight:400;padding-bottom:2mm">{note}</div>')
    parts.append('</div>')
    return ''.join(parts)


pages = []

# ================================================================ Page 1: what changed
gap_rows = [
    ['1', 'No department in the model', '<code>users</code> have only a global <code>role</code>; <code>contracts</code> have no owning department. '
     'Nothing in the design can say "an IT Operations employee sees IT Operations contracts".'],
    ['2', 'Access was hand-maintained, per contract', '<code>contract_access(user_id, contract_id)</code> rows had to be inserted one by one. A new contract was '
     'invisible to its own department until someone added rows, and a new joiner saw nothing. There was no endpoint, grantor, reason or audit for these rows.'],
    ['3', 'Movers and leavers keep stale access', 'Rows never expired. An employee who moved from IT Operations to Facilities kept every IT contract.'],
    ['4', 'Business owner role missing', 'The brief (slides 4–5) has a <b>Business owner</b> lane and shows "Owner: Kavya Rao, IT Operations". '
     'V0 made Kavya Rao a PROCUREMENT user, which mixed up the owner and the person who runs the renewal.'],
    ['5', 'No restricted contracts', 'Anyone with scope saw every contract. The brief requires that the system <i>blocks restricted access</i> (slide 10).'],
    ['6', 'Reviewer scope undefined', 'Finance, Legal and Approver tasks were assigned without checking that the reviewer may see the contract.'],
    ['7', 'One rule for UI, API, RAG and MCP', 'The brief (slides 7–8) needs the same access rule on every route. V0 had no single reusable rule.'],
]
change_rows = [
    ['<code>departments</code> table; <code>users.department_id</code>; <code>contracts.owning_department_id</code> and <code>confidentiality</code>', '06, 07'],
    ['<code>access_grants</code> replaces <code>contract_access</code>: department or contract grants with grantor, reason, expiry and soft revoke', '06, 07, 08'],
    ['Four visibility rules plus default deny, in one SQL function <code>visible_contract_ids(user)</code>', '04, 08'],
    ['New BUSINESS_OWNER role. ADMIN manages access but has no contract scope', '04'],
    ['Reviewers are assigned only from users who have the contract in scope', '03, 05'],
    ['<code>/admin</code> endpoints for departments and grants; <code>/auth/me</code> returns department and scope', '09, 13'],
    ['Examples now use a separate Procurement user (Rahul Verma). Kavya Rao is the IT Operations owner', '10–12'],
    ['Access acceptance tests: 14 positive and negative cases', '14'],
]
pages.append(page(1, '00 / DESIGN REVIEW', 'Department access: gap and V1 changes',
    'Review of the V0 design artifacts against the Week 8 brief, and what V1 changes.',
    """<div class="hero"><b>FINDING: CONFIRMED</b>
<p>V0 did not control access by department. It decided access from a user's role and from per-user, per-contract rows in
<code style="color:#8fd8cc">contract_access</code>. Nothing tied an employee to a department or a contract to the department that owns it.</p></div>
<h2>Gaps found in V0</h2>""" +
    table(['#', 'Gap', 'Why it matters'], gap_rows, ['5%', '27%', '68%']) +
    '<h2>What V1 changes</h2>' + table(['Change', 'Pages'], change_rows, ['86%', '14%'], cls='tight'),
    tag='NEW'))

# ================================================================ Page 2: architecture
pages.append(page(2, '01 / HIGH-LEVEL ARCHITECTURE', 'System architecture',
    'React → FastAPI → PostgreSQL. A modular monolith: one UI, one API, one database and a local document store.',
    """<div class="hero"><b>MVP SCOPE THIS DESIGN COVERS</b>
<p>A Procurement Officer finds contracts near their notice deadline, opens the approved document, creates a renewal
request and submits it. Finance and Legal review it in parallel, a decision-maker gives the final approval, and every step is audited.
<b style="font-size:10pt;letter-spacing:0">Each user sees only the contracts their department and grants allow.</b></p></div>
""" + architecture_svg() + """
<div class="note"><b>Later phases, not in this design:</b> AI / RAG over contract documents (pgvector), MCP tools, email/SMS alerts,
ERP integration, e-signature and production deployment. RAG and MCP must use the same <code>visible_contract_ids()</code> rule.</div>""",
    tag='UPD'))

# ================================================================ Page 3: components
comp_rows = [
    ['<b>React UI</b>', 'Six screens: Due renewals, Contract detail, Renewal form, My reviews, Renewal history and <b>Access admin</b> (ADMIN only). '
     'Keeps the JWT in memory and shows menus based on the role from <code>/auth/me</code>. It never decides permissions.'],
    ['<b>Auth dependency</b>', 'Runs on every route except login. Verifies the JWT, which holds only the user id, then reloads role, department and '
     '<code>is_active</code> from the database. A department move or deactivation applies on the next request.'],
    ['<b>Access policy</b>', '<b>New.</b> <code>visible_contract_ids(user)</code> applies four rules: home department, department grant, contract grant and owner. '
     'Everything else is denied. Every contract, document, renewal, review and audit query uses it. Out of scope returns 404.'],
    ['<b>Contract service</b>', 'Lists due and overdue contracts in scope by <code>notice_deadline</code>. Returns detail and version history, '
     'and streams a PDF only after the access check.'],
    ['<b>Renewal service</b>', 'Creates, edits and discards drafts for contracts in scope. Validates dates, reason and value, '
     'allows one open request per contract and cycle, and freezes the revision on submit.'],
    ['<b>Approval engine</b>', 'Runs the state machine and the join gate, and blocks self-approval. Assigns each task to a user with the stage role '
     '<i>and</i> the contract in scope, otherwise returns 409. Re-checks the assignee\'s scope at decision time.'],
    ['<b>Audit service</b>', 'Append-only <code>audit_events</code>, written in the same transaction. Also records GRANT_CREATED, GRANT_REVOKED and '
     'document ACCESS_DENIED.'],
    ['<b>PostgreSQL / store</b>', 'System of record, with constraints that back up the service rules. PDFs sit on local disk under <code>file_key</code> and have no public path.'],
]
flow_rows = [
    ['1', 'React', 'Rahul (Procurement) clicks <b>Submit for review</b>. The UI sends <code>POST /renewals/7/submit</code> with <code>expected_row_version</code>.'],
    ['2', 'Auth + access policy', 'Verifies the JWT and reloads Rahul. Checks that CLM-101 is in <code>visible_contract_ids(Rahul)</code> '
     '(via his ITOPS department grant) and that he is the creator. If not in scope, returns 404.'],
    ['3', 'Renewal service', 'Locks the request row (<code>FOR UPDATE</code>), checks the status and row version, and validates dates, reason and value.'],
    ['4', 'Approval engine', 'Freezes the revision, then picks FINANCE and LEGAL assignees whose scope covers CLM-101, never the requester. '
     'Status becomes IN_REVIEW.'],
    ['5', 'Audit service', 'Inserts a <code>SUBMITTED</code> event. Everything commits in one transaction, or nothing does.'],
    ['6', 'React', 'Receives <code>200</code> with the request code, status and task list.'],
]
pages.append(page(3, '01 / HIGH-LEVEL ARCHITECTURE', 'Key components and interactions',
    'What each part does, and how one renewal request moves through the layers.',
    '<h2>Components</h2>' + table(['Component', 'Responsibility'], comp_rows, ['21%', '79%']) +
    '<h2>Example interaction: submit a renewal for review</h2>' + table(['#', 'Layer', 'What happens'], flow_rows, ['5%', '19%', '76%']),
    tag='UPD'))

# ================================================================ Page 4: access model
rule_rows = [
    ['<b>R1</b> Home department', 'The contract\'s <code>owning_department_id</code> equals the user\'s <code>department_id</code>',
     'Kavya Rao (IT Operations) sees IT Operations contracts', '§No'],
    ['<b>R2</b> Department grant', 'The user has an active grant for the contract\'s owning department',
     'Rahul Verma (Procurement) covers ITOPS and FAC. Finance, Legal and Approver users cover the departments they review', '§No'],
    ['<b>R3</b> Contract grant', 'The user has an active grant for this one contract',
     'Priya Nair (Finance) is granted CLM-104 so she can review it', '§Yes'],
    ['<b>R4</b> Owner', 'The user is <code>contracts.owner_id</code>', 'Arjun Shah owns the restricted CLM-104', '§Yes'],
]
role_rows = [
    ['<b>BUSINESS_OWNER</b>', '§' + Y_, '§–', '§–', '§–', '§–'],
    ['<b>PROCUREMENT</b>', '§' + Y_, '§' + Y_, '§–', '§–', '§–'],
    ['<b>FINANCE</b> / <b>LEGAL</b>', '§' + Y_, '§–', '§' + Y_ + ' own stage, if assigned', '§–', '§–'],
    ['<b>APPROVER</b>', '§' + Y_, '§–', '§–', '§' + Y_ + ' if assigned', '§–'],
    ['<b>ADMIN</b>', '§' + N_ + ' no scope', '§–', '§–', '§–', '§' + Y_ + ' not for self'],
]
pages.append(page(4, '02 / ACCESS CONTROL', 'Department-based access model',
    'Two separate checks. <b>Scope</b> decides which contracts you can see. <b>Role</b> decides what you can do with them.',
    '<h2>Scope: which contracts a user can see</h2>' +
    table(['Rule', 'Visible when', 'Example (seed data)', 'Covers RESTRICTED?'], rule_rows, ['19%', '33%', '34%', '14%']) +
    """<div class="note">Anything not matched by R1–R4 is <b>denied</b>. A grant is <i>active</i> while <code>revoked_at IS NULL</code> and
<code>expires_at</code> is empty or in the future. A <b>RESTRICTED</b> contract (for example a security-sensitive licence) is hidden even from its own
department; only R3 and R4 reach it. ADMIN never gets contract scope. Inactive users get 401.</div>
<h2>Role: what a user can do with contracts in scope</h2>""" +
    table(['Role', 'View contracts, documents, history', 'Create / edit / submit renewal', 'Finance / Legal review', 'Final decision',
           'Manage departments, users, grants'], role_rows, ['20%', '17%', '16%', '17%', '13%', '17%']) +
    """<div class="note"><b>Out of scope → 404.</b> The contract looks the same as one that doesn't exist.
<b>In scope but wrong role → 403.</b> For example, Kavya can see CLM-101 but cannot create its renewal. Role and department come from the database, never from the request.</div>
<div class="note warn"><b>Open decisions to confirm with Northstar.</b> (1) Should business owners raise renewal requests themselves? V1 keeps this with Procurement, as in the MVP.
(2) Should Finance and Legal see a whole department, or only contracts with a task? V1 uses department grants so the review queue has context.
(3) Who may grant access to RESTRICTED contracts? V1 lets ADMIN do it, with a required reason.</div>""",
    tag='NEW'))

# ================================================================ Page 5: worked example + enforcement
matrix_rows = [
    ['<b>Kavya Rao</b><br><span class="dim">BUSINESS_OWNER · ITOPS</span>', '§' + Y_ + ' R1 R4', '§' + N_, '§' + N_, '§' + N_],
    ['<b>Arjun Shah</b><br><span class="dim">BUSINESS_OWNER · ITOPS</span>', '§' + Y_ + ' R1', '§' + N_, '§' + N_, '§' + Y_ + ' R4'],
    ['<b>Rahul Verma</b><br><span class="dim">PROCUREMENT · PROC · grants ITOPS, FAC</span>', '§' + Y_ + ' R2', '§' + Y_ + ' R2', '§' + N_, '§' + N_],
    ['<b>Priya Nair</b><br><span class="dim">FINANCE · FIN · grants ITOPS, FAC, LOG, CLM-104</span>', '§' + Y_ + ' R2', '§' + Y_ + ' R2', '§' + Y_ + ' R2', '§' + Y_ + ' R3'],
    ['<b>Farah Khan</b><br><span class="dim">ADMIN · SYSADM</span>', '§' + N_, '§' + N_, '§' + N_, '§' + N_],
]
enforce_rows = [
    ['<b>Lists</b><br><span class="dim">contracts, dashboard, renewals, review queue</span>', 'The SQL joins <code>visible_contract_ids(:uid)</code>, '
     'so rows out of scope never leave the database. Counts and pagination are already filtered.'],
    ['<b>Single reads</b><br><span class="dim">contract, renewal, history, PDF</span>', '<code>require_contract_access(user, contract_id)</code> returns 404 if the contract is not in scope. '
     'A denied PDF request also writes an ACCESS_DENIED audit event.'],
    ['<b>Writes</b><br><span class="dim">create / submit / decide</span>', 'Scope and role are checked again inside the same transaction, after <code>FOR UPDATE</code>, '
     'so a grant revoked mid-flow is honoured.'],
    ['<b>Reviewer assignment</b>', 'Candidates must be active, have the stage role, have the contract in scope, and not be the requester '
     '(nor an earlier reviewer on that revision, for FINAL). Fewest open tasks wins. If none, 409 NO_ELIGIBLE_REVIEWER.'],
    ['<b>React UI</b>', 'Shows menus by role and lists only what the API returns. It adds no protection of its own.'],
    ['<b>Later: RAG / MCP</b>', 'pgvector chunks carry <code>contract_id</code> and are filtered by the same function before ranking. '
     'MCP tools call these FastAPI endpoints with the user\'s own token.'],
]
pages.append(page(5, '02 / ACCESS CONTROL', 'Worked example and enforcement points',
    'The same seed data used in the API examples, and where the rule is applied.',
    '<h2>Who sees which contract (seed data)</h2>' +
    table(['User', 'CLM-101 Apex IT<br><span class="dim" style="color:#cfd8df">ITOPS · STANDARD</span>',
           'CLM-102 Meridian<br><span class="dim" style="color:#cfd8df">FAC · STANDARD</span>',
           'CLM-103 Orbit<br><span class="dim" style="color:#cfd8df">LOG · STANDARD</span>',
           'CLM-104 Vertex<br><span class="dim" style="color:#cfd8df">ITOPS · RESTRICTED</span>'],
          matrix_rows, ['32%', '17%', '17%', '17%', '17%']) +
    """<div class="note">Kavya and Rahul both cover ITOPS but cannot see Vertex (CLM-104), because it is RESTRICTED. Arjun can, because he owns it.
Farah administers access but sees no contract content. The worked example is the access test suite on page 14.</div>
<h2>Where the rule is enforced</h2>""" + table(['Surface', 'How'], enforce_rows, ['26%', '74%']) +
    """<div class="note"><b>Joiners, movers and leavers.</b> A joiner gets R1 as soon as <code>department_id</code> is set. A mover loses the old
department on the next request, because the JWT does not carry department or scope. A leaver is set to <code>is_active = false</code> and gets 401.
Grants are revoked rather than deleted, so the history remains.</div>""",
    tag='NEW'))

# ================================================================ Page 6: ER diagram
pages.append(page(6, '03 / DATABASE DESIGN', 'ER diagram',
    'Ten tables. <span style="color:#b83a46;font-weight:600">Red</span> marks what V1 adds for department access. Every review decision still points to the exact revision and contract version.',
    er_svg() + """
<div class="note"><b>Legend:</b> <span style="color:#a86414;font-weight:700">PK</span> primary key &nbsp;
<span style="color:#2563a6;font-weight:700">FK</span> foreign key &nbsp; <span style="color:#0b7f73;font-weight:700">UQ</span> unique &nbsp;
<span style="color:#b83a46;font-weight:700">1 / N</span> cardinality &nbsp; dashed line = optional. Left out to keep the diagram readable:
<code>access_grants.granted_by / revoked_by</code>, <code>review_tasks.assignee_id</code>, <code>renewal_revisions.submitted_by</code> and
<code>audit_events.actor_id</code> (all → <code>users</code>). <code>contract_access</code> from V0 is replaced by <code>access_grants</code>.</div>""",
    tag='UPD'))

# ================================================================ Page 7: tables
tbl_rows = [
    ['<b>departments</b> <span class="tag NEW">NEW</span><br><span class="dim">Org units (seeded).</span>', '<code>dept_code</code> unique (ITOPS, FAC, LOG, PROC, FIN, LEG, EXEC, SYSADM).'],
    ['<b>users</b><br><span class="dim">Seeded staff accounts.</span>', '<code>email</code> unique. <code>department_id</code> NOT NULL → departments. <code>role</code> ∈ '
     '<b>BUSINESS_OWNER</b>, PROCUREMENT, FINANCE, LEGAL, APPROVER, ADMIN.'],
    ['<b>suppliers</b><br><span class="dim">Supplier master (seeded).</span>', '<code>supplier_code</code> unique.'],
    ['<b>contracts</b><br><span class="dim">One per supplier agreement.</span>', '<code>contract_code</code> unique. <code>owning_department_id</code> NOT NULL. '
     '<code>confidentiality</code> ∈ STANDARD, RESTRICTED (default STANDARD). <code>status</code> ∈ ACTIVE, EXPIRED, TERMINATED. CHECK <code>notice_deadline &lt;= expiry_date</code>. '
     'The owner must belong to the owning department (service check). <code>approved_version_id</code> must belong to the same contract.'],
    ['<b>contract_versions</b><br><span class="dim">Immutable file metadata.</span>', 'UNIQUE (<code>contract_id, version_no</code>). <code>status</code> ∈ APPROVED, ARCHIVED. '
     '<code>sha256</code> detects file tampering.'],
    ['<b>access_grants</b> <span class="tag NEW">NEW</span><br><span class="dim">Replaces contract_access.</span>', 'CHECK exactly one of <code>department_id</code> / <code>contract_id</code> is set. '
     'CHECK <code>granted_by &lt;&gt; user_id</code> (no self-grant). CHECK <code>expires_at &gt; granted_at</code>. <code>reason</code> NOT NULL. '
     'Partial UNIQUE (<code>user_id, department_id</code>) and (<code>user_id, contract_id</code>) WHERE <code>revoked_at IS NULL</code>. Never deleted; revoked by setting <code>revoked_at / revoked_by</code>.'],
    ['<b>renewal_requests</b><br><span class="dim">One per contract and cycle.</span>', '<code>request_code</code> unique. <code>status</code> ∈ DRAFT, IN_REVIEW, PENDING_DECISION, '
     'RETURNED, APPROVED, REJECTED. Partial UNIQUE (<code>contract_id, cycle_key</code>) WHERE status is open. <code>row_version</code> for optimistic locking.'],
    ['<b>renewal_revisions</b><br><span class="dim">Proposal; new one per resubmit.</span>', 'UNIQUE (<code>request_id, revision_no</code>). CHECK <code>proposed_end &gt; proposed_start</code>, '
     '<code>proposed_value &gt;= 0</code>. <code>submitted_at</code> NULL = editable draft, otherwise read-only.'],
    ['<b>review_tasks</b><br><span class="dim">One per stage per revision.</span>', 'UNIQUE (<code>revision_id, stage</code>). <code>stage</code> ∈ FINANCE, LEGAL, FINAL. '
     '<code>status</code> ∈ PENDING, APPROVED, RETURNED, REJECTED, CANCELLED. <code>idempotency_key</code> unique. The assignee must have the contract in scope when assigned.'],
    ['<b>audit_events</b><br><span class="dim">Append-only history.</span>', 'Insert only (no UPDATE/DELETE grants). Records actor, action, old → new status, remarks and <code>correlation_id</code>. '
     'New actions: GRANT_CREATED, GRANT_REVOKED, USER_DEPARTMENT_CHANGED, ACCESS_DENIED.'],
]
pages.append(page(7, '03 / DATABASE DESIGN', 'Tables and key fields',
    'The constraints that keep the data correct even if a service has a bug.',
    table(['Table', 'Key fields and constraints'], tbl_rows, ['25%', '75%']) +
    """<div class="note"><b>Indexes for the access check:</b> <code>users(department_id)</code>, <code>contracts(owning_department_id)</code>,
<code>access_grants(user_id) WHERE revoked_at IS NULL</code>. These keep <code>visible_contract_ids()</code> cheap on every request.</div>""",
    tag='UPD'))

# ================================================================ Page 8: relationships + SQL
rel_rows = [
    ['departments → users', '1 : N', '<code>users.department_id</code>'],
    ['departments → contracts (owning)', '1 : N', '<code>contracts.owning_department_id</code>'],
    ['suppliers → contracts', '1 : N', '<code>contracts.supplier_id</code>'],
    ['users → contracts (owner)', '1 : N', '<code>contracts.owner_id</code>'],
    ['users → access_grants', '1 : N', '<code>access_grants.user_id</code> (+ <code>granted_by</code>, <code>revoked_by</code>)'],
    ['departments / contracts → access_grants', '1 : N', '<code>access_grants.department_id</code> <i>or</i> <code>contract_id</code>'],
    ['contracts → contract_versions', '1 : N', '<code>contract_versions.contract_id</code> (+ <code>approved_version_id</code>)'],
    ['contracts → renewal_requests', '1 : N', '<code>renewal_requests.contract_id</code> (one open per cycle)'],
    ['renewal_requests → renewal_revisions', '1 : N', '<code>renewal_revisions.request_id</code>'],
    ['renewal_revisions → review_tasks', '1 : N', '<code>review_tasks.revision_id</code> (max 3 stages)'],
    ['renewal_requests → audit_events', '1 : N', '<code>audit_events.request_id</code> (+ <code>actor_id</code>, <code>revision_id</code>)'],
]
SQL = """<span class="cm">-- One rule for every contract query (UI, API and, later, RAG and MCP)</span>
CREATE FUNCTION visible_contract_ids(p_user int)
RETURNS TABLE (contract_id int) LANGUAGE sql STABLE AS $$
  SELECT c.id
  FROM contracts c
  JOIN users u ON u.id = p_user AND u.is_active AND u.role &lt;&gt; 'ADMIN'
  WHERE c.owner_id = u.id                                     <span class="cm">-- R4 owner</span>
     OR EXISTS (SELECT 1 FROM access_grants g                 <span class="cm">-- R3 contract grant</span>
                WHERE g.user_id = u.id AND g.contract_id = c.id
                  AND g.revoked_at IS NULL
                  AND (g.expires_at IS NULL OR g.expires_at &gt; now()))
     OR (c.confidentiality = 'STANDARD' AND (
            c.owning_department_id = u.department_id         <span class="cm">-- R1 home department</span>
         OR EXISTS (SELECT 1 FROM access_grants g             <span class="cm">-- R2 department grant</span>
                    WHERE g.user_id = u.id
                      AND g.department_id = c.owning_department_id
                      AND g.revoked_at IS NULL
                      AND (g.expires_at IS NULL OR g.expires_at &gt; now()))));
$$;

<span class="cm">-- Usage in every repository query</span>
SELECT ... FROM contracts c
WHERE c.id IN (SELECT contract_id FROM visible_contract_ids(:uid)) AND ...;"""
pages.append(page(8, '03 / DATABASE DESIGN', 'Relationships and the access function',
    'How the tables connect, and the single SQL function that enforces department access.',
    '<h2>Relationships</h2>' + table(['Relationship', 'Card.', 'Implemented by'], rel_rows, ['38%', '9%', '53%'], cls='tight') +
    '<h2>visible_contract_ids(user) <span class="tag NEW">NEW</span></h2><pre class="code">' + SQL + '</pre>' +
    """<div class="note">The function lives in the database so that the API, a future RAG retriever and SQL reports all use exactly the same rule.
Later, PostgreSQL row-level security can call it as a second line of defence.</div>""",
    tag='UPD'))

# ================================================================ Page 9: endpoints
def ep(method, path, purpose, who, code, new=False):
    pu = purpose + (' <span class="tag NEW">NEW</span>' if new else '')
    return [f'<span class="m {method}">{method}</span>', f'<code>{html.escape(path)}</code>', pu, who, code]


ep_rows = [
    ep('POST', '/auth/login', 'Sign in, return a JWT', 'Public', '200'),
    ep('GET', '/auth/me', 'User, department and scope', 'Any user', '200'),
    ep('GET', '/dashboard/summary?window_days=30', 'Due / awaiting / overdue counts', 'Any user', '200'),
    ep('GET', '/contracts?due_within=30&search=&page=1', 'Due and overdue contracts', 'Any user', '200'),
    ep('GET', '/contracts/{contract_id}', 'Detail, versions, open renewal', 'Any user', '200'),
    ep('GET', '/documents/{version_id}/content', 'Stream the approved PDF', 'Any user', '200'),
    ep('GET', '/renewals?status=&contract_id=', 'Renewal history list', 'Any user', '200'),
    ep('POST', '/renewals', 'Create a draft renewal', 'Procurement', '201'),
    ep('GET', '/renewals/{renewal_id}', 'Request, revision and tasks', 'Any user', '200'),
    ep('PUT', '/renewals/{renewal_id}', 'Replace draft or returned', 'Creator', '200'),
    ep('DELETE', '/renewals/{renewal_id}', 'Discard an unsubmitted draft', 'Creator', '204'),
    ep('POST', '/renewals/{renewal_id}/submit', 'Freeze revision, create tasks', 'Creator', '200'),
    ep('GET', '/renewals/{renewal_id}/history', 'Audit timeline', 'Any user', '200'),
    ep('GET', '/reviews/my?status=PENDING', 'My assigned review tasks', 'Reviewer', '200'),
    ep('POST', '/reviews/{task_id}/decision', 'Approve, return or reject', 'Assignee', '200'),
    ep('GET', '/admin/departments', 'List departments', 'Admin', '200', True),
    ep('GET', '/admin/users/{user_id}/access', 'Effective scope + reasons', 'Admin', '200', True),
    ep('POST', '/admin/access-grants', 'Grant dept. / contract', 'Admin', '201', True),
    ep('DELETE', '/admin/access-grants/{grant_id}', 'Revoke a grant (soft)', 'Admin', '204', True),
    ep('PUT', '/admin/users/{user_id}/department', 'Change department', 'Admin', '200', True),
]
err_rows = [
    ['<b>401</b> Unauthorized', 'Missing, invalid or expired JWT, or the user is inactive.'],
    ['<b>403</b> Forbidden', 'In scope but wrong role, not the assignee, self-approval, self-grant, or scope revoked.'],
    ['<b>404</b> Not found', 'Doesn\'t exist <i>or</i> not in <code>visible_contract_ids(user)</code>; both look the same.'],
    ['<b>409</b> Conflict', 'Duplicate request or grant, stale <code>row_version</code>, wrong state, NO_ELIGIBLE_REVIEWER.'],
    ['<b>422</b> Unprocessable', 'Invalid dates, reason or value; a grant without exactly one target or a reason.'],
    ['<b>500 / 503</b>', 'Server or database failure. The transaction rolls back, so nothing is partly saved.'],
]
pages.append(page(9, '04 / API DESIGN', 'REST endpoints',
    'Base URL <code>http://localhost:8000/api/v1</code>. Every route except login needs a Bearer token. Every contract, document, '
    'renewal and review route also requires the contract to be in <code>visible_contract_ids(user)</code>.',
    table(['Method', 'Path', 'Purpose', 'Who', 'Code'], ep_rows, ['11%', '41%', '28%', '14%', '6%'], cls='tight') +
    '<h2>Error responses</h2>' + table(['Status', 'When'], err_rows, ['18%', '82%'], cls='tight'),
    tag='UPD'))

# ================================================================ Page 10: req/resp 1/4
contract_list = {
    "as_of": "2026-11-28", "window_days": 30, "total": 2, "page": 1, "size": 20,
    "items": [
        {"id": 1, "contract_code": "CLM-101", "supplier_name": "Apex IT Services",
         "department": "ITOPS", "confidentiality": "STANDARD", "owner_name": "Kavya Rao",
         "notice_deadline": "2026-12-15", "expiry_date": "2027-01-14", "alert": "DUE", "open_renewal_status": None},
    ],
}
contract_detail = {
    "id": 1, "contract_code": "CLM-101", "title": "Managed IT support", "status": "ACTIVE",
    "supplier": {"id": 4, "name": "Apex IT Services"},
    "owning_department": {"code": "ITOPS", "name": "IT Operations"}, "confidentiality": "STANDARD",
    "owner": {"id": 2, "name": "Kavya Rao"},
    "effective_date": "2024-01-15", "expiry_date": "2027-01-14", "notice_deadline": "2026-12-15",
    "approved_version": {"id": 12, "version_no": 3, "file_name": "Apex_MSA_v3.pdf", "status": "APPROVED"},
    "versions": [{"id": 12, "version_no": 3, "status": "APPROVED"}, {"id": 11, "version_no": 2, "status": "ARCHIVED"},
                 {"id": 10, "version_no": 1, "status": "ARCHIVED"}],
    "open_renewal": None,
}
pages.append(page(10, '04 / API DESIGN', 'Request and response structure (1/4)',
    'Sign-in, dashboard and contract reads, as Rahul Verma (Procurement, covering ITOPS and FAC). Example data is synthetic.',
    cols([
        ex('Sign in', 'POST', '/auth/login', {"email": "rahul.verma@northstar.test", "password": "••••••••"},
           {"access_token": "eyJhbGciOi...", "token_type": "bearer", "expires_in": 3600,
            "user": {"id": 3, "full_name": "Rahul Verma", "role": "PROCUREMENT", "department": "PROC"}},
           note='The JWT carries only <code>sub</code> (user id) and <code>exp</code>. Role, department and grants are re-read on every request.'),
        ex('Due renewals list (first of 2 items shown)', 'GET', '/contracts?due_within=30&include_overdue=true', None, contract_list,
           note='Rahul gets CLM-101 (ITOPS) and CLM-102 (FAC) through his department grants. CLM-103 (LOG) and the restricted CLM-104 are never listed.'),
    ], [
        ex('Dashboard tiles', 'GET', '/dashboard/summary?window_days=30', None,
           {"as_of": "2026-11-28", "window_days": 30, "due_within_window": 1, "awaiting_decision": 1, "overdue_notice": 1},
           note="Counts cover only <code>visible_contract_ids(Rahul)</code>, so two users see different numbers."),
        ex('Contract detail', 'GET', '/contracts/1', None, contract_detail),
        ex('Approved document', 'GET', '/documents/12/content', None,
           'Content-Type: application/pdf\nContent-Disposition: inline;\n  filename="Apex_MSA_v3.pdf"\n\n<binary PDF stream>',
           note="Out of scope returns 404 and writes an ACCESS_DENIED audit event."),
    ]), tag='UPD'))

# ================================================================ Page 11: req/resp 2/4
renewal_draft = {"id": 7, "request_code": "REN-001", "contract_id": 1, "cycle_key": "2027", "status": "DRAFT",
                 "current_revision": 1, "row_version": 1,
                 "revision": {"revision_no": 1, "contract_version_id": 12, "proposed_start": "2027-01-15",
                              "proposed_end": "2028-01-14", "proposed_value": 120000.00, "currency": "USD",
                              "reason": "Continue managed IT support.", "submitted_at": None}}
pages.append(page(11, '04 / API DESIGN', 'Request and response structure (2/4)',
    'Creating, editing and submitting a renewal, as Rahul. Stale writes get 409 via <code>expected_row_version</code>.',
    cols([
        ex('Create draft', 'POST', '/renewals',
           {"contract_id": 1, "proposed_start": "2027-01-15", "proposed_end": "2028-01-14", "proposed_value": 120000.00,
            "currency": "USD", "reason": "Continue managed IT support."},
           renewal_draft, status='201 Created',
           note='Allowed: Rahul is PROCUREMENT and CLM-101 is in his scope.'),
        ex('Error: duplicate open request', 'POST', '/renewals', None,
           {"detail": {"code": "DUPLICATE_OPEN_REQUEST", "message": "CLM-101 already has an open renewal.",
                       "existing_request_id": 7}}, status='409 Conflict'),
        ex('Error: validation', 'POST', '/renewals/7/submit', None,
           {"detail": {"code": "VALIDATION_ERROR",
                       "errors": {"proposed_end": "Must be after start.", "reason": "Required."}}},
           status='422 Unprocessable Entity'),
    ], [
        ex('Update draft (all proposal fields sent)', 'PUT', '/renewals/7',
           {"expected_row_version": 1, "proposed_start": "2027-01-15", "proposed_end": "2028-01-14",
            "proposed_value": 115000.00, "currency": "USD", "reason": "Continue managed IT support."},
           {"id": 7, "status": "DRAFT", "row_version": 2, "proposed_value": 115000.00},
           note='<b>DELETE /renewals/7</b> → 204 No Content, only while DRAFT and never submitted.'),
        ex('Submit for review', 'POST', '/renewals/7/submit', {"expected_row_version": 2},
           {"id": 7, "request_code": "REN-001", "status": "IN_REVIEW", "current_revision": 1, "row_version": 3,
            "tasks": [{"stage": "FINANCE", "assignee": "Priya Nair"},
                      {"stage": "LEGAL", "assignee": "Sanjay Mehta"}]},
           note='Assignees have CLM-101 in scope and are never the requester.'),
        ex('Error: nobody can review this department', 'POST', '/renewals/9/submit', None,
           {"detail": {"code": "NO_ELIGIBLE_REVIEWER",
                       "message": "No FINANCE reviewer covers LOG."}},
           status='409 Conflict', note='Nothing is saved. Admin grants a reviewer LOG scope; resubmit.'),
    ]), tag='UPD'))

# ================================================================ Page 12: req/resp 3/4
pages.append(page(12, '04 / API DESIGN', 'Request and response structure (3/4)',
    'Reviewer queue, decisions and the audit timeline.',
    cols([
        ex('My review queue (as Priya Nair)', 'GET', '/reviews/my?status=PENDING', None,
           [{"task_id": 31, "stage": "FINANCE", "status": "PENDING", "request_id": 7, "request_code": "REN-001",
             "contract_code": "CLM-101", "department": "ITOPS", "supplier_name": "Apex IT Services", "revision_no": 1,
             "contract_version": 3, "proposed_start": "2027-01-15", "proposed_end": "2028-01-14", "row_version": 3}]),
        ex('Record a decision', 'POST', '/reviews/31/decision',
           {"action": "APPROVE", "remarks": "Within budget.", "expected_revision": 1, "expected_row_version": 3,
            "idempotency_key": "5f1c2a9e-0b7d-4c1e-9a55"},
           {"task_id": 31, "task_status": "APPROVED", "request_status": "PENDING_DECISION", "row_version": 4,
            "next_task": {"id": 33, "stage": "FINAL", "assignee": "Anita Desai"}},
           note='<code>action</code> ∈ APPROVE, RETURN, REJECT; RETURN and REJECT need <code>remarks</code>. '
                'The same <code>idempotency_key</code> returns the original result. Here Finance approves after Legal, which opens the FINAL task.'),
        ex('Error: reviewer lost access', 'POST', '/reviews/31/decision', None,
           {"detail": {"code": "SCOPE_REVOKED",
                       "message": "You no longer have access to CLM-101."}},
           status='403 Forbidden'),
    ], [
        ex('Audit timeline', 'GET', '/renewals/7/history', None,
           {"request_code": "REN-001", "status": "APPROVED", "events": [
               {"at": "2026-11-28T10:00:00Z", "actor": "Rahul Verma", "action": "SUBMITTED", "revision_no": 1, "new_status": "IN_REVIEW"},
               {"at": "2026-11-28T10:20:00Z", "actor": "Sanjay Mehta", "action": "LEGAL_APPROVED", "revision_no": 1, "new_status": "IN_REVIEW"},
               {"at": "2026-11-28T10:35:00Z", "actor": "Priya Nair", "action": "FINANCE_APPROVED", "revision_no": 1, "new_status": "PENDING_DECISION"},
               {"at": "2026-11-28T11:00:00Z", "actor": "Anita Desai", "action": "FINAL_APPROVED", "revision_no": 1, "new_status": "APPROVED"}]},
           note='Read from <code>audit_events</code>, which is append-only.'),
        ex('Error: stale screen', 'POST', '/reviews/31/decision', None,
           {"detail": {"code": "STALE_VERSION", "message": "Request changed since you opened it.",
                       "current_row_version": 5, "current_status": "RETURNED"}}, status='409 Conflict'),
    ]), tag='UPD'))

# ================================================================ Page 13: req/resp 4/4 access
pages.append(page(13, '04 / API DESIGN', 'Request and response structure (4/4)',
    'Department scope, access administration and denied requests.',
    cols([
        ex('Who am I (as Rahul Verma)', 'GET', '/auth/me', None,
           {"id": 3, "full_name": "Rahul Verma", "role": "PROCUREMENT",
            "department": {"code": "PROC", "name": "Procurement"},
            "scope": {"departments": ["ITOPS", "FAC"], "contracts": [], "visible_contract_count": 2}}),
        ex('Grant contract scope (as Farah Khan, ADMIN)', 'POST', '/admin/access-grants',
           {"user_id": 3, "contract_id": 4, "reason": "Procurement lead for the Vertex licence renewal",
            "expires_at": "2027-03-31T23:59:59Z"},
           {"id": 21, "user": "Rahul Verma", "scope_type": "CONTRACT", "contract_code": "CLM-104",
            "granted_by": "Farah Khan", "granted_at": "2026-11-28T09:00:00Z",
            "expires_at": "2027-03-31T23:59:59Z", "revoked_at": None},
           status='201 Created',
           note='Send exactly one of <code>department_id</code> or <code>contract_id</code>. Writes GRANT_CREATED. '
                '<b>DELETE /admin/access-grants/21</b> → 204; sets <code>revoked_at</code> and applies on the next request.'),
        ex('Error: self-grant', 'POST', '/admin/access-grants', None,
           {"detail": {"code": "SELF_GRANT", "message": "You cannot grant access to yourself."}},
           status='403 Forbidden'),
    ], [
        ex('Effective access with reasons', 'GET', '/admin/users/2/access', None,
           {"user": "Kavya Rao", "role": "BUSINESS_OWNER", "department": "ITOPS",
            "visible": [{"contract_code": "CLM-101", "via": ["HOME_DEPARTMENT", "OWNER"]}],
            "grants": []},
           note='Lets an admin, or a test, explain exactly why a user sees a contract.'),
        ex('Denied: another department (as Kavya)', 'GET', '/contracts/3', None,
           {"detail": {"code": "NOT_FOUND", "message": "Contract not found."}}, status='404 Not Found',
           note='CLM-103 belongs to Logistics. The response is the same as for an id that doesn\'t exist.'),
        ex('Denied: in scope, wrong role (as Kavya)', 'POST', '/renewals', {"contract_id": 1, "...": "..."},
           {"detail": {"code": "ROLE_NOT_ALLOWED", "message": "Your role cannot create renewal requests."}},
           status='403 Forbidden'),
        ex('Denied: restricted, despite ITOPS grant (as Rahul)', 'GET', '/contracts/4', None,
           {"detail": {"code": "NOT_FOUND", "message": "Contract not found."}}, status='404 Not Found'),
    ]), tag='NEW'))

# ================================================================ Page 14: access tests
test_rows = [
    ['A1', 'Kavya (BUSINESS_OWNER, ITOPS)', '<code>GET /contracts?due_within=365</code>', 'Only CLM-101'],
    ['A2', 'Kavya', '<code>GET /contracts/3</code> (LOG)', '404 NOT_FOUND'],
    ['A3', 'Kavya', '<code>GET /documents/{v}/content</code> for CLM-103', '404, plus an ACCESS_DENIED audit row'],
    ['A4', 'Kavya', '<code>POST /renewals</code> for CLM-101', '403 ROLE_NOT_ALLOWED'],
    ['A5', 'Rahul (PROCUREMENT, grants ITOPS + FAC)', '<code>GET /contracts/4</code> (ITOPS, RESTRICTED)', '404. A department grant does not open RESTRICTED'],
    ['A6', 'Arjun (owner of CLM-104)', '<code>GET /contracts/4</code>', '200 (R4 owner)'],
    ['A7', 'Rahul', '<code>POST /renewals</code> for CLM-103 (LOG)', '404, no row written'],
    ['A8', 'Admin revokes Rahul\'s FAC grant', 'Rahul reuses his old JWT on <code>GET /contracts/2</code>', '404 on the next request'],
    ['A9', 'Admin moves Arjun ITOPS → FAC', 'Arjun <code>GET /contracts/1</code>, <code>/2</code>, <code>/4</code>', '404, 200, 200. He keeps CLM-104 only as its owner, '
     'and the move flags CLM-104 for a new owner'],
    ['A10', 'Grant with <code>expires_at</code> in the past', 'The user lists contracts', 'Expired grant ignored'],
    ['A11', 'Farah (ADMIN)', '<code>GET /contracts/1</code>; <code>POST /admin/access-grants</code> to self', '404; 403 SELF_GRANT'],
    ['A12', 'No FINANCE user covers LOG', '<code>POST /renewals/{id}/submit</code> for a LOG contract', '409 NO_ELIGIBLE_REVIEWER, nothing saved'],
    ['A13', 'Priya after her ITOPS grant is revoked', '<code>POST /reviews/31/decision</code>', '403 SCOPE_REVOKED, task unchanged'],
    ['A14', 'Deactivated user', 'Any call with a valid JWT', '401'],
]
pages.append(page(14, '05 / VERIFICATION', 'Access control acceptance tests',
    'Positive and negative API tests that prove the brief\'s check: <i>blocks restricted access, including RAG and MCP</i>.',
    table(['#', 'Actor / setup', 'Call', 'Expected'], test_rows, ['6%', '30%', '36%', '28%']) +
    """<div class="note"><b>How to run:</b> pytest against the seeded database, one test per row, signing in as each seeded user.
Each negative test also asserts that no renewal, task or grant row was written. When RAG and MCP are added, the same cases are repeated through
those routes: for example, asking the assistant about CLM-103 as Kavya must return no chunks and no citation.</div>
<div class="note"><b>Seed users (all synthetic):</b> Farah Khan (ADMIN, SYSADM) · Kavya Rao, Arjun Shah (BUSINESS_OWNER, ITOPS) ·
Leela Thomas (BUSINESS_OWNER, FAC) · Vikram Joshi (BUSINESS_OWNER, LOG) · Rahul Verma (PROCUREMENT, PROC) · Priya Nair (FINANCE, FIN) ·
Sanjay Mehta (LEGAL, LEG) · Anita Desai (APPROVER, EXEC). Finance, Legal and Approver users hold ITOPS, FAC and LOG grants.
Priya, Sanjay and Anita also hold CLM-104 contract grants.</div>""",
    tag='NEW'))

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>Northstar Renewal MVP - Design Artifacts V1</title>'
            f'<style>{CSS}</style></head><body>{"".join(pages)}</body></html>')
print('wrote', OUT, len(pages), 'pages')
