# Builds a MOCK version of the iRacing tracker spreadsheet so you can see the layout.
# The real tracker program will fill the same tabs with your actual laps.
import random
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.chart.legend import Legend
from openpyxl.comments import Comment
from openpyxl.formatting.rule import FormulaRule, ColorScaleRule

random.seed(7)
FONT = "Arial"

def fill(hex_):
    return PatternFill("solid", fgColor=hex_)

# ---- colors ----
NAVY = "0B1F3A"
SHEET_COLOR = {"Dashboard": NAVY, "Laps": "0F766E", "Sessions": "4338CA", "Races": "B91C1C", "Records": "7E22CE"}
CAT = {  # category: (header color, light fill, text color)
    "Sports Car": ("1D4ED8", "DBEAFE", "1E3A8A"),
    "Formula": ("DC2626", "FEE2E2", "991B1B"),
}
LICENSE = {"R": ("FCA5A5", "7F1D1D"), "D": ("FDBA74", "7C2D12"), "C": ("FDE047", "713F12"),
           "B": ("86EFAC", "14532D"), "A": ("93C5FD", "1E3A8A")}
PURPLE, GREEN, YELLOW, GOLD, BAND = fill("E9D5FF"), fill("BBF7D0"), fill("FEF08A"), fill("FCD34D"), fill("F5F7FB")
THIN = Side(style="thin", color="D0D5DD")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
LAPTIME = "m:ss.000"
GAP = '+0.000;-0.000;0.000'
FIRST, LAST = 5, 2000  # data rows used in formulas (room to grow)

def f(**kw):
    return Font(name=FONT, **kw)

# ---------------- mock sessions ----------------
import math
CAT7, CLIO, VEE, GT3 = "Caterham Academy", "Renault Clio Cup", "Formula Vee", "Porsche 911 GT3 Cup (992)"
LRP, SPA, SUM, WGB = "Lime Rock Park - Full", "Spa-Francorchamps - Grand Prix", "Summit Point Raceway - Main", "Watkins Glen - Boot"
SPLITS = {LRP: [0.36, 0.33, 0.31], SPA: [0.29, 0.42, 0.29], SUM: [0.33, 0.35, 0.32], WGB: [0.30, 0.36, 0.34]}
MX5 = "Global Mazda MX-5 Cup"
CATEGORY = {CAT7: "Sports Car", CLIO: "Sports Car", GT3: "Sports Car", MX5: "Sports Car", VEE: "Formula"}
SHORT = {CAT7: "Caterham", CLIO: "Clio Cup", VEE: "Formula Vee", GT3: "911 GT3 Cup", MX5: "MX-5 Cup",
         LRP: "Lime Rock", SPA: "Spa", SUM: "Summit Point", WGB: "Watkins Glen Boot"}
sessions = [  # id, date, type, car, track, laps, starting pace (s), seconds gained over the session
    (1, date(2026, 11, 3), "Test Drive", CAT7, LRP, 50, 62.4, 1.6),
    (2, date(2026, 11, 5), "Test Drive", CLIO, SPA, 25, 174.8, 3.2),
    (3, date(2026, 11, 7), "Official Qualify", VEE, SUM, 3, 88.4, 0.2),
    (4, date(2026, 11, 7), "Official Race", VEE, SUM, 16, 88.6, 0.7),
    (5, date(2026, 11, 9), "Time Attack", GT3, WGB, 8, 114.6, 1.4),
    (6, date(2026, 11, 10), "Test Drive", MX5, LRP, 15, 60.1, 1.0),
]

laps = []
for sid, d, typ, car, trk, n, base, gain in sessions:
    scale = base / 97.0
    for lap in range(1, n + 1):
        t = base - gain * (1 - math.exp(-lap / max(n / 3, 1))) + random.gauss(0, 0.25 * scale)
        if random.random() < 0.12:
            t += random.uniform(0.8, 2.0) * scale  # small mistake
        if typ == "Official Race" and lap == 1:
            t += 3.2 * scale  # standing start
        valid, reason = "Valid", ""
        if random.random() < 0.12 and lap > 1:
            valid, reason = "Invalid", random.choice(["Off track", "Cut track limits", "Contact"])
        secs = [round(t * p + random.gauss(0, 0.08 * scale), 3) for p in SPLITS[trk]]
        laps.append(dict(sid=sid, date=d, typ=typ, car=car, trk=trk, lap=lap,
                         s=secs, time=round(sum(secs), 3), valid=valid, reason=reason, note=""))

# Notes: session best (green) or new all-time record (purple)
records, record_date, session_best = {}, {}, {}
for sid, d, typ, car, trk, *_ in sessions:
    sl = [l for l in laps if l["sid"] == sid and l["valid"] == "Valid"]
    best = min(sl, key=lambda l: l["time"])
    session_best[sid] = best["time"]
    key = (car, trk)
    if key not in records or best["time"] < records[key]:
        best["note"] = "★ NEW RECORD" if key in records else "★ First record"
        records[key], record_date[key] = best["time"], d
    else:
        best["note"] = "Session best"

wb = Workbook()

def title(ws, text, sub):
    color = SHEET_COLOR[ws.title]
    ws["A1"] = text
    ws["A1"].font = f(bold=True, size=16, color=color)
    ws["A2"] = sub
    ws["A2"].font = f(italic=True, size=10, color="5F6B7A")
    ws.sheet_properties.tabColor = color
    ws.sheet_view.showGridLines = False

def header(ws, row, names, widths):
    for i, (n, w) in enumerate(zip(names, widths), start=1):
        c = ws.cell(row=row, column=i, value=n)
        c.font = f(bold=True, color="FFFFFF")
        c.fill = fill(SHEET_COLOR[ws.title])
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BOX
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[row].height = 32
    ws.freeze_panes = ws.cell(row=row + 1, column=1)
    ws.auto_filter.ref = f"A{row}:{ws.cell(row=row, column=len(names)).column_letter}{row}"

def write_row(ws, r, values, fmts, left_cols=(), band=True):
    for ci, (v, fm) in enumerate(zip(values, fmts), start=1):
        c = ws.cell(row=r, column=ci, value=v)
        c.font = f(size=10)
        c.border = BOX
        if fm:
            c.number_format = fm
        c.alignment = Alignment(horizontal="left" if ci in left_cols else "center")
        if band and (r - FIRST) % 2 == 1:
            c.fill = BAND

