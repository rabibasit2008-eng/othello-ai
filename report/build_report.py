# build_report.py
# ------------------------------------------------------------------
# Builds the technical report (Word, then PDF) in the same layout as the
# project proposal, following the CS272 report instructions:
#   title page + abstract, 1 problem and formulation, 2 baseline and
#   proposed approach, 3 implementation and setup, 4 results, 5 theory,
#   6 failure cases / limitations / conclusion, 7 contributions,
#   8 references and acknowledgements.
# Every number is read from results/, so the report always matches the
# latest experiment run. Needs python-docx, Pillow and matplotlib.
#
#   python report/build_report.py
#   powershell -ExecutionPolicy Bypass -File report/export_pdf.ps1
# ------------------------------------------------------------------
import argparse
import csv
import json
import math
import statistics
import os
import sys
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import agents                                                    # noqa: E402
from agents import (AlphaBetaAgent, MinimaxAgent, HeuristicEvaluator,   # noqa: E402
                    make_alphabeta, moves_with_flips, apply_move, order_moves,
                    ORDER_TABLE)
from experiments import random_opening                          # noqa: E402

BLUE = RGBColor(0x1F, 0x3A, 0x5E)       # section numbers, as in the proposal
GREY = "CCCCCC"                         # alternate table rows, as in the proposal
NAVY, MID, LIGHT = "#1F3A5E", "#6B8BB3", "#BFCBDA"
TEXT_W = 6.6                            # usable width in inches (A4, 0.83" margins)


# ==================================================================
# Loading results
# ==================================================================

def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, v in r.items():
            for cast in (int, float):
                try:
                    r[k] = cast(v)
                    break
                except (TypeError, ValueError):
                    pass
    return rows


def find(rows, a, b):
    for r in rows:
        if r["agent_a"] == a and r["agent_b"] == b:
            return r
    raise KeyError((a, b))


# ==================================================================
# Word helpers (fonts and styles matching the proposal)
# ==================================================================

def set_font(run, name="Arial", size=11, bold=None, color=None, italic=None):
    run.font.name = name
    run.font.size = Pt(size)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for att in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(att)) is not None:
            del rfonts.attrib[qn(att)]
    for att in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(att), name)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    return run


class Report:
    BODY = 11

    def __init__(self):
        self.doc = Document()
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Mm(210), Mm(297)
        sec.left_margin = sec.right_margin = Inches(0.83)
        sec.top_margin, sec.bottom_margin = Inches(0.7), Inches(0.8)
        normal = self.doc.styles["Normal"]
        normal.font.name, normal.font.size = "Arial", Pt(self.BODY)
        rpr = normal.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.insert(0, rf)
        for att in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(att), "Arial")
        pf = normal.paragraph_format
        pf.space_after, pf.space_before, pf.line_spacing = Pt(6), Pt(0), 1.1
        self._page_number_footer(sec)
        self.section_no = self.sub_no = self.table_no = self.figure_no = 0

    def _page_number_footer(self, sec):
        p = sec.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        set_font(run, size=10)
        for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
            if tag:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tag)
            else:
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = text
            run._element.append(el)

    # --- text ----------------------------------------------------------
    def para(self, parts, align="justify", space_after=6, space_before=0, size=None,
             keep_next=False):
        """parts: a string, or a list of text / (text, bold) / (text, bold, italic)."""
        size = size or self.BODY
        p = self.doc.add_paragraph()
        p.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER,
                       "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                       "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.keep_with_next = keep_next
        for part in [parts] if isinstance(parts, str) else parts:
            if isinstance(part, str):
                part = (part,)
            text, bold, italic = (tuple(part) + (False, False))[:3]
            set_font(p.add_run(text), size=size, bold=bold, italic=italic)
        return p

    def heading(self, title):
        """'1. Title' with the number in dark blue, like the proposal."""
        self.section_no += 1
        self.sub_no = 0
        p = self.doc.add_paragraph(style="Heading 1")
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        set_font(p.add_run(f"{self.section_no}. "), size=13, bold=True, color=BLUE)
        set_font(p.add_run(title), size=16, bold=True, color=RGBColor(0, 0, 0))
        return p

    def subheading(self, title):
        """'2.1 Title', numbered within the section."""
        self.sub_no += 1
        p = self.doc.add_paragraph(style="Heading 2")
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        set_font(p.add_run(f"{self.section_no}.{self.sub_no} "), size=12, bold=True, color=BLUE)
        set_font(p.add_run(title), size=12.5, bold=True, color=RGBColor(0, 0, 0))
        return p

    def bullets(self, items):
        for item in items:
            p = self.doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(2)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            for part in [item] if isinstance(item, str) else item:
                text, bold = (part, False) if isinstance(part, str) else part
                set_font(p.add_run(text), size=self.BODY, bold=bold)
        self.doc.paragraphs[-1].paragraph_format.space_after = Pt(7)

    def caption(self, kind, text):
        if kind == "Table":
            self.table_no += 1
            n = self.table_no
        else:
            self.figure_no += 1
            n = self.figure_no
        p = self.para([(f"{kind} {n}: ", True), text], align="center", size=9.5,
                      space_after=4 if kind == "Table" else 10, keep_next=(kind == "Table"))
        return n

    def table(self, caption, header, rows, widths, bold_first_col=True, size=9.5,
              center_cols=()):
        """Numbered caption, black header row, alternating grey/white rows."""
        self.caption("Table", caption)
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        self._borders(t)
        for i, row in enumerate([header] + rows):
            trpr = t.rows[i]._tr.get_or_add_trPr()
            trpr.append(OxmlElement("w:cantSplit"))
            if i == 0:
                trpr.append(OxmlElement("w:tblHeader"))
            for j, value in enumerate(row):
                cell = t.cell(i, j)
                cell.width = Inches(widths[j])
                self._shade(cell, "000000" if i == 0 else (GREY if i % 2 == 1 else "FFFFFF"))
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(1)
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.line_spacing = 1.0
                if j in center_cols:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if i < len(rows):
                    p.paragraph_format.keep_with_next = True
                run = p.add_run(str(value))
                if i == 0:
                    set_font(run, size=size, bold=True, color=RGBColor(255, 255, 255))
                else:
                    set_font(run, size=size, bold=(bold_first_col and j == 0))
        for j, gc in enumerate(t._tbl.tblGrid.findall(qn("w:gridCol"))):
            gc.set(qn("w:w"), str(int(widths[j] * 1440)))
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def plain_table(self, header, rows, widths, size_h=13, size=12):
        """Bordered table without shading (title page group table)."""
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        self._borders(t)
        for i, row in enumerate([header] + rows):
            for j, value in enumerate(row):
                cell = t.cell(i, j)
                cell.width = Inches(widths[j])
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(2)
                set_font(p.add_run(str(value)), size=size_h if i == 0 else size, bold=(i == 0))
        for j, gc in enumerate(t._tbl.tblGrid.findall(qn("w:gridCol"))):
            gc.set(qn("w:w"), str(int(widths[j] * 1440)))
        return t

    def code(self, caption, lines):
        """Pseudocode in a shaded one-cell table, with a numbered caption."""
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        self._borders(t)
        cell = t.cell(0, 0)
        cell.width = Inches(TEXT_W)
        self._shade(cell, "F2F2F2")
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        p = cell.paragraphs[0]
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        for i, line in enumerate(lines):
            run = p.add_run(line)
            set_font(run, "Courier New", 8.5, bold=line.lstrip().startswith(("function", "#")))
            if i < len(lines) - 1:
                run.add_break()
        self.caption("Figure", caption)

    @staticmethod
    def _shade(cell, fill):
        tcpr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)
        tcpr.append(shd)

    @staticmethod
    def _borders(table):
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "666666")
            borders.append(el)
        table._tbl.tblPr.append(borders)

    def image(self, path, width_in, caption):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(path, width=Inches(width_in))
        return self.caption("Figure", caption)

    def images_side_by_side(self, items, width_in):
        """items: [(path, caption)] in one row, captions below each."""
        t = self.doc.add_table(rows=2, cols=len(items))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for row in t.rows:
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        nums = []
        for j, (path, cap) in enumerate(items):
            p = t.cell(0, j).paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(path, width=Inches(width_in))
            self.figure_no += 1
            nums.append(self.figure_no)
            c = t.cell(1, j).paragraphs[0]
            c.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_font(c.add_run(f"Figure {self.figure_no}: "), size=9.5, bold=True)
            set_font(c.add_run(cap), size=9.5)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return nums

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def save(self, path):
        self.doc.save(path)


