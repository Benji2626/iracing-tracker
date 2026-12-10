"""Builds the Excel workbook from the database.

The whole workbook is rebuilt each time, so the layout always matches your latest data.
"""
import math
import re
from datetime import date, datetime

from openpyxl import Workbook

from . import config
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.legend import Legend
from openpyxl.comments import Comment
from openpyxl.formatting.rule import ColorScaleRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

FONT = "Arial"
NAVY = "0B1F3A"
SHEET_COLOR = {"Dashboard": NAVY, "Laps": "0F766E", "All Laps": "0F766E", "Sessions": "4338CA", "Races": "B91C1C", "Records": "7E22CE"}
CAT = {  # category: (header color, light fill, text color)
    "Sports Car": ("1D4ED8", "DBEAFE", "1E3A8A"),
    "Formula": ("DC2626", "FEE2E2", "991B1B"),
    "Oval": ("0F766E", "CCFBF1", "134E4A"),
    "Dirt Road": ("C2410C", "FFEDD5", "7C2D12"),
    "Dirt Oval": ("A16207", "FEF3C7", "713F12"),
}
OTHER_CAT = ("475569", "E2E8F0", "1E293B")
MAIN_CATEGORIES = ["Sports Car", "Formula"]
LICENSE = {"R": ("FCA5A5", "7F1D1D"), "D": ("FDBA74", "7C2D12"), "C": ("FDE047", "713F12"),
           "B": ("86EFAC", "14532D"), "A": ("93C5FD", "1E3A8A")}
TRACK_COLOR = ("0F766E", "CCFBF1")
SERIES_COLOR = ("B45309", "FEF3C7")
THIN = Side(style="thin", color="D0D5DD")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
LAPTIME = "m:ss.000"
GAP = '+0.000;-0.000;0.000'
FIRST = 5  # first data row on the list tabs


def fill(hex_):
    return PatternFill("solid", fgColor=hex_)


PURPLE, GREEN, YELLOW, GOLD, BAND = fill("E9D5FF"), fill("BBF7D0"), fill("FEF08A"), fill("FCD34D"), fill("F5F7FB")


def f(**kw):
    return Font(name=FONT, **kw)


def cat_colors(cat):
    return CAT.get(cat, OTHER_CAT)


def nonzero(expr):
    """MINIFS returns 0 when nothing matches; show a blank instead."""
    return f"IFERROR(1/(1/{expr}),\"\")"


class _Names:
    """Excel sheet names: max 31 characters, no []:*?/\\', unique."""

    def __init__(self):
        self.used = set()

    def __call__(self, text):
        base = re.sub(r"[\[\]:*?/\\']", "", text)[:31].strip()
        name, n = base, 2
        while name.lower() in self.used:
            suffix = f" {n}"
            name = base[:31 - len(suffix)] + suffix
            n += 1
        self.used.add(name.lower())
        return name


def _prepare(data):
    """Turn database rows into the shapes the sheets need, and work out records and notes."""
    laps_by_session = {}
    for l in data["laps"]:
        laps_by_session.setdefault(l["session_id"], []).append(l)
    race_by_session = {r["session_id"]: r for r in data["races"]}

    sessions = []
    for s in data["sessions"]:
        if not laps_by_session.get(s["id"]) and s["id"] not in race_by_session:
            continue  # joined but never drove a lap
        d = datetime.fromisoformat(s["started_at"])
        sessions.append(dict(s, num=len(sessions) + 1, day=d.date(),
                             car_short=s.get("car_short") or s["car"],
                             track_short=s.get("track_short") or s["track"]))
    smap = {s["id"]: s for s in sessions}

    laps = []
    for s in sessions:
        for l in laps_by_session.get(s["id"], []):
            laps.append(dict(sid=s["id"], num=s["num"], date=s["day"], cat=s["category"], typ=s["session_type"],
                             car=s["car"], trk=s["track"], lap=l["lap"], time=l["time"],
                             s=[l["s1"], l["s2"], l["s3"]], valid="Valid" if l["valid"] else "Invalid",
                             reason=l["reason"] or "", note=""))

    # records: best valid lap per car + track, in the order you set them
    # Only two highlights: each session's fastest lap, and your current record for each car + track
    records, record_date, record_lap, combos = {}, {}, {}, {}
    records_broken = 0
    for s in sessions:
        combos.setdefault((s["car"], s["track"]), s["category"])
        valid = [l for l in laps if l["sid"] == s["id"] and l["valid"] == "Valid"]
        if not valid:
            continue
        best = min(valid, key=lambda l: l["time"])
        best["note"] = "Fastest lap"
        key = (s["car"], s["track"])
        if records.get(key) is None or best["time"] < records[key]:
            if records.get(key) is not None:
                records_broken += 1
            records[key], record_date[key], record_lap[key] = best["time"], s["day"], best
    for lap in record_lap.values():
        lap["note"] = "★ Current record"
    for key in combos:
        records.setdefault(key, None)

    races = [dict(r, s=smap[r["session_id"]]) for r in data["races"]   # official races only (career/AI races have no ratings)
             if r["session_id"] in smap and smap[r["session_id"]]["session_type"].startswith("Official")]
    return sessions, smap, laps, records, record_date, combos, races, records_broken