def color_category(c):
    _, light, text = CAT[c.value]
    c.fill = fill(light)
    c.font = f(size=10, bold=True, color=text)

def color_license(c):
    if c.value in LICENSE:
        bg, text = LICENSE[c.value]
        c.fill = fill(bg)
        c.font = f(size=10, bold=True, color=text)

def plus_minus(ws, rng, first_cell):
    """Green for positive, red for negative (ignores text like 'pending')."""
    ws.conditional_formatting.add(rng, FormulaRule(
        formula=[f"AND(ISNUMBER({first_cell}),{first_cell}>0)"], font=Font(color="15803D", bold=True), fill=fill("DCFCE7")))
    ws.conditional_formatting.add(rng, FormulaRule(
        formula=[f"AND(ISNUMBER({first_cell}),{first_cell}<0)"], font=Font(color="B91C1C", bold=True), fill=fill("FEE2E2")))

def bar_chart(sheet, anchor, title_, cat_ref, data_ref, colors, width=12, stacked=False, yfmt=None, ymin=None, ymax=None):
    bc = BarChart()
    bc.type = "col"
    bc.title = title_
    bc.height, bc.width = 7.5, width
    bc.add_data(data_ref, titles_from_data=True)
    bc.set_categories(cat_ref)
    bc.visible_cells_only = False
    if stacked:
        bc.grouping, bc.overlap = "stacked", 100
    for s, c in zip(bc.series, colors):
        s.graphicalProperties.solidFill = c
        s.graphicalProperties.line.solidFill = c
    if len(bc.series) > 1:
        bc.legend = Legend()
        bc.legend.position = "b"
        bc.legend.overlay = False
    else:
        bc.legend = None
    if yfmt:
        bc.y_axis.number_format = yfmt
    if ymin is not None:
        bc.y_axis.scaling.min = ymin
    if ymax is not None:
        bc.y_axis.scaling.max = ymax
    bc.y_axis.delete = False
    bc.x_axis.delete = False
    sheet.add_chart(bc, anchor)
    return bc

dash = wb.active
dash.title = "Dashboard"

# ---------------- Laps ----------------
ws = wb.create_sheet("Laps")
title(ws, "Every Lap", "Purple = new all-time record for that car + track   |   Green = best lap of the session   |   Gray = invalid lap (kept, never counts as a record)   |   Gap column: green = close to your best, red = far off")
cols = ["Session #", "Date", "Category", "Session Type", "Car", "Track", "Lap", "Lap Time",
        "Sector 1", "Sector 2", "Sector 3", "Valid?", "Why Invalid", "Gap to Your Best (s)", "Note"]
header(ws, 4, cols, [9, 12, 12, 17, 22, 21, 6, 11, 10, 10, 10, 9, 15, 12, 15])
r = FIRST
for l in laps:
    vals = [l["sid"], l["date"], CATEGORY[l["car"]], l["typ"], l["car"], l["trk"], l["lap"], l["time"] / 86400,
            *l["s"], l["valid"], l["reason"],
            f'=(H{r}-_xlfn.MINIFS($H${FIRST}:$H${LAST},$E${FIRST}:$E${LAST},E{r},'
            f'$F${FIRST}:$F${LAST},F{r},$L${FIRST}:$L${LAST},"Valid"))*86400', l["note"]]
    fmts = [None, "mmm d, yyyy", None, None, None, None, None, LAPTIME, "0.000", "0.000", "0.000", None, None, GAP, None]
    write_row(ws, r, vals, fmts, left_cols=(4, 5, 6))
    l["row"] = r
    rowfill = PURPLE if "record" in l["note"].lower() else GREEN if l["note"] == "Session best" else None
    for ci in range(1, len(cols) + 1):
        c = ws.cell(row=r, column=ci)
        if rowfill:
            c.fill = rowfill
            c.font = f(size=10, bold=True)
        if l["valid"] == "Invalid":
            c.font = f(size=10, italic=True, color="9AA0A6")
    color_category(ws.cell(row=r, column=3))
    v = ws.cell(row=r, column=12)
    v.font = f(size=10, bold=True, color="15803D" if l["valid"] == "Valid" else "B91C1C")
    r += 1
lap_rows = f"N{FIRST}:N{r - 1}"
ws.conditional_formatting.add(lap_rows, ColorScaleRule(start_type="num", start_value=0, start_color="86EFAC",
                                                       mid_type="num", mid_value=1, mid_color="FEF08A",
                                                       end_type="num", end_value=3, end_color="FCA5A5"))
L = lambda col: f"Laps!${col}${FIRST}:${col}${LAST}"

# ---------------- Sessions ----------------
ws = wb.create_sheet("Sessions")
title(ws, "Session Summary", "How each session went and where the time is hiding. 'Possible Gain' = best lap minus your best sectors added together. Consistency: green = steady, red = up and down.")
cols = ["Session #", "Date", "Category", "Session Type", "Car", "Track", "Laps", "Valid Laps", "Best Lap",
        "Theoretical Best", "Possible Gain (s)", "Average Lap", "Consistency (± s)",
        "S1 Avg Loss (s)", "S2 Avg Loss (s)", "S3 Avg Loss (s)", "Focus On", "Your iRating", "Your License", "Your SR"]
header(ws, 4, cols, [9, 12, 12, 17, 22, 21, 7, 8, 11, 12, 11, 11, 12, 10, 10, 10, 11, 9, 8, 8])
ws["R4"].comment = Comment("Your rating for this category at the end of the session. Test drives, time attack, practice and "
                           "qualifying use what iRacing reports when the session starts; races use the result from the Races tab.", "Tracker")