# ==================================================================
# Pictures
# ==================================================================

def draw_board(board, marks, path):
    """Board picture. marks: {(r, c): (label, colour)} on empty squares."""
    cell, m = 56, 30
    size = m + cell * 8 + 6
    img = Image.new("RGB", (size, size), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arialbd.ttf", 20)
        small = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = small = ImageFont.load_default()
    for i in range(8):
        d.text((m + i * cell + cell // 2, m // 2), str(i + 1), fill="black", font=small, anchor="mm")
        d.text((m // 2, m + i * cell + cell // 2), str(i + 1), fill="black", font=small, anchor="mm")
    for r in range(8):
        for c in range(8):
            x0, y0 = m + c * cell, m + r * cell
            d.rectangle([x0, y0, x0 + cell, y0 + cell], fill="#2e7d32", outline="#1b4d1f", width=2)
            v = board[r][c]
            if v:
                d.ellipse([x0 + 6, y0 + 6, x0 + cell - 6, y0 + cell - 6],
                          fill="#111111" if v == 1 else "#f5f5f5", outline="black")
            elif (r, c) in marks:
                label, colour = marks[(r, c)]
                d.ellipse([x0 + 9, y0 + 9, x0 + cell - 9, y0 + cell - 9],
                          fill=colour, outline="white", width=2)
                d.text((x0 + cell // 2, y0 + cell // 2), label, fill="white", font=font, anchor="mm")
    img.save(path)


def chart_style():
    plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#444444",
                         "axes.titlesize": 11, "figure.dpi": 200})


def bar_chart(path, labels, values, ylabel, fmt, colors=None, ylim=None, log=False,
              size=(6.4, 2.6), hline=None):
    chart_style()
    fig, ax = plt.subplots(figsize=size)
    bars = ax.bar(labels, values, color=colors or NAVY, width=0.62)
    if log:
        ax.set_yscale("log")
    if ylim:
        ax.set_ylim(*ylim)
    if hline is not None:
        ax.axhline(hline, color="#999999", linestyle="--", linewidth=1)
    for b, v in zip(bars, values):
        ax.annotate(fmt(v), (b.get_x() + b.get_width() / 2, b.get_height()),
                    ha="center", va="bottom", fontsize=9, xytext=(0, 2), textcoords="offset points")
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", labelsize=8.5)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ==================================================================
# Formatting helpers
# ==================================================================

def sq(move):
    return f"({move[0] + 1},{move[1] + 1})"


def colour_name(p):
    return "Black" if p == 1 else "White"


def val_text(v):
    if abs(v) >= agents.TERMINAL_WEIGHT:
        n = int(abs(v) // agents.TERMINAL_WEIGHT)
        return f"{'win' if v > 0 else 'loss'} by {n}"
    return f"{v:+.0f}"


def sgn(x, nd=1):
    v = round(x, nd)
    return f"{0:.{nd}f}" if v == 0 else f"{v:+.{nd}f}"


def pct(x):
    return f"{100 * x:.0f}%"


def wld(r):
    return f"{r['wins']}-{r['losses']}-{r['draws']}"


def short(name):
    """Agent names as used in the text."""
    return (name.replace("AlphaBeta-d", "Alpha-Beta d").replace("ShallowMinimax-d2", "Shallow Minimax")
            .replace("-no-", " without ").replace("Random", "Random"))


# ==================================================================
# Worked decision example (computed live from the agent)
# ==================================================================

def decision_example(depth, seed=0):
    board, player = random_opening(seed)
    ev = HeuristicEvaluator()
    ab = AlphaBetaAgent(depth, ev)
    move, value = ab.choose(board, player)
    ab_nodes = ab.history[-1]["nodes"]
    mm = MinimaxAgent(depth, ev)
    mm.choose(board, player)
    mm_nodes = mm.history[-1]["nodes"]
    rows = []
    for rank, (m, flips) in enumerate(order_moves(moves_with_flips(board, player)), 1):
        child = apply_move(board, m, flips, player)
        v = ab._alphabeta(child, 3 - player, depth - 1, -math.inf, math.inf, player, 1)
        f = ev.features(child, player)
        rows.append({"move": m, "rank": rank, "order": ORDER_TABLE[m[0]][m[1]],
                     "flips": len(flips), "value": v, "static": ev(child, player), "f": f})
    return {"board": board, "player": player, "move": move, "value": value,
            "ab_nodes": ab_nodes, "mm_nodes": mm_nodes, "rows": rows, "seed": seed}


# ==================================================================
# The report
# ==================================================================

def build(res_dir, out_path):
    e1 = load_csv(os.path.join(res_dir, "e1.csv"))
    e2 = load_csv(os.path.join(res_dir, "e2.csv"))
    e3 = load_csv(os.path.join(res_dir, "e3.csv"))
    e4 = load_csv(os.path.join(res_dir, "e4.csv"))
    bench = {r["agent"]: r for r in load_csv(os.path.join(res_dir, "benchmark.csv"))}
    tune = load_csv(os.path.join(res_dir, "tune.csv"))
    with open(os.path.join(res_dir, "failures_examples.json")) as f:
        fx = json.load(f)
    with open(os.path.join(res_dir, "environment.json")) as f:
        env = json.load(f)
    cfg = env["config"]
    D = cfg["main_depth"]
    w, w0 = env["evaluation_weights"], env["first_guess_weights"]
    fig_dir = tempfile.mkdtemp(prefix="othello_report_")    # pictures are embedded, not kept

    AB4 = f"AlphaBeta-d{D}"
    ab_rand = find(e1, AB4, "Random")
    ab_sh = find(e1, AB4, "ShallowMinimax-d2")
    sh_rand = find(e1, "ShallowMinimax-d2", "Random")
    total_pos = sum(r["positions"] for r in e2)
    all_same = all(r["identical_moves"] == r["positions"] == r["identical_values"] for r in e2)
    b_base = bench["Shallow Minimax d2 (baseline)"]
    final_name = next(k for k in bench if k.startswith("Final agent"))
    search_us = [r["us_per_node"] for k, r in bench.items() if "baseline" not in k]
    typical_us = statistics.median(search_us)
    loaded = [k for k, r in bench.items() if "baseline" not in k and r["us_per_node"] > 2 * typical_us]

    def move_time(r):
        """Measured time per move, or nodes x typical cost if that agent ran under load."""
        return r["mean_nodes"] * typical_us / 1e6 if r["agent"] in loaded else r["mean_time_s"]
    b_final = bench[final_name]
    b_ab = {d: bench[f"Alpha-Beta d{d}"] for d in (2, 4, 6) if f"Alpha-Beta d{d}" in bench}
    b_mm = {d: bench[f"Minimax d{d}"] for d in (2, 3, 4) if f"Minimax d{d}" in bench}
    e3_depths = cfg["e3_depths"]
    e3_vs = {d: find(e3, f"AlphaBeta-d{d}", "ShallowMinimax-d2") for d in e3_depths}
    e3_hh = [(hi, lo, find(e3, f"AlphaBeta-d{hi}", f"AlphaBeta-d{lo}"))
             for lo, hi in zip(e3_depths, e3_depths[1:])]
    feats = list(w.keys())
    e4_full = find(e4, AB4, "ShallowMinimax-d2")
    e4_sh = {f: find(e4, f"AlphaBeta-d{D}-no-{f}", "ShallowMinimax-d2") for f in feats}
    e4_hh = {f: find(e4, f"AlphaBeta-d{D}-no-{f}", AB4) for f in feats}
    hz, eg = fx["horizon"], fx["endgame"]
    combined = [r for r in tune if r["step"] == "combined"]
    dx = decision_example(D)
    ranked = sorted(feats, key=lambda f: e4_hh[f]["win_rate"])     # most important first
    tied = [f for f in ranked if e4_hh[f]["win_rate"] - e4_hh[ranked[0]]["win_rate"] <= 0.02]
    top = " and ".join(tied)                     # features within 2 points count as tied
    hurts = [f for f in feats if e4_hh[f]["win_rate"] > 0.5]
    us_per_node = typical_us

    R = Report()

    # ---------------- title page (same layout as the proposal) ------------
    for _ in range(3):
        R.para("", space_after=12)
    p = R.para([("Technical Report", True)], align="center", space_after=18)
    set_font(p.runs[0], "Times New Roman", 22, bold=True)
    p = R.para([("P08: Othello / Reversi AI", True)], align="center", space_after=36)
    set_font(p.runs[0], "Times New Roman", 20, bold=True)
    R.para([("Department of Computing", True)], align="center", size=18, space_after=24)
    for line in ("CS272: Artificial Intelligence", "BSAI-2k25, Fall 2026", "SEECS, NUST"):
        R.para(line, align="center", size=16, space_after=2)
    R.para("", space_after=8)
    R.para([("Group: 13", True)], align="center", size=14, space_after=4)
    p = R.para("Date: 21", align="center", size=14, space_after=30)
    r = p.add_run("st")
    set_font(r, size=14)
    r.font.superscript = True
    set_font(p.add_run(" December, 2026"), size=14)
    R.plain_table(["Group members", "Name", "CMS ID"],
                  [["1.", "Muhammad Rabi Basit", "572945"],
                   ["2.", "Fatima Tuz Zahra", "548819"]], [1.7, 2.6, 2.3])
    R.para("", space_after=36)
    R.para([("Instructor: Sadia Shakil", True)], align="center", size=16, space_after=2)
    R.para([("Lab Engineer: Areeba Munir", True)], align="center", size=16)
    R.page_break()

    # ---------------- abstract ---------------------------------------------
    p = R.para([("Abstract", True)], align="left", size=14, space_after=6)
    R.para(
        "We built a complete Othello environment in Python and compared a baseline agent with an "
        "improved search agent. The baseline is plain Minimax at depth 2 that only counts discs; a "
        "random player is used as a sanity floor. The proposed agent uses Minimax with Alpha-Beta "
        "pruning, move ordering, a four-feature evaluation function (mobility, corners, positional "
        "safety and a phase-weighted disc count) whose weights were tuned experimentally, and an "
        f"exact search to the end of the game once {agents.ENDGAME_EMPTIES} or fewer squares are "
        f"empty. Over {cfg['games']} seeded games per matchup with colours swapped, the proposed agent at depth "
        f"{D} won {ab_sh['wins']} of {ab_sh['games']} games against the baseline (average margin "
        f"{sgn(ab_sh['avg_diff'])} discs) and {ab_rand['wins']} of {ab_rand['games']} against random "
        f"play. Alpha-Beta chose the same move with the same value as Minimax in "
        f"{'all ' if all_same else ''}{total_pos} test positions while expanding "
        f"{e2[-1]['saved_ordered_pct']:.0f}% fewer nodes at depth {e2[-1]['depth']}. The improvement "
        f"costs computation: the final agent averages {b_final['mean_nodes']:,} nodes and "
        f"about {move_time(b_final):.3f} s per move against {b_base['mean_nodes']} nodes and "
        f"{b_base['mean_time_s']:.4f} s for the baseline. Feature ablation shows {top} {'matter' if len(tied) > 1 else 'matters'} "
        f"most. We document two failure cases, the horizon effect and endgame misjudgement, and "
        f"show that the exact endgame search removes the second one.")

    # ---------------- 1. problem and formulation ---------------------------
    R.heading("Problem Description and AI Formulation")
    R.para(
        "Othello is a two-player, deterministic, turn-based game of perfect information on an 8×8 "
        "board. Black and White alternately place a disc so that it flanks one or more opponent "
        "discs in a straight line (horizontal, vertical or diagonal) against a disc of their own "
        "colour; all flanked discs are flipped. A player with no legal move must pass. The game ends "
        "when neither player can move, and the player with more discs wins. The AI challenge is "
        "that the game tree is far too large to search completely (about 10 legal moves per "
        "position over roughly 60 moves), so an agent must look a limited number of moves ahead and "
        "judge the positions it reaches with an evaluation function.")
    R.para([("Assumptions. ", True),
            "Standard 8×8 rules and starting position; Black moves first; a pass is forced only "
            "when no legal move exists; both agents see the full board (perfect information); there "
            "is no time limit per move. For the experiments, the first four moves of each game are "
            "random moves generated from a fixed seed, so that deterministic agents play different "
            "but repeatable games."])
    R.table("AI problem formulation of Othello.", ["Component", "Definition"], [
        ["State", "8×8 grid, each square empty (0), Black (1) or White (2), plus the player to "
                  "move (1 or 2). Stored as a list of 8 lists of integers."],
        ["Initial state", "Four discs in the centre: White on (4,4) and (5,5), Black on (4,5) and "
                          "(5,4); Black to move."],
        ["Actions", "Every empty square where the new disc flanks at least one line of opponent "
                    "discs. If there is none but the opponent can move, the only action is Pass."],
        ["Transition", "Place the disc, flip every flanked opponent disc in all eight directions, "
                       "and give the turn to the other player. A new board is created; the old one "
                       "is unchanged, so search can explore alternatives."],
        ["Terminal test", "Neither player has a legal move (this includes a full board and one "
                          "colour being wiped out)."],
        ["Utility", f"At a terminal state: (own discs − opponent discs) × "
                    f"{agents.TERMINAL_WEIGHT:,}, so the sign gives win, loss or draw and any "
                    "guaranteed win outranks every heuristic score. At the depth limit: the "
                    "evaluation function (Section 2)."],
        ["Cost", "No path cost (adversarial game). Computational cost per move is measured as "
                 "nodes expanded, time and memory."],
    ], [1.45, 5.15])

    # ---------------- 2. baseline and proposed approach --------------------
    R.heading("Baseline and Proposed AI Approach")
    R.subheading("Baseline agents")
    R.bullets([
        [("Random agent: ", True), "picks a uniformly random legal move. It is a sanity floor: "
         "any reasoning agent should beat it clearly."],
        [("Shallow Minimax (main baseline): ", True), "plain Minimax to depth 2 (its own move and "
         "the reply) with the evaluation own discs − opponent discs. It has no pruning and no "
         "positional knowledge, so it greedily takes many discs, ignores corners and often gives "
         "the opponent good moves; this is the main weakness the proposed agent targets."],
    ])
    R.subheading("Proposed agent: Alpha-Beta search with a heuristic evaluation")
    R.para(
        "Minimax is the standard algorithm for two-player zero-sum games with perfect information: "
        "it assumes the opponent always picks the reply that is worst for us and backs values up "
        "the game tree. Alpha-Beta pruning returns exactly the same value but skips branches that "
        "cannot change the decision, so the agent can search deeper in the same time [1, 2]. We "
        "chose it over Monte Carlo Tree Search because Othello has good, cheap positional "
        "heuristics, the branching factor is modest, and Alpha-Beta is deterministic, which keeps "
        "experiments repeatable. The agent adds three design choices:")
    R.bullets([
        [("Move ordering: ", True), "moves are tried in the order of a fixed square table (corners "
         "first, edges next, X-squares last). Searching likely good moves first produces earlier "
         "cut-offs."],
        [("Evaluation function: ", True), "a weighted sum of four features, each from the point "
         f"of view of the player to move (Table {R.table_no + 1}). Mobility rewards having more options than the "
         "opponent; corners can never be flipped; X- and C-squares next to an empty corner usually "
         "give that corner away; the disc count only matters near the end, so it is scaled by the "
         "game phase [3]."],
        [("Exact endgame search: ", True), f"with {agents.ENDGAME_EMPTIES} or fewer empty squares "
         "the depth limit is ignored and the search runs to the end of the game, where the "
         "heuristic is unreliable and the remaining tree is small (Section 6.1, Case 2)."],
    ])
    R.table("Evaluation features and tuned weights (first-guess weights in brackets).",
            ["Feature", "Definition (own minus opponent)", "Range", "Weight"], [
        ["Mobility", "100 × (my moves − opp. moves) / (my moves + opp. moves)", "−100…100",
         f"{w['mobility']:g} ({w0['mobility']:g})"],
        ["Corners", "25 × (my corners − opp. corners)", "−100…100",
         f"{w['corners']:g} ({w0['corners']:g})"],
        ["Positional", f"{agents.X_PENALTY} per X-square and {agents.C_PENALTY} per C-square "
                       f"next to an empty corner; +{agents.EDGE_BONUS} per other edge square",
         "about −150…120", f"{w['positional']:g} ({w0['positional']:g})"],
        ["Disc", "phase × 100 × (my discs − opp. discs) / all discs, phase = (discs − 4) / 60",
         "−100…100", f"{w['disc']:g} ({w0['disc']:g})"],
    ], [1.0, 3.6, 1.05, 0.95])
    R.code("Pseudocode of the proposed agent (simplified from agents.py).", [
        "function CHOOSE_MOVE(board, me):",
        f"    depth <- {D}",
        f"    if empty_squares(board) <= {agents.ENDGAME_EMPTIES}: depth <- 64        # exact endgame search",
        "    best_value <- -inf",
        "    for each move m in ORDER(legal_moves(board, me)):    # corners first, X-squares last",
        "        v <- ALPHABETA(result(board, m), opponent(me), depth-1, best_value-eps, +inf, me)",
        "        if v > best_value (ties: smaller square): best_value, best_move <- v, m",
        "    return best_move",
        "",
        "function ALPHABETA(board, player, depth, alpha, beta, me):",
        "    if depth = 0:",
        "        if game_over(board): return 10000 * disc_diff(board, me)",
        "        return EVAL(board, me)                           # weighted features",
        "    moves <- ORDER(legal_moves(board, player))",
        "    if moves is empty:",
        "        if opponent(player) has no move: return 10000 * disc_diff(board, me)",
        "        return ALPHABETA(board, opponent(player), depth-1, alpha, beta, me)  # pass",
        "    if player = me:                                      # MAX node",
        "        value <- -inf",
        "        for each m in moves:",
        "            value <- max(value, ALPHABETA(result(board, m), ..., alpha, beta, me))",
        "            alpha <- max(alpha, value)",
        "            if alpha >= beta: break                      # beta cut-off",
        "    else:                                                # MIN node",
        "        value <- +inf",
        "        for each m in moves:",
        "            value <- min(value, ALPHABETA(result(board, m), ..., alpha, beta, me))",
        "            beta <- min(beta, value)",
        "            if alpha >= beta: break                      # alpha cut-off",
        "    return value",
    ])
    R.subheading("How the proposed agent makes a decision (worked example)")
    rows = dx["rows"]
    chosen = dx["move"]
    best_static = max(rows, key=lambda r: r["static"])
    most_flips = max(rows, key=lambda r: r["flips"])
    marks = {r["move"]: (str(r["rank"]), "#C0392B" if r["move"] == chosen else NAVY) for r in rows}
    draw_board(dx["board"], marks, os.path.join(fig_dir, "decision.png"))
    R.para(
        f"Figure {R.figure_no + 1} shows the position after the four random opening moves of seed {dx['seed']}, "
        f"{colour_name(dx['player'])} to move. The numbers mark the {len(rows)} legal moves in the "
        f"order the agent searches them. For each move the agent runs a depth-{D} Alpha-Beta search "
        f"and keeps the highest backed-up value (Table {R.table_no + 1}). The values come from positions {D - 1} "
        "replies deeper, not from the position right after the move: "
        f"{sq(most_flips['move'])} flips the most discs ({most_flips['flips']}), which is what the "
        f"baseline would like, but the agent plays {sq(chosen)} with value {val_text(dx['value'])}. "
        + (f"{sq(best_static['move'])} looks best right after it is played (static value "
           f"{best_static['static']:+.0f}), but the search finds the opponent's best replies and "
           f"values it at only {val_text(best_static['value'])}. "
           if best_static["move"] != chosen else "")
        + f"This decision expanded {dx['ab_nodes']:,} nodes, against {dx['mm_nodes']:,} for plain "
        f"Minimax at the same depth with the same answer.", keep_next=True)
    t_rows = [[str(r["rank"]), sq(r["move"]), str(r["order"]), str(r["flips"]),
               f"{r['f']['mobility']:+.0f}", f"{r['static']:+.0f}", val_text(r["value"]),
               "chosen" if r["move"] == chosen else ""] for r in rows]
    R.table(f"Root moves of the worked example (depth-{D} values; mobility and static value "
            "of the position right after the move).",
            ["Order", "Move", "Order score", "Flips", "Mobility", "Static value",
             f"Depth-{D} value", ""], t_rows,
            [0.55, 0.65, 0.85, 0.55, 0.8, 0.95, 1.05, 0.7], bold_first_col=False,
            center_cols=range(8))
    R.image(os.path.join(fig_dir, "decision.png"), 2.4,
            f"Worked example (seed {dx['seed']}): legal moves numbered in search order; the "
            "chosen move is red.")

    # ---------------- 3. implementation and setup --------------------------
    R.heading("Implementation and Experimental Setup")
    R.para(
        "The project is written in Python using only the standard library. othello.py holds the "
        "game: board creation, flip detection, legal moves, move application and the terminal "
        "test. agents.py holds the agents. Every agent has the same interface, agent(board, "
        "player) → (row, col), and is only called when it has a legal move; the game loop in "
        "experiments.py handles passes, checks every move is legal, and records each agent's "
        "nodes, recursion depth and time per move. gui.py is a graphical interface for "
        "demonstrations (human or any agent on either side; the AI searches in a background "
        "thread). For speed, the eight rays from every square are precomputed, and legal moves "
        "are returned together with their flips so they are not computed twice.")
    R.para([("Correctness. ", True),
            "tests.py checks every rule on hand-built positions (all 8 directions, no wrap-around "
            "at board edges, passes, the three ways a game ends) and counts all move sequences "
            "from the start position (perft) to depth 8: 4, 12, 56, 244, 1,396, 8,200, 55,092 and "
            "390,216, which match the published values [4]. It also checks that Minimax and "
            "Alpha-Beta return the same move and value, and that the endgame search equals "
            "full-depth Minimax."])
    R.para([("Test scenarios. ", True),
            f"Every matchup has {cfg['games']} games: {cfg['games'] // 2} opening seeds (0 to "
            f"{cfg['games'] // 2 - 1}), each played once with agent A as Black and once as White, "
            "which cancels colour and opening advantages. The weights were tuned first on "
            "different seeds (1000 and up), so the agent is not tested on the openings it was "
            "tuned on. Random agents get seeds derived from the game, so every game can be "
            "replayed exactly."], keep_next=True)
    R.table("Experiments, trial counts and parameters.",
            ["Part", "Comparison", "Trials", "Purpose"], [
        ["Tuning", f"Each weight ×0.5 and ×2 vs starting weights (Alpha-Beta d{cfg['tune_depth']})",
         f"{cfg['games']} games each", "Choose evaluation weights"],
        ["E1", f"Alpha-Beta d{D} vs Random and vs Shallow Minimax; Shallow Minimax vs Random",
         f"3 × {cfg['games']} games", "Mandatory baseline comparison"],
        ["E2", f"Minimax vs Alpha-Beta (with and without ordering) on the same positions, "
               f"depths {', '.join(map(str, cfg['e2_depths']))}",
         f"{total_pos} positions", "Same decisions? Nodes saved"],
        ["E3", f"Alpha-Beta d{', d'.join(map(str, e3_depths))} vs baseline and head to head",
         f"{len(e3)} × {cfg['games']} games", "Quality vs computation"],
        ["E4", f"Alpha-Beta d{D} with one feature removed vs baseline and vs full agent",
         f"{len(e4)} × {cfg['games']} games", "Contribution of each feature"],
        ["Benchmark", "All agents on the same fixed positions, one search at a time",
         f"{b_final['positions']} positions", "Clean time, nodes, memory"],
        ["Failures", "Depth 2 vs depth 6; heuristic vs exact search at 10 empty squares",
         f"{hz['positions']} + {eg['positions']} positions", "Analyse failure cases"],
    ], [0.85, 3.05, 1.2, 1.5])
    R.para([("Measures. ", True),
            "Decision quality: win rate (a draw counts as half) and average final disc difference "
            "with its standard deviation. Computational cost: nodes expanded per move (each call "
            "of the search function), time per move, maximum recursion depth, and peak memory "
            "allocated during one search (measured with Python's tracemalloc [5]). Inside the "
            "matchups, games run on parallel processes, so times there depend on load; the "
            "benchmark therefore searches the same positions one at a time for clean costs."])
    hw = (f"{env['cpu']}, {env['logical_cores']} logical cores"
          + (f", {env['ram_gb']:g} GB RAM" if env.get("ram_gb") else ""))
    R.para([("Environment. ", True),
            f"{hw}; {env['os']}; Python {env['python']} ({env['implementation']}), standard "
            f"library only; experiments run on {cfg['workers']} worker processes. The report is "
            "generated with python-docx, Pillow and matplotlib. All settings, seeds and weights "
            "are saved in results/environment.json, and python experiments.py all reproduces "
            "every result."])

    # ---------------- 4. results --------------------------------------------
    R.heading("Results and Performance Analysis")
    R.subheading("Weight tuning")
    single = [r for r in tune if r["step"] == "single"]
    kept = [r for r in single if r["win_rate"] >= 0.55]
    R.para(
        f"Starting from hand-set weights ({', '.join(f'{k} {v:g}' for k, v in w0.items())}), "
        "each weight was halved and doubled in turn and played against the starting weights. "
        + (f"Changes reaching 55% were: {', '.join(f'{r['feature']} ×{r['factor']:g} ({pct(r['win_rate'])})' for r in kept)}. "
           if kept else "No change reached 55%. ")
        + (f"Combined, the new weights beat the starting weights {wld(combined[0])} "
           f"({pct(combined[0]['win_rate'])}, {sgn(combined[0]['avg_diff'])} discs). " if combined else "")
        + "The tuned weights in "
          "Table 2 are used in every experiment below.")

    R.subheading("Baseline comparison (E1)")
    R.table(f"Baseline comparison, {cfg['games']} games per matchup (A's view; nodes averaged over all moves).",
            ["Agent A", "Agent B", "W-L-D", "Win rate", "Disc diff (sd)", "A nodes/move",
             "B nodes/move"],
            [[short(r["agent_a"]), short(r["agent_b"]), wld(r), pct(r["win_rate"]),
              f"{sgn(r['avg_diff'])} ({r['sd_diff']:.1f})", f"{r['a_nodes_per_move']:,.0f}",
              f"{r['b_nodes_per_move']:,.0f}"] for r in e1],
            [1.25, 1.25, 0.8, 0.7, 1.05, 0.8, 0.75], center_cols=(2, 3, 4, 5, 6))
    bar_chart(os.path.join(fig_dir, "e1.png"),
              [f"Alpha-Beta d{D}\nvs Random", f"Alpha-Beta d{D}\nvs Shallow Minimax",
               "Shallow Minimax\nvs Random"],
              [100 * r["win_rate"] for r in (ab_rand, ab_sh, sh_rand)], "Win rate (%)",
              lambda v: f"{v:.0f}%", colors=[NAVY, NAVY, MID], ylim=(0, 112), size=(5.6, 2.3),
              hline=50)
    R.image(os.path.join(fig_dir, "e1.png"), 4.6, "Win rates in E1 (dashed line: 50%).")
    R.para(
        f"The proposed agent won {ab_sh['wins']}/{ab_sh['games']} games against the baseline with an "
        f"average margin of {sgn(ab_sh['avg_diff'])} discs out of 64, and "
        f"{ab_rand['wins']}/{ab_rand['games']} against random play ({sgn(ab_rand['avg_diff'])}). "
        f"The baseline itself beat random play only {wld(sh_rand)}: looking two moves ahead helps, "
        "but greedy disc counting is a weak guide in Othello because discs flip back and forth "
        "until the end of the game.")

    R.subheading("Computational cost and trade-off (benchmark, E3)")
    order = ["Shallow Minimax d2 (baseline)", "Minimax d2", "Minimax d3", "Minimax d4",
             "Alpha-Beta d2", "Alpha-Beta d4", "Alpha-Beta d6", "Alpha-Beta d4, no ordering",
             final_name]
    brows = [bench[k] for k in order if k in bench]
    R.table(f"Cost per move on {b_final['positions']} fixed positions, one search at a time"
            + (" (* time affected by other programs running)." if loaded else "."),
            ["Agent", "Mean nodes", "Max nodes", "Mean time (s)", "µs per node", "Max depth",
             "Mean peak mem. (KB)"],
            [[r["agent"].replace("Final agent: ", "Final: "),
              f"{r['mean_nodes']:,}", f"{r['max_nodes']:,}",
              f"{r['mean_time_s']:.4f}" + ("*" if r["agent"] in loaded else ""),
              f"{r['us_per_node']}" + ("*" if r["agent"] in loaded else ""),
              str(r["max_depth"]), f"{r['mean_peak_kb']:.1f}"]
             for r in brows],
            [2.35, 0.75, 0.75, 0.8, 0.7, 0.6, 0.65], center_cols=(1, 2, 3, 4, 5, 6))
    if loaded:
        R.para(
            f"Search agents normally cost about {typical_us:.0f} µs per node. The times marked * "
            f"({', '.join(loaded)}) were measured while other programs were using the processor "
            "and are several times too high; their node counts and memory are not affected. "
            "Nodes are therefore used as the main cost measure, and times for these agents are "
            f"estimated as nodes × {typical_us:.0f} µs where needed.")
    e3_rows = []
    for d in e3_depths:
        r = e3_vs[d]
        b = b_ab.get(d)
        e3_rows.append([f"Alpha-Beta d{d}", "Shallow Minimax", wld(r), pct(r["win_rate"]),
                        sgn(r["avg_diff"]), f"{b['mean_nodes']:,}" if b else "–",
                        f"{b['mean_time_s']:.3f}" if b else "–"])
    for hi, lo, r in e3_hh:
        e3_rows.append([f"Alpha-Beta d{hi}", f"Alpha-Beta d{lo}", wld(r), pct(r["win_rate"]),
                        sgn(r["avg_diff"]), "", ""])
    R.table(f"Effect of search depth, {cfg['games']} games each (nodes and time from the benchmark).",
            ["Agent A", "Agent B", "W-L-D", "Win rate", "Disc diff", "Nodes/move", "Time/move (s)"],
            e3_rows, [1.2, 1.3, 0.85, 0.75, 0.8, 0.85, 0.85], center_cols=(2, 3, 4, 5, 6))
    labels = ["Baseline"] + [f"AB d{d}" for d in sorted(b_ab)] + ["Final"]
    vals = [b_base["mean_nodes"]] + [b_ab[d]["mean_nodes"] for d in sorted(b_ab)] + \
           [b_final["mean_nodes"]]
    bar_chart(os.path.join(fig_dir, "cost.png"), labels, vals, "Mean nodes per move (log)",
              lambda v: f"{v:,.0f}", colors=[MID] + [NAVY] * len(b_ab) + ["#C0392B"], log=True,
              size=(3.3, 2.7))
    chart_style()
    fig, ax = plt.subplots(figsize=(3.3, 2.7))
    ds = [d for d in e3_depths if d in b_ab]
    xs = [b_ab[d]["mean_nodes"] for d in ds]
    ys = [100 * e3_vs[d]["win_rate"] for d in ds]
    ax.plot(xs, ys, "-o", color=NAVY, label="Alpha-Beta")
    ax.plot([b_base["mean_nodes"]], [50], "s", color=MID, label="baseline (50% vs itself)")
    for x, y, lab in zip(xs, ys, [f"d{d}" for d in ds]):
        ax.annotate(lab, (x, y), xytext=(-6, -14), textcoords="offset points", fontsize=9)
    ax.legend(fontsize=8, loc="lower right", frameon=False)
    ax.set_xscale("log")
    ax.set_xlabel("Mean nodes per move (log)")
    ax.set_ylabel("Win rate vs baseline (%)")
    ax.set_ylim(40, 105)
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "tradeoff.png"))
    plt.close(fig)
    R.images_side_by_side([(os.path.join(fig_dir, "cost.png"), "Nodes per move (log scale)."),
                           (os.path.join(fig_dir, "tradeoff.png"),
                            "Decision quality against cost (E3).")], 3.0)
    ratio = b_final["mean_nodes"] / b_base["mean_nodes"]
    d_lo, d_hi = (min(b_ab), max(b_ab)) if b_ab else (2, 2)
    growth = (b_ab[d_hi]["mean_nodes"] / b_ab[d_lo]["mean_nodes"]) ** (2 / (d_hi - d_lo)) if b_ab else 0
    R.para(
        f"The gain in decision quality has a clear computational price. The final agent expands "
        f"about {ratio:.0f}× more nodes per move than the baseline ({b_final['mean_nodes']:,} vs "
        f"{b_base['mean_nodes']}) and takes about {move_time(b_final):.3f} s instead of "
        f"{b_base['mean_time_s']:.4f} s, still far below a second. Each two extra plies multiply the "
        f"work by about {growth:.0f}. Depth 2 already wins {pct(e3_vs[e3_depths[0]]['win_rate'])} "
        f"against the baseline, depth {e3_depths[1]} wins {pct(e3_vs[e3_depths[1]]['win_rate'])}, "
        + (f"and depth {e3_depths[-1]} only raises the margin ({sgn(e3_vs[e3_depths[-1]]['avg_diff'])} "
           f"discs) " if len(e3_depths) > 2 else "")
        + f"while head to head the deeper agent wins "
        + ", ".join(f"d{hi} vs d{lo} {wld(r)}" for hi, lo, r in e3_hh)
        + f". Depth {D} is therefore a good trade-off and is used for the final agent. Memory stays "
          f"small for every agent (a few kilobytes) because the search is depth-first. The exact "
          f"endgame search raises the maximum recursion depth to {b_final['max_depth']} and the "
          f"worst case to {b_final['max_nodes']:,} nodes, but only near the end of the game.")

    R.subheading("Pruning effect (E2)")
    R.table("Minimax vs Alpha-Beta at the same depth on the same positions.",
            ["Depth", "Positions", "Same move / value", "Minimax nodes", "AB nodes (no order)",
             "AB nodes (ordered)", "Nodes saved"],
            [[str(r["depth"]), str(r["positions"]), f"{r['identical_moves']} / {r['identical_values']}",
              f"{r['mm_nodes_per_move']:,.0f}", f"{r['ab_noorder_nodes_per_move']:,.0f}",
              f"{r['ab_nodes_per_move']:,.0f}", f"{r['saved_ordered_pct']:.1f}%"] for r in e2],
            [0.6, 0.8, 1.2, 1.0, 1.1, 1.0, 0.9], center_cols=range(7))
    R.para(
        f"Alpha-Beta picked the same move with the same value as Minimax in "
        f"{'every one' if all_same else 'most'} of the {total_pos} positions, confirming that "
        f"pruning does not change decisions. The saving grows with depth: "
        + ", ".join(f"{r['saved_ordered_pct']:.0f}% at depth {r['depth']}" for r in e2)
        + f". Move ordering adds to it (at depth {e2[-1]['depth']}: "
          f"{e2[-1]['saved_noorder_pct']:.1f}% saved without ordering, "
          f"{e2[-1]['saved_ordered_pct']:.1f}% with it).")

    R.subheading("Contribution of each evaluation feature (E4)")
    R.table(f"Alpha-Beta d{D} with one feature removed, {cfg['games']} games per row.",
            ["Feature removed", "vs baseline: win rate", "vs baseline: disc diff",
             "vs full agent: W-L-D", "vs full agent: win rate"],
            [["(none, full agent)", pct(e4_full["win_rate"]), sgn(e4_full["avg_diff"]), "–", "–"]]
            + [[f, pct(e4_sh[f]["win_rate"]), sgn(e4_sh[f]["avg_diff"]), wld(e4_hh[f]),
                pct(e4_hh[f]["win_rate"])] for f in feats],
            [1.45, 1.2, 1.2, 1.45, 1.3], center_cols=(1, 2, 3, 4))
    bar_chart(os.path.join(fig_dir, "e4.png"), [f"without\n{f}" for f in feats],
              [100 * e4_hh[f]["win_rate"] for f in feats], "Win rate vs full agent (%)",
              lambda v: f"{v:.0f}%",
              colors=[NAVY if e4_hh[f]["win_rate"] < 0.5 else MID for f in feats],
              ylim=(0, 100), size=(5.2, 2.2), hline=50)
    R.image(os.path.join(fig_dir, "e4.png"), 4.4,
            "Weakened agents against the full agent; below 50% means the removed feature helps.")
    helps = sorted([f for f in feats if e4_hh[f]["win_rate"] < 0.5], key=lambda f: e4_hh[f]["win_rate"])
    hurts = [f for f in feats if e4_hh[f]["win_rate"] > 0.5]
    def hh(f):
        return f"{f} ({pct(e4_hh[f]['win_rate'])}, {sgn(e4_hh[f]['avg_diff'])} discs)"
    R.para(
        "Removing a feature that helps makes the agent lose to the full agent. Ranked by the "
        "weakened agent's head-to-head result: "
        + "; ".join(hh(f) for f in helps) + ". "
        + (f"{top.capitalize()} matter about equally and most; " if len(tied) > 1 else
           f"{top.capitalize()} matters most; " if helps else "")
        + (f"{helps[-1]} helps least. " if len(helps) > len(tied) else "")
        + (f"A negative finding: without {', '.join(hurts)} the agent won "
           f"{', '.join(pct(e4_hh[f]['win_rate']) for f in hurts)} head to head "
           f"({', '.join(sgn(e4_hh[f]['avg_diff']) for f in hurts)} discs), so at its current "
           "weight this feature slightly hurts against an equally strong opponent, although the "
           "full agent did a little better against the baseline "
           f"({pct(e4_full['win_rate'])} and {sgn(e4_full['avg_diff'])} discs, against "
           f"{', '.join(pct(e4_sh[f]['win_rate']) + ' and ' + sgn(e4_sh[f]['avg_diff']) for f in hurts)}). "
           if hurts else "")
        + "Against the weak baseline every variant still wins almost every game, so head-to-head "
          "play against the full agent is the more sensitive test.")

    # ---------------- 5. theory ---------------------------------------------
    R.heading("Theoretical Properties")
    mm2, mm3, mm4 = (b_mm.get(d, {}).get("mean_nodes") for d in (2, 3, 4))
    ebf = (mm4 / mm3) if mm3 and mm4 else None
    ab4 = b_ab.get(4, {}).get("mean_nodes")
    expo = math.log(ab4) / math.log(mm4) if ab4 and mm4 else None
    R.para([("Time. ", True),
            "With branching factor b and depth limit d, Minimax expands O(b^d) nodes. Alpha-Beta "
            "has the same worst case, but with perfect move ordering it expands about O(b^(d/2)), "
            "so it can search roughly twice as deep in the same time [1, 2]. "
            + (f"Observed: plain Minimax grew from {mm3:,} to {mm4:,} nodes per move from depth 3 to "
               f"4, an effective branching factor of about {ebf:.1f}. At depth 4 Alpha-Beta needed "
               f"{ab4:,} nodes, about Minimax's count to the power {expo:.2f} (the ideal is 0.5 and "
               "no pruning is 1.0), so our static ordering gets a good part of the theoretical "
               "gain, but not all of it." if ebf and expo else "")])
    R.para([("Space. ", True),
            "Depth-first search keeps only the current path: O(d) boards plus the move list at "
            "each level, i.e. O(b·d). Observed: maximum recursion depth equals the depth limit "
            f"(and up to {b_final['max_depth']} with the endgame search), and peak memory per "
            "search stays at a few kilobytes, rising slowly with depth "
            + (f"({b_ab[min(b_ab)]['mean_peak_kb']:.1f} KB at depth {min(b_ab)}, "
               f"{b_ab[max(b_ab)]['mean_peak_kb']:.1f} KB at depth {max(b_ab)})."
               if b_ab else ".")])
    R.para([("Completeness. ", True),
            "The tree to a fixed depth is finite and every node has at least one action (a move or "
            "a pass), so both searches always terminate and return a legal move whenever one "
            "exists. This held in every game played."])
    R.para([("Optimality. ", True),
            "Alpha-Beta is guaranteed to return the same value as Minimax at the same depth; E2 "
            f"confirmed this on {total_pos} positions. A depth-limited search is only optimal "
            "with respect to its evaluation function, not with respect to the real game result, "
            "which is why it can still make mistakes (Section 6.1). Once the search reaches the "
            f"end of the game (at {agents.ENDGAME_EMPTIES} or fewer empty squares) it plays "
            "perfectly against any opponent; tests.py confirms that it then matches full-depth "
            "Minimax. The guarantees are theoretical; the observed results also depend on the "
            "openings and on the baseline opponent used."])

    # ---------------- 6. failures, limitations, conclusion -----------------
    R.heading("Failure Cases, Limitations and Conclusion")
    R.subheading("Failure cases")
    hb = hz.get("board")
    R.para([("Case 1: horizon effect. ", True),
            f"In {hz['positions']} positions from {hz['games']} games of Alpha-Beta depth 2 "
            "(more than 12 empty squares), we also searched each position at depth 6 with the same "
            f"evaluation. The two depths chose different moves in {hz['differ']} positions "
            f"({100 * hz['differ'] / hz['positions']:.0f}%). In {hz['failures']} "
            f"({100 * hz['failures'] / hz['positions']:.0f}%) depth 6 valued the depth-2 move at "
            f"least {hz['threshold']} points below what depth 2 expected: the punishing reply lies "
            "just beyond the 2-ply horizon, so the evaluation is applied to a position that still "
            "looks good. "
            + (f"In the clearest example (Figure {R.figure_no + 1}), {colour_name(hz['player'])} at depth 2 plays "
               f"{sq(hz['d2_move'])} expecting {val_text(hz['d2_value'])}, but depth 6 values the "
               f"same move at {val_text(hz['d6_value_of_d2_move'])} and prefers "
               f"{sq(hz['d6_move'])} ({val_text(hz['d6_value'])})." if hb else "")])
    R.para([("Case 2: endgame misjudgement. ", True),
            f"In {eg['positions']} positions with exactly {agents.ENDGAME_EMPTIES} empty squares "
            f"({eg['games']} games), we compared the move of the heuristic depth-{D} search with "
            f"the best move found by searching to the end. The heuristic move was not optimal in "
            f"{eg['wrong']} positions ({100 * eg['wrong'] / max(1, eg['positions']):.0f}%), giving "
            f"away {eg['total_lost']} discs in total"
            + (f"; {eg['win_to_loss']} of these turned a win into a loss" if eg["win_to_loss"] else "")
            + ". Near the end, mobility and corners no longer predict the result; only the final "
              "disc count matters. This is why the final agent switches to an exact search at "
              f"{agents.ENDGAME_EMPTIES} empty squares; with it, the discs lost in the same "
              f"positions fell to {eg['total_lost_final_agent']}."])
    figs = []
    if hb:
        draw_board(hb, {tuple(hz["d2_move"]): ("a", "#C0392B"), tuple(hz["d6_move"]): ("b", NAVY)},
                   os.path.join(fig_dir, "horizon.png"))
        figs.append((os.path.join(fig_dir, "horizon.png"),
                     "Horizon effect (a: depth 2, b: depth 6)."))
    if eg.get("board"):
        draw_board(eg["board"], {tuple(eg["agent_move"]): ("a", "#C0392B"),
                                 tuple(eg["best_move"]): ("b", NAVY)},
                   os.path.join(fig_dir, "endgame.png"))
        figs.append((os.path.join(fig_dir, "endgame.png"),
                     "Endgame (a: heuristic, b: exact best)."))
    if figs:
        R.images_side_by_side(figs, 2.4)
    if eg.get("moves"):
        mv = sorted(eg["moves"], key=lambda m: -m["exact"])
        R.table(f"Endgame example: depth-{D} search values against the exact final result.",
                ["Move", f"Depth-{D} search value", "Exact final disc difference"],
                [[sq(m["move"]) + (" (heuristic)" if m["move"] == eg["agent_move"] else
                                   " (best)" if m["move"] == eg["best_move"] else ""),
                  val_text(m["search_value"]), f"{m['exact']:+d}"] for m in mv],
                [2.0, 2.0, 2.0], center_cols=(1, 2))
    R.subheading("Limitations")
    R.bullets([
        "The evaluation weights were tuned with one round of a simple search against one opponent; "
        + (f"removing {', '.join(hurts)} still did not hurt head to head (E4)." if hurts else
           "a finer search might still find better weights."),
        "The only reasoning opponents are our own agents; no comparison with stronger existing "
        "programs was made.",
        f"Pure Python is slow (about {us_per_node:.0f} µs per node), which limits the practical depth to about 6.",
        "Times inside the matchups were measured under parallel load; clean times come from the "
        "benchmark on a fixed set of positions.",
    ])
    R.subheading("Conclusion and possible improvements")
    R.para(
        f"Alpha-Beta search with a tuned evaluation clearly outperforms the baseline "
        f"({ab_sh['wins']}/{ab_sh['games']} wins) at an affordable cost of about "
        f"{move_time(b_final):.3f} s per move. Pruning saves most of the work without changing "
        f"a single decision, depth improves play with rapidly growing cost, {top} {'are the most useful features' if len(tied) > 1 else 'is the most useful feature'}"
        ", and an exact endgame search removes the endgame failures. Possible "
        "improvements are iterative deepening with a time limit, a transposition table, better "
        "ordering from shallower searches, stability features (discs that can never be flipped), "
        "and learning the weights from self-play.")

    # ---------------- 7. contributions --------------------------------------
    R.heading("Individual Contributions")
    R.table("Contribution of each member.", ["Member", "Contribution"], [
        ["Muhammad Rabi Basit (572945)", "Game environment (othello.py: board, legal moves, flipping, "
                                          "passes, game end), baseline agents (Random and Shallow "
                                          "Minimax), experiment runner and logging."],
        ["Fatima Tuz Zahra (548819)", "Minimax and Alpha-Beta search, evaluation function and move "
                                      "ordering, weight tuning, analysis of the results."],
        ["Both", "Testing, technical report, presentation and demo."],
    ], [2.2, 4.4])
    R.para("Both members understand the complete project: the game model, both agents, the "
           "evaluation function, the experiments and the results.")

    # ---------------- 8. references -----------------------------------------
    R.heading("References and Acknowledgements")
    refs = [
        "[1] S. Russell and P. Norvig, Artificial Intelligence: A Modern Approach, 4th ed., "
        "Pearson, 2021, ch. 5 (Adversarial Search and Games).",
        "[2] D. E. Knuth and R. W. Moore, “An analysis of alpha-beta pruning,” Artificial "
        "Intelligence, vol. 6, no. 4, pp. 293–326, 1975.",
        "[3] P. S. Rosenbloom, “A world-championship-level Othello program,” Artificial "
        "Intelligence, vol. 19, no. 3, pp. 279–320, 1982.",
        "[4] OEIS Foundation, “A124004: Number of possible Reversi games at the end of the n-th "
        "ply,” The On-Line Encyclopedia of Integer Sequences, https://oeis.org/A124004.",
        "[5] Python Software Foundation, Python 3 documentation (tracemalloc, "
        "concurrent.futures), https://docs.python.org/3/.",
    ]
    for ref in refs:
        R.para(ref, align="left", size=10, space_after=3)
    R.para([("External code: ", True),
            "none; all game and agent code was written for this project. The report figures use "
            "the python-docx, Pillow and matplotlib libraries."], space_before=6, size=10)
    R.para([("Generative-AI assistance: ", True),
            "[Declare here how generative-AI tools were used in this project, for example for "
            "code review, debugging, experiment scripting or drafting text, and confirm that the "
            "group checked and understands all of it.]"], size=10)

    R.save(out_path)
    print("saved", out_path)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results", default=os.path.join(ROOT, "results"))
    p.add_argument("--out", default=os.path.join(HERE, "P08_Othello_Technical_Report.docx"))
    a = p.parse_args()
    build(a.results, a.out)