def build(data, path, banner=None):
    sessions, smap, laps, records, record_date, combos, races, records_broken = _prepare(data)
    names = _Names()
    wb = Workbook()
    wb.calculation.fullCalcOnLoad = True

    LAST = FIRST + max(len(laps), 1) - 1
    S_LAST = FIRST + max(len(sessions), 1) - 1
    R_LAST = FIRST + max(len(races), 1) - 1
    REC_LAST = FIRST + max(len(records), 1) - 1
    L = lambda col: f"'All Laps'!${col}${FIRST}:${col}${LAST}"
    SC = lambda col: f"Sessions!${col}${FIRST}:${col}${S_LAST}"
    RC = lambda col: f"Races!${col}${FIRST}:${col}${R_LAST}"

    # ---------------------------------------------------------------- helpers
    def title(ws, text, sub):
        color = SHEET_COLOR[ws.title]
        ws["A1"] = text
        ws["A1"].font = f(bold=True, size=16, color=color)
        ws["A2"] = sub
        ws["A2"].font = f(italic=True, size=10, color="5F6B7A")
        ws.sheet_properties.tabColor = color
        ws.sheet_view.showGridLines = False

    def header(ws, row, cols, widths):
        for i, (n, w) in enumerate(zip(cols, widths), start=1):
            c = ws.cell(row=row, column=i, value=n)
            c.font = f(bold=True, color="FFFFFF")
            c.fill = fill(SHEET_COLOR[ws.title])
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = BOX
            ws.column_dimensions[c.column_letter].width = w
        ws.row_dimensions[row].height = 44
        ws.freeze_panes = ws.cell(row=row + 1, column=1)
        ws.auto_filter.ref = f"A{row}:{ws.cell(row=row, column=len(cols)).column_letter}{row}"

    def write_row(ws, r, values, fmts, left_cols=()):
        for ci, (v, fm) in enumerate(zip(values, fmts), start=1):
            c = ws.cell(row=r, column=ci, value=v)
            c.font = f(size=10)
            c.border = BOX
            if fm:
                c.number_format = fm
            c.alignment = Alignment(horizontal="left" if ci in left_cols else "center")
            if (r - FIRST) % 2 == 1:
                c.fill = BAND

    def color_category(c):
        _, light, text = cat_colors(c.value)
        c.fill = fill(light)
        c.font = f(size=10, bold=True, color=text)

    def color_license(c):
        if c.value in LICENSE:
            bg, text = LICENSE[c.value]
            c.fill = fill(bg)
            c.font = f(size=10, bold=True, color=text)

    def plus_minus(ws, rng, first_cell):
        ws.conditional_formatting.add(rng, FormulaRule(
            formula=[f"AND(ISNUMBER({first_cell}),{first_cell}>0)"], font=Font(color="15803D", bold=True),
            fill=fill("DCFCE7")))
        ws.conditional_formatting.add(rng, FormulaRule(
            formula=[f"AND(ISNUMBER({first_cell}),{first_cell}<0)"], font=Font(color="B91C1C", bold=True),
            fill=fill("FEE2E2")))

    def gap_scale(ws, rng):
        ws.conditional_formatting.add(rng, ColorScaleRule(
            start_type="num", start_value=0, start_color="86EFAC", mid_type="num", mid_value=1, mid_color="FEF08A",
            end_type="num", end_value=3, end_color="FCA5A5"))

    def tile_band(ws, row, label, dark, light, tiles):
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

    def line_chart(sheet, anchor, title_, cat_ref, data_ref, color, ymin=None, ymax=None, yfmt=None, width=13.2):
        ch = LineChart()
        ch.title = title_
        ch.height, ch.width = 7.5, width
        ch.add_data(data_ref, titles_from_data=True)
        ch.set_categories(cat_ref)
        ch.legend = None
        ch.visible_cells_only = False
        if ymin is not None:
            ch.y_axis.scaling.min = ymin
        if ymax is not None:
            ch.y_axis.scaling.max = ymax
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

    def bar_chart(sheet, anchor, title_, cat_ref, data_ref, colors, width=12, stacked=False, yfmt=None, ymin=None,
                  ymax=None):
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

    def time_range(values):
        return (math.floor(min(values)) - 1) / 86400, (math.ceil(max(values)) + 1) / 86400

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

    def table_header(sheet, row, cols, color):
        for i, n in enumerate(cols, start=1):
            c = sheet.cell(row=row, column=i, value=n)
            c.font = f(bold=True, size=10, color="FFFFFF")
            c.fill = fill(color)
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = BOX
        sheet.row_dimensions[row].height = 30

    def section(sheet, row, text, color):
        sheet.cell(row=row, column=1, value=text).font = f(bold=True, size=12, color=color)

    def link(c, target, color, row=1):
        c.hyperlink = f"#'{target}'!A{row}"
        c.font = Font(name=FONT, size=10, bold=True, color=color, underline="single")

    dash = wb.active
    dash.title = names("Dashboard")

    # ---------------------------------------------------------------- Laps
    ws = wb.create_sheet(names("All Laps"))
    title(ws, "Every Lap", "Purple = your current record for that car + track   |   Green = fastest lap of the session   |   "
          "Gray = invalid lap (kept, never counts as a record)   |   Gap column: green = close to your best, red = far off")
    cols = ["Session #", "Date", "Category", "Session Type", "Car", "Track", "Lap", "Lap Time",
            "Sector 1", "Sector 2", "Sector 3", "Valid?", "Why Invalid", "Gap to Your Best (s)", "Note"]
    header(ws, 4, cols, [9, 12, 12, 17, 26, 34, 6, 11, 10, 10, 10, 9, 15, 14, 17])
    for i, l in enumerate(laps):
        r = FIRST + i
        l["row"] = r
        best = nonzero(f'_xlfn.MINIFS($H${FIRST}:$H${LAST},$E${FIRST}:$E${LAST},E{r},$F${FIRST}:$F${LAST},F{r},'
                       f'$L${FIRST}:$L${LAST},"Valid")')
        vals = [l["num"], l["date"], l["cat"], l["typ"], l["car"], l["trk"], l["lap"], l["time"] / 86400,
                *l["s"], l["valid"], l["reason"],
                f'=IFERROR(IF(ROUND((H{r}-{best})*86400,3)=0,"",(H{r}-{best})*86400),"")',  # blank on the record lap
                l["note"]]
        fmts = [None, "mmm d, yyyy", None, None, None, None, None, LAPTIME, "0.000", "0.000", "0.000", None, None,
                GAP, None]
        write_row(ws, r, vals, fmts, left_cols=(4, 5, 6))
        rowfill = PURPLE if l["note"] == "★ Current record" else GREEN if l["note"] == "Fastest lap" else None
        for ci in range(1, len(cols) + 1):
            c = ws.cell(row=r, column=ci)
            if rowfill:
                c.fill = rowfill
                c.font = f(size=10, bold=True)
            if l["valid"] == "Invalid":
                c.font = f(size=10, italic=True, color="9AA0A6")
        color_category(ws.cell(row=r, column=3))
        ws.cell(row=r, column=12).font = f(size=10, bold=True, color="15803D" if l["valid"] == "Valid" else "B91C1C")
    if laps:
        gap_scale(ws, f"N{FIRST}:N{LAST}")

    # ---------------------------------------------------------------- Sessions
    ws = wb.create_sheet(names("Sessions"))
    title(ws, "Session Summary", "How each session went and where the time is hiding. 'Possible Gain' = best lap minus "
          "your best sectors added together. Consistency: green = steady, red = up and down.")
    cols = ["Session #", "Date", "Category", "Session Type", "Car", "Track", "Laps", "Valid Laps", "Best Lap",
            "Theoretical Best", "Possible Gain (s)", "Average Lap", "Consistency (± s)",
            "S1 Avg Loss (s)", "S2 Avg Loss (s)", "S3 Avg Loss (s)", "Focus On", "Your iRating", "Your License",
            "Your SR"]
    header(ws, 4, cols, [9, 12, 12, 17, 26, 34, 7, 8, 11, 12, 11, 11, 12, 10, 10, 10, 11, 9, 8, 8])
    ws["R4"].comment = Comment("Your rating for this category at the end of the session. Practice-type sessions use what "
                               "iRacing reports when the session starts; races use the result from the Races tab.",
                               "Tracker")
    race_row_of = {}
    for i, rc in enumerate(races):
        race_row_of[rc["session_id"]] = FIRST + i
    for i, s in enumerate(sessions):
        r = FIRST + i
        s["row"] = r
        m = f'{L("A")},$A{r},{L("L")},"Valid"'
        theo = (f'=IF(COUNTIFS({m},{L("I")},"<>")=0,"",(_xlfn.MINIFS({L("I")},{m})+_xlfn.MINIFS({L("J")},{m})'
                f'+_xlfn.MINIFS({L("K")},{m}))/86400)')
        loss = lambda col: f'=IFERROR(AVERAGEIFS({L(col)},{m})-_xlfn.MINIFS({L(col)},{m}),"")'
        row = [s["num"], s["day"], s["category"], s["session_type"], s["car"], s["track"],
               f'=COUNTIFS({L("A")},$A{r})',
               f'=COUNTIFS({m})',
               f'={nonzero(f"_xlfn.MINIFS({L(chr(72))},{m})")}',
               theo,
               f'=IF(OR(I{r}="",J{r}=""),"",ROUND((I{r}-J{r})*86400,3))',
               f'=IFERROR(AVERAGEIFS({L("H")},{m}),"")',
               f'=IF(H{r}<2,"",SQRT(SUMPRODUCT(({L("A")}=$A{r})*({L("L")}="Valid")*(({L("H")}-L{r})*86400)^2)'
               f'/(H{r}-1)))',
               loss("I"), loss("J"), loss("K"),
               f'=IFERROR(INDEX({{"Sector 1","Sector 2","Sector 3"}},MATCH(MAX(N{r}:P{r}),N{r}:P{r},0)),"")']
        ir0, lic0, sr0 = s.get("ir_start"), s.get("lic_start"), s.get("sr_start")
        if s["id"] in race_row_of:  # races: the post-race numbers from the Races tab (or the start values)
            rr = race_row_of[s["id"]]

            def after(col, start, rr=rr):
                start = '""' if start is None else (f'"{start}"' if isinstance(start, str) else start)
                return f'=IF(Races!{col}{rr}="",{start},Races!{col}{rr})'
            row += [after("M", ir0), after("P", lic0), after("R", sr0)]
        else:
            row += [ir0, lic0, sr0]
        fmts = [None, "mmm d, yyyy", None, None, None, None, "0", "0", LAPTIME, LAPTIME, GAP, LAPTIME,
                "0.000", "0.000", "0.000", "0.000", None, "#,##0", None, "0.00"]
        write_row(ws, r, row, fmts, left_cols=(4, 5, 6))
        color_category(ws.cell(row=r, column=3))
        for k, (bg, tx) in LICENSE.items():
            ws.conditional_formatting.add(f"S{r}", FormulaRule(formula=[f'S{r}="{k}"'], fill=fill(bg),
                                                               font=Font(bold=True, color=tx)))
        ws.cell(row=r, column=9).font = f(size=10, bold=True)
        q = ws.cell(row=r, column=17)
        q.font = f(size=10, bold=True, color="FFFFFF")
        q.fill = fill("EA580C")
    if sessions:
        ws.conditional_formatting.add(f"M{FIRST}:M{S_LAST}", ColorScaleRule(
            start_type="min", start_color="86EFAC", mid_type="percentile", mid_value=50, mid_color="FEF08A",
            end_type="max", end_color="FCA5A5"))
        ws.conditional_formatting.add(f"N{FIRST}:P{S_LAST}", ColorScaleRule(
            start_type="min", start_color="FFFFFF", end_type="max", end_color="FDBA74"))
    ws.cell(row=S_LAST + 2, column=1, value="Avg Loss = how much slower your average sector is than your best one. "
            "The darkest orange (and the 'Focus On' column) is where practice pays off most. Sectors are thirds "
            "of the lap.").font = f(italic=True, size=9, color="5F6B7A")

    # ---------------------------------------------------------------- Laps (one column per session, grouped by car)
    ws = wb.create_sheet(names("Laps"))
    title(ws, "Laps by Car", "One column per session, grouped by car, with lap times down the column. "
          "Purple = your current record   |   Green = fastest lap of the session   |   Gray = invalid (hover for why)   "
          "|   Every detail is on the All Laps tab.")
    laps_of = {}
    for l in laps:
        laps_of.setdefault(l["sid"], []).append(l)
    car_order = []
    for s in sessions:
        if s["car"] not in car_order:
            car_order.append(s["car"])
    grid = sorted((s for s in sessions if laps_of.get(s["id"])),
                  key=lambda s: (car_order.index(s["car"]), s["started_at"]))
    G_TOP = 10   # first lap row
    ws.column_dimensions["A"].width = 12
    labels = {4: "Car", 5: "Track", 6: "Session", 7: "Best lap", 8: "Valid laps", 9: "Lap"}
    for r, text in labels.items():
        c = ws.cell(row=r, column=1, value=text)
        c.font = f(size=10, bold=True, color="FFFFFF" if r in (4, 9) else NAVY)
        c.fill = fill(NAVY) if r in (4, 9) else fill("EEF2F8")
        c.border = BOX
        c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    max_lap = max((l["lap"] for l in laps), default=0)
    for n in range(1, max_lap + 1):
        c = ws.cell(row=G_TOP + n - 1, column=1, value=n)
        c.font, c.border = f(size=10, bold=True, color="5F6B7A"), BOX
        c.alignment = Alignment(horizontal="center")
        c.fill = fill("EEF2F8")
    for j, s in enumerate(grid):
        col = 2 + j
        letter = ws.cell(row=1, column=col).column_letter
        ws.column_dimensions[letter].width = 22
        dark, light, text = cat_colors(s["category"])
        head = [(4, s["car"], None), (5, s["track_short"], None), (6, f"{s['day']:%b %d}  ·  {s['session_type']}", None),
                (7, f"=Sessions!I{s['row']}", LAPTIME),
                (8, f'=Sessions!H{s["row"]}&" of "&Sessions!G{s["row"]}', None)]
        for r, v, fm in head:
            c = ws.cell(row=r, column=col, value=v)
            c.border = BOX
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=(r == 4))
            if fm:
                c.number_format = fm
            if r == 4:
                c.font, c.fill = f(size=10, bold=True, color="FFFFFF"), fill(dark)
            else:
                c.font, c.fill = f(size=10, bold=(r == 7), color=text), fill(light)
        ws.cell(row=9, column=col).fill = fill(NAVY)
        ws.cell(row=9, column=col).border = BOX
        for l in laps_of[s["id"]]:
            c = ws.cell(row=G_TOP + l["lap"] - 1, column=col, value=f"='All Laps'!H{l['row']}")
            c.number_format = LAPTIME
            c.border = BOX
            c.alignment = Alignment(horizontal="center")
            c.font = f(size=10)
            if l["note"] == "★ Current record":
                c.fill, c.font = PURPLE, f(size=10, bold=True, color="6B21A8")
            elif l["note"] == "Fastest lap":
                c.fill, c.font = GREEN, f(size=10, bold=True)
            elif l["valid"] == "Invalid":
                c.font = f(size=10, italic=True, color="9AA0A6")
                c.comment = Comment(f"Invalid: {l['reason'] or 'unknown'}", "Tracker")
    # one merged heading per car across its columns
    start = 0
    for j in range(1, len(grid) + 1):
        if j == len(grid) or grid[j]["car"] != grid[start]["car"]:
            if j - start > 1:
                ws.merge_cells(start_row=4, start_column=2 + start, end_row=4, end_column=1 + j)
            start = j
    ws.row_dimensions[4].height = 30
    ws.freeze_panes = ws.cell(row=G_TOP, column=2)
    if not grid:
        ws.cell(row=G_TOP, column=2, value="No laps yet.").font = f(italic=True, color="5F6B7A")

    # ---------------------------------------------------------------- Races
    ws = wb.create_sheet(names("Races"))
    title(ws, "Official Races", "Yellow = iRating is an estimate (switches to the real number at your next session). "
          "SR 'pending' fills in the same way. Gold = you set the race's fastest lap. Top 3 finishes get medal colors.")
    cols = ["Date", "Session #", "Category", "Series", "Car", "Track", "Strength of Field", "Qualified", "Finished",
            "Places Gained", "Incidents", "iRating Before", "iRating After", "iRating Change", "iRating Is",
            "License", "SR Before", "SR After", "SR Change", "Your Best Lap", "Race Fastest Lap",
            "Fastest Lap By", "Their License", "Their SR", "Their iRating", "Your Gap to Fastest (s)"]
    header(ws, 4, cols, [12, 9, 12, 26, 24, 26, 10, 9, 9, 9, 9, 9, 9, 9, 10, 8, 8, 8, 8, 11, 11, 17, 8, 8, 9, 12])
    for i, rc in enumerate(races):
        r = FIRST + i
        s = rc["s"]
        mine = bool(rc.get("fastest_is_me"))
        row = [s["day"], s["num"], s["category"], rc.get("series") or s.get("series") or "Official race",
               s["car"], s["track"], rc.get("sof"), rc.get("qualified"), rc.get("finished"),
               f'=IF(OR(H{r}="",I{r}=""),"",H{r}-I{r})', rc.get("incidents"), rc.get("ir_before"),
               rc.get("ir_after"), f'=IF(OR(L{r}="",M{r}=""),"",M{r}-L{r})',
               rc.get("ir_status") if rc.get("ir_after") is not None else "",
               rc.get("lic"), rc.get("sr_before"), rc.get("sr_after"),
               f'=IF(Q{r}="","",IF(R{r}="","pending",R{r}-Q{r}))',
               f'={nonzero(f"_xlfn.MINIFS({L(chr(72))},{L(chr(65))},B{r},{L(chr(76))},{chr(34)}Valid{chr(34)})")}',
               f"=T{r}" if mine else (rc["fastest_time"] / 86400 if rc.get("fastest_time") else None),
               "You" if mine else rc.get("fastest_by"),
               rc.get("lic") if mine else rc.get("fastest_lic"),
               rc.get("sr_before") if mine else rc.get("fastest_sr"),
               rc.get("ir_before") if mine else rc.get("fastest_ir"),
               f'=IF(OR(T{r}="",U{r}=""),"",(T{r}-U{r})*86400)']
        fmts = ["mmm d, yyyy", "0", None, None, None, None, "#,##0", "0", "0", '+0;-0;0', "0", "0", "0", '+0;-0;0',
                None, None, "0.00", "0.00", '+0.00;-0.00;0.00', LAPTIME, LAPTIME, None, None, "0.00", "#,##0", GAP]
        write_row(ws, r, row, fmts, left_cols=(4, 5, 6, 22))
        color_category(ws.cell(row=r, column=3))
        color_license(ws.cell(row=r, column=16))
        color_license(ws.cell(row=r, column=23))
        if rc.get("ir_status") == "Estimated" and rc.get("ir_after") is not None:
            for ci in (13, 14, 15):
                ws.cell(row=r, column=ci).fill = YELLOW
        if mine:
            for ci in (21, 22, 26):
                ws.cell(row=r, column=ci).fill = GOLD
                ws.cell(row=r, column=ci).font = f(size=10, bold=True)
    if races:
        plus_minus(ws, f"J{FIRST}:J{R_LAST}", f"J{FIRST}")
        plus_minus(ws, f"N{FIRST}:N{R_LAST}", f"N{FIRST}")
        plus_minus(ws, f"S{FIRST}:S{R_LAST}", f"S{FIRST}")
        for pos, color in ((1, "FCD34D"), (2, "E5E7EB"), (3, "F5C08B")):
            ws.conditional_formatting.add(f"I{FIRST}:I{R_LAST}", FormulaRule(
                formula=[f"I{FIRST}={pos}"], fill=fill(color), font=Font(bold=True)))
        ws.conditional_formatting.add(f"K{FIRST}:K{R_LAST}", FormulaRule(
            formula=[f'AND(K{FIRST}<>"",K{FIRST}=0)'], fill=fill("DCFCE7"), font=Font(color="15803D", bold=True)))
        ws.conditional_formatting.add(f"K{FIRST}:K{R_LAST}", FormulaRule(
            formula=[f"K{FIRST}>=4"], fill=fill("FEE2E2"), font=Font(color="B91C1C", bold=True)))
    ws["G4"].comment = Comment("Calculated from every driver's iRating in your class, the same way iRacing does.",
                               "Tracker")
    ws["W4"].comment = Comment("License, SR and iRating of whoever set the race's fastest lap, as they were at the "
                               "start of the race.", "Tracker")

    # ---------------------------------------------------------------- Records
    ws = wb.create_sheet(names("Records"))
    title(ws, "Personal Records (car + track)", "Only valid laps count. 'Improvement' = how much faster you are now "
          "than your best on your first day there. Click a car or track to open its page.")
    cols = ["Category", "Car", "Track", "Best Lap", "Date Set", "Theoretical Best", "Laps Driven", "First Day Best",
            "Improvement (s)"]
    header(ws, 4, cols, [12, 24, 26, 11, 12, 12, 10, 12, 13])
    rec_keys = list(records)
    rec_row = {}
    for i, key in enumerate(rec_keys):
        r = FIRST + i
        rec_row[key] = r
        m = f'{L("E")},$B{r},{L("F")},$C{r},{L("L")},"Valid"'
        row = [combos[key], key[0], key[1], f'={nonzero(f"_xlfn.MINIFS({L(chr(72))},{m})")}', record_date.get(key),
               f'=IF(COUNTIFS({m},{L("I")},"<>")=0,"",(_xlfn.MINIFS({L("I")},{m})+_xlfn.MINIFS({L("J")},{m})'
               f'+_xlfn.MINIFS({L("K")},{m}))/86400)',
               f'=COUNTIFS({L("E")},$B{r},{L("F")},$C{r})',
               f'={nonzero(f"_xlfn.MINIFS({L(chr(72))},{m},{L(chr(66))},_xlfn.MINIFS({L(chr(66))},{L(chr(69))},$B{r},{L(chr(70))},$C{r}))")}',
               f'=IF(OR(H{r}="",D{r}=""),"",IF(ROUND((H{r}-D{r})*86400,3)=0,"",(H{r}-D{r})*86400))']
        fmts = [None, None, None, LAPTIME, "mmm d, yyyy", LAPTIME, "0", LAPTIME, '+0.000;-0.000;0.000']
        write_row(ws, r, row, fmts, left_cols=(2, 3))
        color_category(ws.cell(row=r, column=1))
        ws.cell(row=r, column=4).fill = PURPLE
        ws.cell(row=r, column=4).font = f(size=11, bold=True, color="6B21A8")
    if records:
        plus_minus(ws, f"I{FIRST}:I{REC_LAST}", f"I{FIRST}")

    # ---------------------------------------------------------------- Dashboard
    ws = dash
    ws.sheet_properties.tabColor = NAVY
    ws.sheet_view.showGridLines = False
    ws["A1"] = config.APP_NAME
    ws["A1"].font = f(bold=True, size=20, color=NAVY)
    ws["A2"] = banner or f"Updated {datetime.now():%b %d, %Y at %I:%M %p}"
    ws["A2"].font = f(italic=True, size=10, color="B91C1C" if banner else "5F6B7A")
    for i in range(1, 13):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = 12.5

    def latest(cat, col):  # most recent session in this category, any session type
        return f'=IFERROR(LOOKUP(2,1/(({SC("C")}="{cat}")*({SC(col)}<>"")),{SC(col)}),"—")'

    present = []
    for s in sessions:
        if s["category"] not in present:
            present.append(s["category"])
    dash_cats = MAIN_CATEGORIES + [c for c in present if c not in MAIN_CATEGORIES]
    row = 4
    for cat in dash_cats:
        dark, light, _ = cat_colors(cat)
        tile_band(ws, row, cat.upper(), dark, light, [
            ("iRating", latest(cat, "R"), "#,##0"),
            ("Safety Rating", latest(cat, "T"), "0.00"),
            ("License", latest(cat, "S"), "@"),
            ("Official Races", f'=COUNTIFS({RC("C")},"{cat}")', "0"),
            ("Avg Finish", f'=IFERROR(AVERAGEIFS({RC("I")},{RC("C")},"{cat}"),"—")', "0.0"),
            ("Avg Incidents", f'=IFERROR(AVERAGEIFS({RC("K")},{RC("C")},"{cat}"),"—")', "0.0"),
        ])
        row += 4
    tile_band(ws, row, "PRACTICE", *TRACK_COLOR, [
        ("Laps Logged", f"=COUNT({L('G')})", "0"),
        ("Valid Laps", f'=IFERROR(COUNTIF({L("L")},"Valid")/COUNT({L("G")}),"—")', "0%"),
        ("Records Broken", records_broken, "0"),
        ("Sessions", f"=COUNT({SC('A')})", "0"),
        ("Test Drive / Time Attack", f'=COUNTIF({SC("D")},"Test Drive")+COUNTIF({SC("D")},"Time Attack")', "0"),
        ("Car + Track Combos", f"=COUNTA(Records!$B${FIRST}:$B${REC_LAST})", "0"),
    ])
    jump_row = row + 4
    if not sessions:
        ws.cell(row=jump_row, column=1, value="No laps yet. Start the tracker, drive in iRacing, and this fills in "
                "automatically.").font = f(italic=True, size=11, color="5F6B7A")

    # ---------------------------------------------------------------- track pages
    track_sheet, combo_anchor = {}, {}
    tracks = []
    for key in rec_keys:
        if key[1] not in tracks:
            tracks.append(key[1])
    lap_index = {}
    for l in laps:
        lap_index.setdefault((l["car"], l["trk"]), []).append(l)

    def car_section(ws, top, key):
        car, trk = key
        cat = combos[key]
        dark, light, _ = cat_colors(cat)
        combo_anchor[key] = top
        rr = rec_row[key]
        m = f'{L("E")},"{car}",{L("F")},"{trk}"'
        mv = m + f',{L("L")},"Valid"'
        tile_band(ws, top, f"{car.upper()}   ·   {cat}", dark, light, [
            ("Best Lap", f'={nonzero(f"_xlfn.MINIFS({L(chr(72))},{mv})")}', LAPTIME),
            ("Theoretical Best", f"=Records!F{rr}", LAPTIME),
            ("Laps Driven", f"=COUNTIFS({m})", "0"),
            ("Valid Laps", f'=IFERROR(COUNTIFS({mv})/COUNTIFS({m}),"—")', "0%"),
            ("Sessions", f'=COUNTIFS({SC("E")},"{car}",{SC("F")},"{trk}")', "0"),
            ("Improvement (s)", f'=IF(Records!I{rr}="","—",Records!I{rr})', '+0.000;-0.000;0.000'),
        ])
        st = top + 4
        section(ws, st, "Sessions", dark)
        table_header(ws, st + 1, ["Date", "Session Type", "Laps", "Valid Laps", "Best Lap", "Theoretical Best",
                                  "Average Lap", "Consistency (± s)", "Focus On", "Your iRating", "Your License",
                                  "Your SR"], dark)
        src = ["B", "D", "G", "H", "I", "J", "L", "M", "Q", "R", "S", "T"]
        fm = ["mmm d, yyyy", None, "0", "0", LAPTIME, LAPTIME, LAPTIME, "0.000", None, "#,##0", None, "0.00"]
        r = st + 2
        for s in sessions:
            if (s["car"], s["track"]) != key:
                continue
            for ci, (col, fmt_) in enumerate(zip(src, fm), start=1):
                ref = f'=""&Sessions!{col}{s["row"]}' if col in ("Q", "S") else f"=Sessions!{col}{s['row']}"
                c = ws.cell(row=r, column=ci, value=ref)
                c.font, c.border, c.alignment = f(size=10), BOX, Alignment(horizontal="center")
                if fmt_:
                    c.number_format = fmt_
                if (r - st) % 2:
                    c.fill = BAND
            ws.cell(row=r, column=9).font = f(size=10, bold=True, color="FFFFFF")
            ws.cell(row=r, column=9).fill = fill("EA580C")
            r += 1
        sess_end = r - 1

        combo_laps = lap_index.get(key, [])
        valid = [l for l in combo_laps if l["valid"] == "Valid"]
        chart_row = sess_end + 2
        lt = chart_row
        if valid:
            hr = st + 1   # hidden helper columns N:R, inside this section's rows
            ws.cell(row=hr, column=14, value="Lap #")
            ws.cell(row=hr, column=15, value=car)
            ws.cell(row=hr, column=16, value="5-lap average")
            for j, l in enumerate(valid, start=1):
                ws.cell(row=hr + j, column=14, value=j)
                ws.cell(row=hr + j, column=15, value=f"='All Laps'!H{l['row']}").number_format = LAPTIME
                ws.cell(row=hr + j, column=16, value=f"=AVERAGE(O{hr + max(1, j - 4)}:O{hr + j})").number_format = LAPTIME
            ws.cell(row=hr, column=17, value="Sector")
            ws.cell(row=hr, column=18, value="Avg time lost (s)")
            for k, col in enumerate("IJK", start=1):
                ws.cell(row=hr + k, column=17, value=f"Sector {k}")
                ws.cell(row=hr + k, column=18, value=f'=IFERROR(AVERAGEIFS({L(col)},{mv})-_xlfn.MINIFS({L(col)},{mv}),0)')
            for col in "NOPQR":
                ws.column_dimensions[col].hidden = True
            lo, hi = time_range([l["time"] for l in valid])
            ch = line_chart(ws, f"A{chart_row}", f"{car} — every valid lap (lower = faster)",
                            Reference(ws, min_col=14, min_row=hr + 1, max_row=hr + len(valid)),
                            Reference(ws, min_col=15, min_row=hr, max_row=hr + len(valid)), dark, lo, hi, "m:ss.0",
                            width=17)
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
            if any(l["s"][0] is not None for l in valid):
                bar_chart(ws, f"H{chart_row}", "Where you lose time: avg sector vs your best (s)",
                          Reference(ws, min_col=17, min_row=hr + 1, max_row=hr + 3),
                          Reference(ws, min_col=18, min_row=hr, max_row=hr + 3), ["EA580C"], width=12, yfmt="0.00",
                          ymin=0)
            lt = chart_row + 17

        section(ws, lt, "Every Lap", dark)
        table_header(ws, lt + 1, ["Date", "Session Type", "Lap", "Lap Time", "Sector 1", "Sector 2", "Sector 3",
                                  "Valid?", "Why Invalid", "Gap to Your Best (s)", "Note"], dark)
        src = ["B", "D", "G", "H", "I", "J", "K", "L", "M", "N", "O"]
        fm = ["mmm d, yyyy", None, "0", LAPTIME, "0.000", "0.000", "0.000", None, None, GAP, None]
        r = lt + 2
        for l in combo_laps:
            for ci, (col, fmt_) in enumerate(zip(src, fm), start=1):
                if col in ("I", "J", "K", "M", "N", "O"):  # may be blank: show blank, not 0
                    ref = f"=IF('All Laps'!{col}{l['row']}=\"\",\"\",'All Laps'!{col}{l['row']})"
                else:
                    ref = f"='All Laps'!{col}{l['row']}"
                c = ws.cell(row=r, column=ci, value=ref)
                c.font, c.border, c.alignment = f(size=10), BOX, Alignment(horizontal="center")
                if fmt_:
                    c.number_format = fmt_
                if l["note"] == "★ Current record":
                    c.fill, c.font = PURPLE, f(size=10, bold=True)
                elif l["note"] == "Fastest lap":
                    c.fill, c.font = GREEN, f(size=10, bold=True)
                elif (r - lt) % 2:
                    c.fill = BAND
                if l["valid"] == "Invalid":
                    c.font = f(size=10, italic=True, color="9AA0A6")
            r += 1
        if combo_laps:
            gap_scale(ws, f"J{lt + 2}:J{r - 1}")
        return r - 1

    for trk in tracks:
        name = names(f"Track - {next(s['track_short'] for s in sessions if s['track'] == trk)}")
        ws = wb.create_sheet(name)
        track_sheet[trk] = name
        page_title(ws, trk, "Every car you've driven at this track — one section per car, fastest car first.",
                   TRACK_COLOR[0])
        tm = f'{L("F")},"{trk}"'
        tile_band(ws, 4, "THIS TRACK", *TRACK_COLOR, [
            ("Fastest Lap (any car)", f'={nonzero(f"_xlfn.MINIFS({L(chr(72))},{tm},{L(chr(76))},{chr(34)}Valid{chr(34)})")}',
             LAPTIME),
            ("Cars Driven", f'=COUNTIFS(Records!$C${FIRST}:$C${REC_LAST},"{trk}")', "0"),
            ("Laps Driven", f"=COUNTIFS({tm})", "0"),
            ("Valid Laps", f'=IFERROR(COUNTIFS({tm},{L("L")},"Valid")/COUNTIFS({tm}),"—")', "0%"),
            ("Sessions", f'=COUNTIFS({SC("F")},"{trk}")', "0"),
            ("Last Visit", f'=_xlfn.MAXIFS({SC("B")},{SC("F")},"{trk}")', "mmm d"),
        ])
        keys_here = sorted([k for k in rec_keys if k[1] == trk],
                           key=lambda k: (records[k] is None, records[k] or 0))
        top = 8
        for key in keys_here:
            top = car_section(ws, top, key) + 3
        ws.freeze_panes = "A4"

    # ---------------------------------------------------------------- series pages
    series_sheet = {}
    series_of = lambda rc: rc.get("series") or rc["s"].get("series") or "Official race"
    series_list = []
    for rc in races:
        if series_of(rc) not in series_list:
            series_list.append(series_of(rc))
    for series in series_list:
        dark, light = SERIES_COLOR
        rows_here = [rc for rc in races if series_of(rc) == series]
        name = names(f"Series - {series}")
        ws = wb.create_sheet(name)
        series_sheet[series] = name
        page_title(ws, series, f"Official series ({rows_here[0]['s']['category']}) — every race you've run in it.",
                   dark)
        ws.column_dimensions["B"].width = 27
        ws.column_dimensions["C"].width = 22
        ws.column_dimensions["M"].width = 15
        crit = f'{RC("D")},"{series}"'
        tile_band(ws, 4, "SERIES TOTALS", dark, light, [
            ("Races", f"=COUNTIFS({crit})", "0"),
            ("Best Finish", f'={nonzero(f"_xlfn.MINIFS({RC(chr(73))},{crit})")}', "0"),
            ("Avg Finish", f'=IFERROR(AVERAGEIFS({RC("I")},{crit}),"—")', "0.0"),
            ("Avg Strength of Field", f'=IFERROR(AVERAGEIFS({RC("G")},{crit}),"—")', "#,##0"),
            ("iRating Gained", f"=SUMIFS({RC('N')},{crit})", '+#,##0;-#,##0;0'),
            ("Avg Incidents", f'=IFERROR(AVERAGEIFS({RC("K")},{crit}),"—")', "0.0"),
        ])
        section(ws, 8, "Races", dark)
        table_header(ws, 9, ["Date", "Track", "Car", "Strength of Field", "Qualified", "Finished", "Places Gained",
                             "Incidents", "iRating Change", "SR Change", "Your Best Lap", "Race Fastest Lap",
                             "Fastest Lap By", "Your Gap to Fastest (s)"], dark)
        src = ["A", "F", "E", "G", "H", "I", "J", "K", "N", "S", "T", "U", "V", "Z"]
        fm = ["mmm d, yyyy", None, None, "#,##0", "0", "0", '+0;-0;0', "0", '+0;-0;0', '+0.00;-0.00;0.00',
              LAPTIME, LAPTIME, None, GAP]
        r = 10
        for rc in rows_here:
            rr = race_row_of[rc["session_id"]]
            for ci, (col, fmt_) in enumerate(zip(src, fm), start=1):
                c = ws.cell(row=r, column=ci, value=f'=IF(Races!{col}{rr}="","",Races!{col}{rr})')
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
            ws.conditional_formatting.add(f"F10:F{end}", FormulaRule(formula=[f"F10={pos}"], fill=fill(color),
                                                                     font=Font(bold=True)))
        # hidden chart data, columns P:V
        ws.cell(row=9, column=16, value="Race")
        ws.cell(row=9, column=17, value="iRating")
        ws.cell(row=10, column=16, value="Start")
        ws.cell(row=10, column=17, value=rows_here[0].get("ir_before"))
        for j, rc in enumerate(rows_here, start=1):
            rr = race_row_of[rc["session_id"]]
            ws.cell(row=10 + j, column=16, value=f"{rc['s']['day']:%b %d}")
            ws.cell(row=10 + j, column=17, value=f'=IF(Races!M{rr}="",NA(),Races!M{rr})')
        for ci, h in enumerate(["Race", "Qualified", "Finished", "Gap to fastest lap (s)"], start=19):
            ws.cell(row=9, column=ci, value=h)
        for j, rc in enumerate(rows_here, start=1):
            rr = race_row_of[rc["session_id"]]
            ws.cell(row=9 + j, column=19, value=f"{rc['s']['day']:%b %d}")
            ws.cell(row=9 + j, column=20, value=f"=Races!H{rr}")
            ws.cell(row=9 + j, column=21, value=f"=Races!I{rr}")
            ws.cell(row=9 + j, column=22, value=f'=IF(Races!Z{rr}="",0,Races!Z{rr})')
        for col in "PQRSTUV":
            ws.column_dimensions[col].hidden = True
        n = len(rows_here)
        irs = [v for rc in rows_here for v in (rc.get("ir_before"), rc.get("ir_after")) if v]
        if irs:
            line_chart(ws, f"A{end + 2}", "iRating through this series",
                       Reference(ws, min_col=16, min_row=10, max_row=10 + n),
                       Reference(ws, min_col=17, min_row=9, max_row=10 + n), dark,
                       (min(irs) // 50) * 50 - 50, (max(irs) // 50) * 50 + 100, width=17)
        bar_chart(ws, f"G{end + 2}", "Started vs finished (lower = better)",
                  Reference(ws, min_col=19, min_row=10, max_row=9 + n),
                  Reference(ws, min_col=20, max_col=21, min_row=9, max_row=9 + n), ["94A3B8", dark], width=13, ymin=0)
        bar_chart(ws, f"A{end + 19}", "Your gap to the race's fastest lap (s) — shorter = closer to the front",
                  Reference(ws, min_col=19, min_row=10, max_row=9 + n),
                  Reference(ws, min_col=22, min_row=9, max_row=9 + n), ["B91C1C"], width=17, yfmt="0.0", ymin=0)
        ws.freeze_panes = "A4"

    # ---------------------------------------------------------------- links
    ws = wb["Records"]
    for key in rec_keys:
        link(ws.cell(row=rec_row[key], column=2), track_sheet[key[1]], "1D4ED8", combo_anchor[key])
        link(ws.cell(row=rec_row[key], column=3), track_sheet[key[1]], "0F766E")
    ws = wb["Races"]
    for i, rc in enumerate(races):
        link(ws.cell(row=FIRST + i, column=4), series_sheet[series_of(rc)], "B45309")

    ws = dash
    items = [(n, TRACK_COLOR) for n in track_sheet.values()] + [(n, SERIES_COLOR) for n in series_sheet.values()]
    if items:
        ws.merge_cells(start_row=jump_row, start_column=1, end_row=jump_row, end_column=12)
        b = ws.cell(row=jump_row, column=1, value="JUMP TO A PAGE")
        b.font = f(bold=True, size=11, color="FFFFFF")
        b.fill = fill(NAVY)
        b.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        for i, (n, colors) in enumerate(items):
            rr, cc = jump_row + 1 + i // 4, 1 + (i % 4) * 3
            ws.merge_cells(start_row=rr, start_column=cc, end_row=rr, end_column=cc + 2)
            c = ws.cell(row=rr, column=cc, value=n)
            link(c, n, colors[0])
            c.alignment = Alignment(horizontal="center", vertical="center")
            for k in range(3):
                ws.cell(row=rr, column=cc + k).fill = fill(colors[1])
            ws.row_dimensions[rr].height = 20
    chart_top = jump_row + 2 + (len(items) + 3) // 4

    # ---------------------------------------------------------------- dashboard charts
    limit = config.DASHBOARD_CHART_ITEMS
    H = chart_top + 3 * 17 + 3          # chart data lives below the charts
    ws.cell(row=H, column=1, value="Chart data (fills in automatically)").font = f(bold=True, size=10, color="5F6B7A")
    slots = [f"{c}{chart_top + 17 * k}" for k in range(3) for c in ("A", "G")]
    next_col = [1]

    def small(r, c, value, fm=None, bold=False):
        cell = ws.cell(row=r, column=c, value=value)
        cell.font = f(size=9, color="5F6B7A", bold=bold)
        if fm:
            cell.number_format = fm

    def table(headers, rows, fmts):
        c0 = next_col[0]
        for k, h in enumerate(headers):
            small(H + 1, c0 + k, h, bold=True)
        for j, row_vals in enumerate(rows):
            for k, (v, fm) in enumerate(zip(row_vals, fmts)):
                small(H + 2 + j, c0 + k, v, fm)
        next_col[0] += len(headers) + 1
        return c0

    charts = []
    for cat in dash_cats:
        cat_races = [rc for rc in races if rc["s"]["category"] == cat and rc.get("ir_before") and rc.get("ir_after")]
        if not cat_races:
            continue
        rows_ = [("Start", cat_races[0]["ir_before"])] + [
            (f"{rc['s']['day']:%b %d}", f'=Races!M{race_row_of[rc["session_id"]]}') for rc in cat_races]
        c0 = table(["Race", f"{cat} iRating"], rows_, [None, "0"])
        vals = [v for rc in cat_races for v in (rc.get("ir_before"), rc.get("ir_after")) if v]
        charts.append(lambda a, c0=c0, n=len(rows_), cat=cat, vals=vals: line_chart(
            ws, a, f"{cat} iRating", Reference(ws, min_col=c0, min_row=H + 2, max_row=H + 1 + n),
            Reference(ws, min_col=c0 + 1, min_row=H + 1, max_row=H + 1 + n), cat_colors(cat)[0],
            (min(vals) // 50) * 50 - 50, (max(vals) // 50) * 50 + 100))

    if laps:
        days = sorted({l["date"] for l in laps})[-limit:]
        lap_cats = [c for c in dash_cats if any(l["cat"] == c for l in laps)]
        rows_ = [[f"{d:%b %d}"] + [f'=COUNTIFS({L("B")},DATE({d.year},{d.month},{d.day}),{L("C")},"{c}")'
                                   for c in lap_cats] for d in days]
        c0 = table(["Day"] + lap_cats, rows_, [None] + ["0"] * len(lap_cats))
        charts.append(lambda a, c0=c0, n=len(days), k=len(lap_cats), cats=lap_cats: bar_chart(
            ws, a, "Laps driven per day", Reference(ws, min_col=c0, min_row=H + 2, max_row=H + 1 + n),
            Reference(ws, min_col=c0 + 1, max_col=c0 + k, min_row=H + 1, max_row=H + 1 + n),
            [cat_colors(c)[0] for c in cats], width=13.2, stacked=True))

        recent = sessions[-limit:]
        rows_ = [(f"{s['day']:%b %d} {s['car_short']}", f'=IFERROR(Sessions!H{s["row"]}/Sessions!G{s["row"]},0)')
                 for s in recent]
        c0 = table(["Session", "Valid laps"], rows_, [None, "0%"])
        charts.append(lambda a, c0=c0, n=len(recent): bar_chart(
            ws, a, "Clean driving: % of laps that were valid, per session",
            Reference(ws, min_col=c0, min_row=H + 2, max_row=H + 1 + n),
            Reference(ws, min_col=c0 + 1, min_row=H + 1, max_row=H + 1 + n), ["0F766E"], width=13.2, yfmt="0%",
            ymin=0, ymax=1))

    if races:
        recent = races[-limit:]
        rows_ = [(f"{rc['s']['day']:%b %d} {series_of(rc)}",
                  f'=IF(Races!Z{race_row_of[rc["session_id"]]}="",0,Races!Z{race_row_of[rc["session_id"]]})')
                 for rc in recent]
        c0 = table(["Race", "Gap (s)"], rows_, [None, "0.000"])
        charts.append(lambda a, c0=c0, n=len(recent): bar_chart(
            ws, a, "Race pace: your gap to the fastest lap (s)",
            Reference(ws, min_col=c0, min_row=H + 2, max_row=H + 1 + n),
            Reference(ws, min_col=c0 + 1, min_row=H + 1, max_row=H + 1 + n), ["B91C1C"], width=13.2, yfmt="0.0",
            ymin=0))

    for anchor, make in zip(slots, charts):
        make(anchor)

    # tab order: overview first, the long lap list after the summary tabs
    front = ["Dashboard", "Laps", "Sessions", "Races", "Records", "All Laps"]
    wb._sheets.sort(key=lambda sh: front.index(sh.title) if sh.title in front else len(front))
    wb.active = 0
    wb.save(path)