START_RATING = {"Sports Car": (636, "D", 2.71), "Formula": (1250, "R", 2.62)}  # mock: what iRacing reports at session start
for i, (sid, d, typ, car, trk, *_) in enumerate(sessions):
    r = FIRST + i
    ir0, lic0, sr0 = START_RATING[CATEGORY[car]]
    m = f'{L("A")},$A{r},{L("L")},"Valid"'
    row = [sid, d, CATEGORY[car], typ, car, trk,
           f'=COUNTIFS({L("A")},$A{r})',
           f'=COUNTIFS({m})',
           f'=_xlfn.MINIFS({L("H")},{m})',
           f'=(_xlfn.MINIFS({L("I")},{m})+_xlfn.MINIFS({L("J")},{m})+_xlfn.MINIFS({L("K")},{m}))/86400',
           f'=ROUND((I{r}-J{r})*86400,3)',
           f'=AVERAGEIFS({L("H")},{m})',
           f'=SQRT(SUMPRODUCT(({L("A")}=$A{r})*({L("L")}="Valid")*(({L("H")}-L{r})*86400)^2)/(H{r}-1))',
           f'=AVERAGEIFS({L("I")},{m})-_xlfn.MINIFS({L("I")},{m})',
           f'=AVERAGEIFS({L("J")},{m})-_xlfn.MINIFS({L("J")},{m})',
           f'=AVERAGEIFS({L("K")},{m})-_xlfn.MINIFS({L("K")},{m})',
           f'=INDEX({{"Sector 1","Sector 2","Sector 3"}},MATCH(MAX(N{r}:P{r}),N{r}:P{r},0))']
    if typ == "Official Race":  # take the post-race numbers from the Races tab (fall back to start values)
        def after(col, start):
            look = f"INDEX(Races!${col}${FIRST}:${col}$500,MATCH($A{r},Races!$B${FIRST}:$B$500,0))"
            start = f'"{start}"' if isinstance(start, str) else start
            return f'=IFERROR(IF({look}="",{start},{look}),{start})'
        row += [after("M", ir0), after("P", lic0), after("R", sr0)]
    else:
        row += [ir0, lic0, sr0]
    fmts = [None, "mmm d, yyyy", None, None, None, None, "0", "0", LAPTIME, LAPTIME, GAP, LAPTIME,
            "0.000", "0.000", "0.000", "0.000", None, "#,##0", None, "0.00"]
    write_row(ws, r, row, fmts, left_cols=(4, 5, 6))
    color_category(ws.cell(row=r, column=3))
    ws.conditional_formatting.add(f"S{r}", FormulaRule(formula=[f'S{r}="R"'], fill=fill(LICENSE["R"][0]), font=Font(bold=True, color=LICENSE["R"][1])))
    for k, (bg, tx) in LICENSE.items():
        if k != "R":
            ws.conditional_formatting.add(f"S{r}", FormulaRule(formula=[f'S{r}="{k}"'], fill=fill(bg), font=Font(bold=True, color=tx)))
    ws.cell(row=r, column=9).font = f(size=10, bold=True)
    q = ws.cell(row=r, column=17)
    q.font = f(size=10, bold=True, color="FFFFFF")
    q.fill = fill("EA580C")
end = FIRST + len(sessions) - 1
ws.conditional_formatting.add(f"M{FIRST}:M{end}", ColorScaleRule(start_type="min", start_color="86EFAC",
                              mid_type="percentile", mid_value=50, mid_color="FEF08A", end_type="max", end_color="FCA5A5"))
ws.conditional_formatting.add(f"N{FIRST}:P{end}", ColorScaleRule(start_type="min", start_color="FFFFFF",
                              end_type="max", end_color="FDBA74"))
ws.cell(row=end + 2, column=1, value="Avg Loss = how much slower your average sector is than your best one. "
        "The darkest orange (and the 'Focus On' column) is where practice pays off most.").font = f(italic=True, size=9, color="5F6B7A")

# ---------------- Races ----------------
ws = wb.create_sheet("Races")
title(ws, "Official Races", "Yellow = iRating is an estimate (switches to the real number at your next session). SR 'pending' fills in the same way. Gold = you set the race's fastest lap. Top 3 finishes get medal colors.")
cols = ["Date", "Session #", "Category", "Series", "Car", "Track", "Strength of Field", "Qualified", "Finished",
        "Places Gained", "Incidents", "iRating Before", "iRating After", "iRating Change", "iRating Is",
        "License", "SR Before", "SR After", "SR Change", "Your Best Lap", "Race Fastest Lap",
        "Fastest Lap By", "Their License", "Their SR", "Their iRating", "Your Gap to Fastest (s)"]
header(ws, 4, cols, [12, 9, 12, 26, 21, 21, 10, 9, 9, 9, 9, 9, 9, 9, 10, 8, 8, 8, 8, 11, 11, 15, 8, 8, 9, 12])
races = [  # session, series, SoF, Q, F, inc, iR before, iR after, status, license, SR before, SR after,
           # fastest lap (None = you), by, their license, their SR, their iR
    (4, "Rookie Formula Vee", 1214, 11, 7, 2, 1250, 1281, "Actual", "R", 2.62, 2.74, 87.104, "D. Ferreira", "D", 3.31, 1588),
]
smap = {s[0]: s for s in sessions}
race_rows = {}
for i, (sid, series, sof, q, fin, inc, ib, ia, st, lic, sb, sa, fl, by, tlic, tsr, tir) in enumerate(races):
    r = FIRST + i
    s = smap[sid]
    race_rows[sid] = r
    row = [s[1], sid, CATEGORY[s[3]], series, s[3], s[4], sof, q, fin, f"=H{r}-I{r}", inc, ib, ia, f"=M{r}-L{r}", st,
           lic, sb, sa, f'=IF(R{r}="","pending",R{r}-Q{r})',
           f'=_xlfn.MINIFS({L("H")},{L("A")},B{r},{L("L")},"Valid")',
           f"=T{r}" if fl is None else fl / 86400, by, tlic, tsr, tir, f"=(T{r}-U{r})*86400"]
    fmts = ["mmm d, yyyy", "0", None, None, None, None, "#,##0", "0", "0", '+0;-0;0', "0", "0", "0", '+0;-0;0',
            None, None, "0.00", "0.00", '+0.00;-0.00;0.00', LAPTIME, LAPTIME, None, None, "0.00", "#,##0", GAP]
    write_row(ws, r, row, fmts, left_cols=(4, 5, 6, 22))
    color_category(ws.cell(row=r, column=3))
    color_license(ws.cell(row=r, column=16))
    color_license(ws.cell(row=r, column=23))
    if st == "Estimated":
        for ci in (13, 14, 15):
            ws.cell(row=r, column=ci).fill = YELLOW
    if fl is None:
        for ci in (21, 22, 26):
            ws.cell(row=r, column=ci).fill = GOLD
            ws.cell(row=r, column=ci).font = f(size=10, bold=True)
end = FIRST + len(races) - 1
plus_minus(ws, f"J{FIRST}:J{end}", f"J{FIRST}")
plus_minus(ws, f"N{FIRST}:N{end}", f"N{FIRST}")
plus_minus(ws, f"S{FIRST}:S{end}", f"S{FIRST}")
for pos, color in ((1, "FCD34D"), (2, "E5E7EB"), (3, "F5C08B")):
    ws.conditional_formatting.add(f"I{FIRST}:I{end}", FormulaRule(formula=[f"I{FIRST}={pos}"], fill=fill(color), font=Font(bold=True)))
ws.conditional_formatting.add(f"K{FIRST}:K{end}", FormulaRule(formula=[f"K{FIRST}=0"], fill=fill("DCFCE7"), font=Font(color="15803D", bold=True)))
ws.conditional_formatting.add(f"K{FIRST}:K{end}", FormulaRule(formula=[f"K{FIRST}>=4"], fill=fill("FEE2E2"), font=Font(color="B91C1C", bold=True)))
ws["G4"].comment = Comment("Average of every driver's iRating, calculated the same way iRacing does.", "Tracker")
ws["W4"].comment = Comment("License, SR and iRating of whoever set the race's fastest lap, as they were at the start of the race.", "Tracker")

# ---------------- Records ----------------
ws = wb.create_sheet("Records")
title(ws, "Personal Records (car + track)", "Only valid laps count. 'Improvement' = how much faster you are now than your best on your first day there.")
cols = ["Category", "Car", "Track", "Best Lap", "Date Set", "Theoretical Best", "Laps Driven", "First Day Best", "Improvement (s)"]
header(ws, 4, cols, [12, 22, 21, 11, 12, 12, 10, 12, 13])
for i, key in enumerate(records):
    r = FIRST + i
    m = f'{L("E")},$B{r},{L("F")},$C{r},{L("L")},"Valid"'
    row = [CATEGORY[key[0]], key[0], key[1], f"=_xlfn.MINIFS({L('H')},{m})", record_date[key],
           f"=(_xlfn.MINIFS({L('I')},{m})+_xlfn.MINIFS({L('J')},{m})+_xlfn.MINIFS({L('K')},{m}))/86400",
           f'=COUNTIFS({L("E")},$B{r},{L("F")},$C{r})',
           f'=_xlfn.MINIFS({L("H")},{m},{L("B")},_xlfn.MINIFS({L("B")},{L("E")},$B{r},{L("F")},$C{r}))',
           f"=(H{r}-D{r})*86400"]
    fmts = [None, None, None, LAPTIME, "mmm d, yyyy", LAPTIME, "0", LAPTIME, '+0.000;-0.000;0.000']
    write_row(ws, r, row, fmts, left_cols=(2, 3))
    color_category(ws.cell(row=r, column=1))
    ws.cell(row=r, column=4).fill = PURPLE
    ws.cell(row=r, column=4).font = f(size=11, bold=True, color="6B21A8")
end = FIRST + len(records) - 1
plus_minus(ws, f"I{FIRST}:I{end}", f"I{FIRST}")

# ---------------- Dashboard ----------------
ws = dash
ws.sheet_properties.tabColor = NAVY
ws.sheet_view.showGridLines = False
ws["A1"] = "iRacing Tracker"
ws["A1"].font = f(bold=True, size=20, color=NAVY)
ws["A2"] = "MOCK DATA — example only, to preview the layout."
ws["A2"].font = f(italic=True, size=10, color="B91C1C")
for i in range(1, 13):
    ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = 12.5

RC = lambda col: f"Races!${col}${FIRST}:${col}$500"
def last_for(cat, col):
    return f'=IFERROR(LOOKUP(2,1/(({RC("C")}="{cat}")*({RC(col)}<>"")),{RC(col)}),"—")'

SC = lambda col: f"Sessions!${col}${FIRST}:${col}$500"
def latest(cat, col):  # most recent session in this category (any session type)
    return f'=IFERROR(LOOKUP(2,1/(({SC("C")}="{cat}")*({SC(col)}<>"")),{SC(col)}),"—")'

def tile_band(row, label, dark, light, tiles):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=12)
    b = ws.cell(row=row, column=1, value=label)
    b.font = f(bold=True, size=11, color="FFFFFF")
    b.fill = fill(dark)
    b.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[row].height = 20
    for i, (name, formula, fm) in enumerate(tiles):
        col = 1 + i * 2
        for rr in (row + 1, row + 2):
            ws.merge_cells(start_row=rr, start_column=col, end_row=rr, end_column=col + 1)
            for cc in (col, col + 1):
                ws.cell(row=rr, column=cc).fill = fill(light)
        a = ws.cell(row=row + 1, column=col, value=name)
        a.font = f(size=10, color=dark, bold=True)
        a.alignment = Alignment(horizontal="center")
        v = ws.cell(row=row + 2, column=col, value=formula)
        v.font = f(size=22, bold=True, color=NAVY)
        v.number_format = fm
        v.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[row + 2].height = 36

for row, cat in ((4, "Sports Car"), (8, "Formula")):
    dark, light, _ = CAT[cat]
    tile_band(row, cat.upper(), dark, light, [
        ("iRating", latest(cat, "R"), "#,##0"),
        ("Safety Rating", latest(cat, "T"), "0.00"),
        ("License", latest(cat, "S"), "@"),
        ("Official Races", f'=COUNTIFS({RC("C")},"{cat}")', "0"),
        ("Avg Finish", f'=IFERROR(AVERAGEIFS({RC("I")},{RC("C")},"{cat}"),"—")', "0.0"),
        ("Avg Incidents", f'=IFERROR(AVERAGEIFS({RC("K")},{RC("C")},"{cat}"),"—")', "0.0"),
    ])
tile_band(12, "PRACTICE", "0F766E", "CCFBF1", [
    ("Laps Logged", f"=COUNT({L('G')})", "0"),
    ("Valid Laps", f'=COUNTIF({L("L")},"Valid")/COUNT({L("G")})', "0%"),
    ("Records Set", f'=COUNTIF({L("O")},"★*")', "0"),
    ("Sessions", f"=COUNT(Sessions!$A${FIRST}:$A$500)", "0"),
    ("Test Drive / Time Attack", f'=COUNTIF(Sessions!$D${FIRST}:$D$500,"Test Drive")+COUNTIF(Sessions!$D${FIRST}:$D$500,"Time Attack")', "0"),
    ("Car + Track Combos", f"=COUNTA(Records!$B${FIRST}:$B$500)", "0"),
])

# helper tables for charts (below the charts)
H = 56
ws.cell(row=H, column=1, value="Chart data (fills in automatically)").font = f(bold=True, size=10, color="5F6B7A")
def helper(col, head, rows):
    ws.cell(row=H + 1, column=col, value=head[0])
    ws.cell(row=H + 1, column=col + 1, value=head[1])
    for j, (a, b, fm) in enumerate(rows):
        ws.cell(row=H + 2 + j, column=col, value=a).number_format = "mmm d"
        ws.cell(row=H + 2 + j, column=col + 1, value=b).number_format = fm
    for rr in range(H + 1, H + 2 + len(rows)):
        for cc in (col, col + 1):
            ws.cell(row=rr, column=cc).font = f(size=9, color="5F6B7A", bold=(rr == H + 1))
    return len(rows)

def race_hist(cat):
    return [(f"=Races!A{race_rows[r[0]]}", f"=Races!M{race_rows[r[0]]}", "0") for r in races if CATEGORY[smap[r[0]][3]] == cat]

def lap_hist(car):
    return [(f"{s[1]:%b %d} {s[2].replace('Official ', '')}", f"=Sessions!I{FIRST + i}", LAPTIME)
            for i, s in enumerate(sessions) if s[3] == car]

def add_chart(anchor, title_, col, n, color, ymin, ymax, yfmt=None):
    ch = LineChart()
    ch.title = title_
    ch.height, ch.width = 7.5, 13.2
    ch.add_data(Reference(ws, min_col=col + 1, min_row=H + 1, max_row=H + 1 + n), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=col, min_row=H + 2, max_row=H + 1 + n))
    ch.legend = None
    ch.y_axis.scaling.min, ch.y_axis.scaling.max = ymin, ymax
    if yfmt:
        ch.y_axis.number_format = yfmt
    s = ch.series[0]
    s.graphicalProperties.line.solidFill = color
    s.graphicalProperties.line.width = 28000
    s.smooth = False
    s.marker.symbol = "circle"
    s.marker.size = 7
    s.marker.graphicalProperties.solidFill = color
    s.marker.graphicalProperties.line.solidFill = color
    ch.y_axis.delete = False
    ch.x_axis.delete = False
    ws.add_chart(ch, anchor)

def lap_range(car):
    vals = [session_best[s[0]] for s in sessions if s[3] == car]
    return (int(min(vals)) - 1) / 86400, (int(max(vals)) + 2) / 86400

def ir_hist(cat):
    rows = []
    for r in races:
        if CATEGORY[smap[r[0]][3]] == cat:
            rr = race_rows[r[0]]
            if not rows:
                rows.append(("Start", f"=Races!L{rr}", "0"))
            rows.append((f"=Races!A{rr}", f"=Races!M{rr}", "0"))
    return rows

def session_laps(sid):  # valid laps only, lap number vs lap time
    return [(l["lap"], f"=Laps!H{l['row']}", LAPTIME) for l in laps if l["sid"] == sid and l["valid"] == "Valid"]

def session_range(sid):
    vals = [l["time"] for l in laps if l["sid"] == sid and l["valid"] == "Valid"]
    return (math.floor(min(vals)) - 1) / 86400, (math.ceil(max(vals)) + 1) / 86400

n1 = helper(1, ("Race", "Formula iRating"), ir_hist("Formula"))
add_chart("A20", "Formula iRating", 1, n1, CAT["Formula"][0], 1200, 1350)

def small(cell, value, fm=None, bold=False):
    c = ws[cell]
    c.value = value
    c.font = f(size=9, color="5F6B7A", bold=bold)
    if fm:
        c.number_format = fm

# laps driven per day, split by category (columns D:F)
days = sorted({l["date"] for l in laps})
small(f"D{H + 1}", "Day", bold=True); small(f"E{H + 1}", "Sports Car", bold=True); small(f"F{H + 1}", "Formula", bold=True)
for j, dd in enumerate(days):
    rr = H + 2 + j
    small(f"D{rr}", f"{dd:%b %d}")
    for col, cat in (("E", "Sports Car"), ("F", "Formula")):
        small(f"{col}{rr}", f'=COUNTIFS({L("B")},DATE({dd.year},{dd.month},{dd.day}),{L("C")},"{cat}")')
bar_chart(ws, "G20", "Laps driven per day", Reference(ws, min_col=4, min_row=H + 2, max_row=H + 1 + len(days)),
          Reference(ws, min_col=5, max_col=6, min_row=H + 1, max_row=H + 1 + len(days)),
          [CAT["Sports Car"][0], CAT["Formula"][0]], width=13.2, stacked=True)

# clean driving: valid lap % per session (columns H:I)
small(f"H{H + 1}", "Session", bold=True); small(f"I{H + 1}", "Valid laps", bold=True)
for i, s in enumerate(sessions):
    rr = H + 2 + i
    small(f"H{rr}", f"{s[1]:%b %d} {SHORT[s[3]]}")
    small(f"I{rr}", f"=Sessions!H{FIRST + i}/Sessions!G{FIRST + i}", "0%")
bar_chart(ws, "A37", "Clean driving: % of laps that were valid, per session",
          Reference(ws, min_col=8, min_row=H + 2, max_row=H + 1 + len(sessions)),
          Reference(ws, min_col=9, min_row=H + 1, max_row=H + 1 + len(sessions)), ["0F766E"],
          width=13.2, yfmt="0%", ymin=0, ymax=1)

# race pace: gap to the race's fastest lap (columns K:L)
small(f"K{H + 1}", "Race", bold=True); small(f"L{H + 1}", "Gap (s)", bold=True)
for j, rc in enumerate(races):
    rr = H + 2 + j
    small(f"K{rr}", f"{smap[rc[0]][1]:%b %d} {rc[1]}")
    small(f"L{rr}", f"=Races!Z{race_rows[rc[0]]}", "0.000")
bar_chart(ws, "G37", "Race pace: your gap to the fastest lap (s)",
          Reference(ws, min_col=11, min_row=H + 2, max_row=H + 1 + len(races)),
          Reference(ws, min_col=12, min_row=H + 1, max_row=H + 1 + len(races)), ["B91C1C"],
          width=13.2, yfmt="0.0", ymin=0)

# =====================================================================
# One page per car + track combo, and one page per official series
# =====================================================================
SERIES_COLOR = ("B45309", "FEF3C7")  # amber for series pages

def page_title(sheet, text, sub, color):
    sheet["A1"] = text
    sheet["A1"].font = f(bold=True, size=18, color=color)
    sheet["A2"] = sub
    sheet["A2"].font = f(italic=True, size=10, color="5F6B7A")
    sheet.sheet_properties.tabColor = color
    sheet.sheet_view.showGridLines = False
    for i in range(1, 15):
        sheet.column_dimensions[sheet.cell(row=1, column=i).column_letter].width = 12.5
    back = sheet["L1"]
    back.value = "◀ Dashboard"
    back.hyperlink = "#'Dashboard'!A1"
    back.font = f(size=10, color="1D4ED8", underline="single")

def table_header(sheet, row, names, color):
    for i, n in enumerate(names, start=1):
        c = sheet.cell(row=row, column=i, value=n)
        c.font = f(bold=True, size=10, color="FFFFFF")
        c.fill = fill(color)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BOX
    sheet.row_dimensions[row].height = 30

def section(sheet, row, text, color):
    c = sheet.cell(row=row, column=1, value=text)
    c.font = f(bold=True, size=12, color=color)

def page_chart(sheet, anchor, title_, cat_col, val_col, r1, r2, color, ymin, ymax, yfmt, width=25):
    ch = LineChart()
    ch.title = title_
    ch.height, ch.width = 7.5, width
    ch.add_data(Reference(sheet, min_col=val_col, min_row=r1, max_row=r2), titles_from_data=True)
    ch.set_categories(Reference(sheet, min_col=cat_col, min_row=r1 + 1, max_row=r2))
    ch.legend = None
    ch.visible_cells_only = False  # helper columns are hidden
    ch.y_axis.scaling.min, ch.y_axis.scaling.max = ymin, ymax
    if yfmt:
        ch.y_axis.number_format = yfmt
    s = ch.series[0]
    s.smooth = False
    s.graphicalProperties.line.solidFill = color
    s.graphicalProperties.line.width = 28000
    s.marker.symbol = "circle"
    s.marker.size = 6
    s.marker.graphicalProperties.solidFill = color
    s.marker.graphicalProperties.line.solidFill = color
    ch.y_axis.delete = False
    ch.x_axis.delete = False
    sheet.add_chart(ch, anchor)
    return ch

combo_sheet, series_sheet = {}, {}

def car_section(ws, top, key):
    """One car's section on a track page, starting at row `top`. Returns the last row used."""
    global_ws = globals()
    global_ws["ws"] = ws  # tile_band draws on the global ws
    car, trk = key
    cat = CATEGORY[car]
    dark, light, _ = CAT[cat]
    combo_anchor[key] = top
    rec_r = FIRST + list(records).index(key)
    m = f'{L("E")},"{car}",{L("F")},"{trk}"'
    mv = m + f',{L("L")},"Valid"'
    tile_band(top, f"{car.upper()}   ·   {cat}", dark, light, [
        ("Best Lap", f"=_xlfn.MINIFS({L('H')},{mv})", LAPTIME),
        ("Theoretical Best", f"=Records!F{rec_r}", LAPTIME),
        ("Laps Driven", f"=COUNTIFS({m})", "0"),
        ("Valid Laps", f"=COUNTIFS({mv})/COUNTIFS({m})", "0%"),
        ("Sessions", f'=COUNTIFS({SC("E")},"{car}",{SC("F")},"{trk}")', "0"),
        ("Improvement (s)", f"=Records!I{rec_r}", '+0.000;-0.000;0.000'),
    ])

    # sessions with this car here
    st = top + 4
    section(ws, st, "Sessions", dark)
    table_header(ws, st + 1, ["Date", "Session Type", "Laps", "Valid Laps", "Best Lap", "Theoretical Best", "Average Lap",
                              "Consistency (± s)", "Focus On", "Your iRating", "Your License", "Your SR"], dark)
    src = ["B", "D", "G", "H", "I", "J", "L", "M", "Q", "R", "S", "T"]
    fm = ["mmm d, yyyy", None, "0", "0", LAPTIME, LAPTIME, LAPTIME, "0.000", None, "#,##0", None, "0.00"]
    r = st + 2
    for si, s in enumerate(sessions):
        if (s[3], s[4]) != key:
            continue
        sr = FIRST + si
        for ci, (col, fmt_) in enumerate(zip(src, fm), start=1):
            c = ws.cell(row=r, column=ci, value=f"=Sessions!{col}{sr}")
            c.font, c.border, c.alignment = f(size=10), BOX, Alignment(horizontal="center")
            if fmt_:
                c.number_format = fmt_
            if (r - st) % 2:
                c.fill = BAND
        ws.cell(row=r, column=9).font = f(size=10, bold=True, color="FFFFFF")
        ws.cell(row=r, column=9).fill = fill("EA580C")
        r += 1
    sess_end = r - 1

    # chart of every valid lap (hidden helper columns N:O, rows inside this section)
    combo_laps = [l for l in laps if (l["car"], l["trk"]) == key]
    valid = [l for l in combo_laps if l["valid"] == "Valid"]
    hr = st + 1
    ws.cell(row=hr, column=14, value="Lap #")
    ws.cell(row=hr, column=15, value=f"{car}")
    for j, l in enumerate(valid, start=1):
        ws.cell(row=hr + j, column=14, value=j)
        ws.cell(row=hr + j, column=15, value=f"=Laps!H{l['row']}").number_format = LAPTIME
    # 5-lap rolling average (column P) smooths out the noise so the real trend shows
    ws.cell(row=hr, column=16, value="5-lap average")
    for j in range(1, len(valid) + 1):
        ws.cell(row=hr + j, column=16, value=f"=AVERAGE(O{hr + max(1, j - 4)}:O{hr + j})").number_format = LAPTIME
    # average time lost per sector (columns Q:R)
    ws.cell(row=hr, column=17, value="Sector")
    ws.cell(row=hr, column=18, value="Avg time lost (s)")
    for k, col in enumerate("IJK", start=1):
        ws.cell(row=hr + k, column=17, value=f"Sector {k}")
        ws.cell(row=hr + k, column=18, value=f"=AVERAGEIFS({L(col)},{mv})-_xlfn.MINIFS({L(col)},{mv})")
    for col in "NOPQR":
        ws.column_dimensions[col].hidden = True
    chart_row = sess_end + 2
    lo = (math.floor(min(l["time"] for l in valid)) - 1) / 86400
    hi = (math.ceil(max(l["time"] for l in valid)) + 1) / 86400
    ch = page_chart(ws, f"A{chart_row}", f"{car} — every valid lap (lower = faster)", 14, 15, hr, hr + len(valid),
                    dark, lo, hi, "m:ss.0", width=17)
    ch.add_data(Reference(ws, min_col=16, min_row=hr, max_row=hr + len(valid)), titles_from_data=True)
    avg = ch.series[1]
    avg.smooth = False
    avg.graphicalProperties.line.solidFill = "F59E0B"
    avg.graphicalProperties.line.width = 32000
    avg.graphicalProperties.line.dashStyle = "dash"
    avg.marker.symbol = "none"
    ch.series[0].graphicalProperties.line.width = 15000
    ch.legend = Legend()
    ch.legend.position = "b"
    ch.legend.overlay = False
    bar_chart(ws, f"H{chart_row}", "Where you lose time: avg sector vs your best (s)",
              Reference(ws, min_col=17, min_row=hr + 1, max_row=hr + 3),
              Reference(ws, min_col=18, min_row=hr, max_row=hr + 3), ["EA580C"], width=12, yfmt="0.00", ymin=0)

    # every lap with this car here
    lt = chart_row + 17
    section(ws, lt, "Every Lap", dark)
    table_header(ws, lt + 1, ["Date", "Session Type", "Lap", "Lap Time", "Sector 1", "Sector 2", "Sector 3",
                              "Valid?", "Why Invalid", "Gap to Your Best (s)", "Note"], dark)
    src = ["B", "D", "G", "H", "I", "J", "K", "L", "M", "N", "O"]
    fm = ["mmm d, yyyy", None, "0", LAPTIME, "0.000", "0.000", "0.000", None, None, GAP, None]
    r = lt + 2
    for l in combo_laps:
        for ci, (col, fmt_) in enumerate(zip(src, fm), start=1):
            ref = f"=Laps!{col}{l['row']}"
            if col in ("M", "O"):
                ref = f'=""&Laps!{col}{l["row"]}'  # text: show blank, not 0
            c = ws.cell(row=r, column=ci, value=ref)
            c.font, c.border, c.alignment = f(size=10), BOX, Alignment(horizontal="center")
            if fmt_:
                c.number_format = fmt_
            if "record" in l["note"].lower():
                c.fill, c.font = PURPLE, f(size=10, bold=True)
            elif l["note"] == "Session best":
                c.fill, c.font = GREEN, f(size=10, bold=True)
            elif (r - lt) % 2:
                c.fill = BAND
            if l["valid"] == "Invalid":
                c.font = f(size=10, italic=True, color="9AA0A6")
        r += 1
    ws.conditional_formatting.add(f"J{lt + 2}:J{r - 1}", ColorScaleRule(
        start_type="num", start_value=0, start_color="86EFAC", mid_type="num", mid_value=1, mid_color="FEF08A",
        end_type="num", end_value=3, end_color="FCA5A5"))
    ws.freeze_panes = "A4"
    return r - 1


# ---------- track pages (one section per car) ----------
TRACK_COLOR = ("0F766E", "CCFBF1")
track_sheet, combo_anchor = {}, {}
tracks = []
for k in records:
    if k[1] not in tracks:
        tracks.append(k[1])
for trk in tracks:
    name = f"Track - {SHORT[trk]}"[:31]
    ws = wb.create_sheet(name)
    track_sheet[trk] = name
    page_title(ws, trk, "Every car you've driven at this track — one section per car, fastest car first.", TRACK_COLOR[0])
    tm = f'{L("F")},"{trk}"'
    tile_band(4, "THIS TRACK", *TRACK_COLOR, [
        ("Fastest Lap (any car)", f'=_xlfn.MINIFS({L("H")},{tm},{L("L")},"Valid")', LAPTIME),
        ("Cars Driven", f'=COUNTIFS(Records!$C${FIRST}:$C$500,"{trk}")', "0"),
        ("Laps Driven", f"=COUNTIFS({tm})", "0"),
        ("Valid Laps", f'=COUNTIFS({tm},{L("L")},"Valid")/COUNTIFS({tm})', "0%"),
        ("Sessions", f'=COUNTIFS({SC("F")},"{trk}")', "0"),
        ("Last Visit", f'=_xlfn.MAXIFS({SC("B")},{SC("F")},"{trk}")', "mmm d, yyyy"),
    ])
    keys_here = sorted([k for k in records if k[1] == trk], key=lambda k: records[k])
    top = 8
    for key in keys_here:
        top = car_section(ws, top, key) + 3


# ---------- official series pages ----------
series_list = []
for rc in races:
    if rc[1] not in series_list:
        series_list.append(rc[1])
for series in series_list:
    dark, light = SERIES_COLOR
    name = f"Series - {series}"[:31]
    ws = wb.create_sheet(name)
    series_sheet[series] = name
    cat = CATEGORY[smap[next(rc[0] for rc in races if rc[1] == series)][3]]
    page_title(ws, series, f"Official series ({cat}) — every race you've run in it.", dark)
    ws.column_dimensions["B"].width = 27
    ws.column_dimensions["C"].width = 22
    ws.column_dimensions["M"].width = 15
    crit = f'{RC("D")},"{series}"'
    tile_band(4, "SERIES TOTALS", dark, light, [
        ("Races", f"=COUNTIFS({crit})", "0"),
        ("Best Finish", f"=_xlfn.MINIFS({RC('I')},{crit})", "0"),
        ("Avg Finish", f"=AVERAGEIFS({RC('I')},{crit})", "0.0"),
        ("Avg Strength of Field", f"=AVERAGEIFS({RC('G')},{crit})", "#,##0"),
        ("iRating Gained", f"=SUMIFS({RC('N')},{crit})", '+#,##0;-#,##0;0'),
        ("Avg Incidents", f"=AVERAGEIFS({RC('K')},{crit})", "0.0"),
    ])
    section(ws, 8, "Races", dark)
    table_header(ws, 9, ["Date", "Track", "Car", "Strength of Field", "Qualified", "Finished", "Places Gained",
                         "Incidents", "iRating Change", "SR Change", "Your Best Lap", "Race Fastest Lap",
                         "Fastest Lap By", "Your Gap to Fastest (s)"], dark)
    src = ["A", "F", "E", "G", "H", "I", "J", "K", "N", "S", "T", "U", "V", "Z"]
    fm = ["mmm d, yyyy", None, None, "#,##0", "0", "0", '+0;-0;0', "0", '+0;-0;0', '+0.00;-0.00;0.00',
          LAPTIME, LAPTIME, None, GAP]
    r = 10
    rows_here = [rc for rc in races if rc[1] == series]
    for rc in rows_here:
        rr = race_rows[rc[0]]
        for ci, (col, fmt_) in enumerate(zip(src, fm), start=1):
            c = ws.cell(row=r, column=ci, value=f"=Races!{col}{rr}")
            c.font, c.border = f(size=10), BOX
            c.alignment = Alignment(horizontal="center")
            if fmt_:
                c.number_format = fmt_
        r += 1
    end = r - 1
    plus_minus(ws, f"G10:G{end}", "G10")
    plus_minus(ws, f"I10:I{end}", "I10")
    plus_minus(ws, f"J10:J{end}", "J10")
    for pos, color in ((1, "FCD34D"), (2, "E5E7EB"), (3, "F5C08B")):
        ws.conditional_formatting.add(f"F10:F{end}", FormulaRule(formula=[f"F10={pos}"], fill=fill(color), font=Font(bold=True)))

    # iRating through this series (hidden helper columns P:Q)
    ws.cell(row=9, column=16, value="Race")
    ws.cell(row=9, column=17, value="iRating")
    ws.cell(row=10, column=16, value="Start")
    ws.cell(row=10, column=17, value=f"=Races!L{race_rows[rows_here[0][0]]}")
    for j, rc in enumerate(rows_here, start=1):
        ws.cell(row=10 + j, column=16, value=f"=Races!A{race_rows[rc[0]]}").number_format = "mmm d"
        ws.cell(row=10 + j, column=17, value=f"=Races!M{race_rows[rc[0]]}")
    ws.column_dimensions["P"].hidden = True
    ws.column_dimensions["Q"].hidden = True
    irs = [rc[6] for rc in rows_here] + [rc[7] for rc in rows_here]
    page_chart(ws, f"A{end + 2}", "iRating through this series", 16, 17, 9, 10 + len(rows_here),
               dark, (min(irs) // 50) * 50 - 50, (max(irs) // 50) * 50 + 100, None, width=17)

    # start vs finish, and gap to the race's fastest lap (hidden columns S:V)
    for ci, h in enumerate(["Race", "Qualified", "Finished", "Gap to fastest lap (s)"], start=19):
        ws.cell(row=9, column=ci, value=h)
    for j, rc in enumerate(rows_here, start=1):
        rr = race_rows[rc[0]]
        ws.cell(row=9 + j, column=19, value=f"{smap[rc[0]][1]:%b %d}")
        ws.cell(row=9 + j, column=20, value=f"=Races!H{rr}")
        ws.cell(row=9 + j, column=21, value=f"=Races!I{rr}")
        ws.cell(row=9 + j, column=22, value=f"=Races!Z{rr}")
    for col in "STUV":
        ws.column_dimensions[col].hidden = True
    n = len(rows_here)
    bar_chart(ws, f"G{end + 2}", "Started vs finished (lower = better)",
              Reference(ws, min_col=19, min_row=10, max_row=9 + n),
              Reference(ws, min_col=20, max_col=21, min_row=9, max_row=9 + n), ["94A3B8", dark], width=13, ymin=0)
    bar_chart(ws, f"A{end + 19}", "Your gap to the race's fastest lap (s) — shorter = closer to the front",
              Reference(ws, min_col=19, min_row=10, max_row=9 + n),
              Reference(ws, min_col=22, min_row=9, max_row=9 + n), ["B91C1C"], width=17, yfmt="0.0", ymin=0)
    ws.freeze_panes = "A4"

# ---------- links to the new pages ----------
def link(c, target, color, row=1):
    c.hyperlink = f"#'{target}'!A{row}"
    c.font = Font(name=FONT, size=10, bold=True, color=color, underline="single")

ws = wb["Records"]
for ri, key in enumerate(records):
    link(ws.cell(row=FIRST + ri, column=2), track_sheet[key[1]], "1D4ED8", combo_anchor[key])  # jumps to that car's section
    link(ws.cell(row=FIRST + ri, column=3), track_sheet[key[1]], "0F766E")
ws = wb["Races"]
for rc in races:
    link(ws.cell(row=race_rows[rc[0]], column=4), series_sheet[rc[1]], "B45309")

ws = dash
ws.merge_cells("A16:L16")
b = ws["A16"]
b.value = "JUMP TO A PAGE"
b.font = f(bold=True, size=11, color="FFFFFF")
b.fill = fill(NAVY)
b.alignment = Alignment(horizontal="left", vertical="center", indent=1)
items = [(n, TRACK_COLOR) for n in track_sheet.values()] + [(n, SERIES_COLOR) for n in series_sheet.values()]
for i, (n, colors) in enumerate(items):
    rr, cc = 17 + i // 4, 1 + (i % 4) * 3
    ws.merge_cells(start_row=rr, start_column=cc, end_row=rr, end_column=cc + 2)
    c = ws.cell(row=rr, column=cc, value=n)
    link(c, n, colors[0])
    c.alignment = Alignment(horizontal="center", vertical="center")
    for k in range(3):
        ws.cell(row=rr, column=cc + k).fill = fill(colors[1])
    ws.row_dimensions[rr].height = 20

out = "iRacing Tracker (MOCK).xlsx"
wb.save(out)
print("saved", out)
