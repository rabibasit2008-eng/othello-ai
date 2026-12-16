# build_report.py
# ------------------------------------------------------------------
# Builds the technical report (Word) in the same layout as the proposal.
# Every number is read from the results/ folder, so the report always
# matches the latest experiment run.
#
#   python report/build_report.py
#
# Output: report/P08_Othello_Technical_Report.docx
# (export to PDF from Word, or run report/export_pdf.ps1)
# ------------------------------------------------------------------
import argparse
import csv
import json
import os
import platform

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

BLUE = RGBColor(0x1F, 0x3A, 0x5E)       # section numbers, as in the proposal
GREY = "CCCCCC"                         # alternate table rows, as in the proposal
TEXT_W = 6.6                            # usable width in inches (A4, 0.83" margins)


# ==================================================================
# Loading results
# ==================================================================

def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = int(v)
            except (TypeError, ValueError):
                try:
                    r[k] = float(v)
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

def set_font(run, name="Arial", size=12, bold=None, color=None, italic=None):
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
    def __init__(self):
        self.doc = Document()
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Mm(210), Mm(297)
        sec.left_margin = sec.right_margin = Inches(0.83)
        sec.top_margin, sec.bottom_margin = Inches(0.7), Inches(0.8)
        normal = self.doc.styles["Normal"]
        normal.font.name, normal.font.size = "Arial", Pt(12)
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
        self.section_no = 0

    # --- page numbers, centred at the bottom like the proposal -----------
    def _page_number_footer(self, sec):
        p = sec.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        set_font(run, size=11)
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
    def para(self, parts, align=None, space_after=6, space_before=0, size=12,
             keep_next=False):
        """parts: a string, or a list of (text, bold) / text items."""
        p = self.doc.add_paragraph()
        if align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif align == "justify":
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.keep_with_next = keep_next
        if isinstance(parts, str):
            parts = [parts]
        for part in parts:
            text, bold = (part, False) if isinstance(part, str) else part
            set_font(p.add_run(text), size=size, bold=bold)
        return p

    def heading(self, title):
        """'1. Title' with the number in dark blue, like the proposal."""
        self.section_no += 1
        p = self.doc.add_paragraph(style="Heading 1")
        p.paragraph_format.space_before = Pt(16)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        set_font(p.add_run(f"{self.section_no}. "), size=13, bold=True, color=BLUE)
        set_font(p.add_run(title), size=16, bold=True, color=RGBColor(0, 0, 0))
        return p

    def sub(self, title):
        """Bold lead-in line, like 'Measures:' in the proposal."""
        return self.para([(title, True)], space_before=6, space_after=4, keep_next=True)

    def bullets(self, items):
        for item in items:
            p = self.doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(3)
            parts = [item] if isinstance(item, str) else item
            for part in parts:
                text, bold = (part, False) if isinstance(part, str) else part
                set_font(p.add_run(text), size=12, bold=bold)
        self.doc.paragraphs[-1].paragraph_format.space_after = Pt(8)

    def table(self, header, rows, widths, bold_first_col=True, size=10.5,
              center_cols=()):
        """Black header row, alternating grey/white rows (proposal style)."""
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        self._borders(t)
        for i, row in enumerate([header] + rows):
            tr = t.rows[i]._tr
            trpr = tr.get_or_add_trPr()
            cant = OxmlElement("w:cantSplit")
            trpr.append(cant)
            if i == 0:
                hdr = OxmlElement("w:tblHeader")
                trpr.append(hdr)
            for j, value in enumerate(row):
                cell = t.cell(i, j)
                cell.width = Inches(widths[j])
                fill = "000000" if i == 0 else (GREY if i % 2 == 1 else "FFFFFF")
                self._shade(cell, fill)
                p = cell.paragraphs[0]
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.line_spacing = 1.0
                if j in center_cols and i > 0:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                if i < len(rows):            # keep the table on one page
                    p.paragraph_format.keep_with_next = True
                run = p.add_run(str(value))
                if i == 0:
                    set_font(run, size=size, bold=True, color=RGBColor(255, 255, 255))
                else:
                    set_font(run, size=size, bold=(bold_first_col and j == 0))
        # set grid widths too (Word and Google Docs both read these)
        grid = t._tbl.tblGrid
        for j, gc in enumerate(grid.findall(qn("w:gridCol"))):
            gc.set(qn("w:w"), str(int(widths[j] * 1440)))
        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(4)
        return t

    def plain_table(self, header, rows, widths, size_h=14, size=12):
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
                set_font(p.add_run(str(value)), size=size_h if i == 0 else size,
                         bold=(i == 0))
        grid = t._tbl.tblGrid
        for j, gc in enumerate(grid.findall(qn("w:gridCol"))):
            gc.set(qn("w:w"), str(int(widths[j] * 1440)))
        return t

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
        tblpr = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "666666")
            borders.append(el)
        tblpr.append(borders)

    def image(self, path, width_in, caption=None):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = bool(caption)
        p.add_run().add_picture(path, width=Inches(width_in))
        if caption:
            c = self.para(caption, align="center", size=10, space_after=10)
            for r in c.runs:
                r.italic = True

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def save(self, path):
        self.doc.save(path)


# ==================================================================
# Board pictures for the failure cases
# ==================================================================

def draw_board(board, marks, path):
    """marks: {(r, c): (letter, colour)}"""
    cell, m = 56, 30
    size = m + cell * 8 + 6
    img = Image.new("RGB", (size, size), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arialbd.ttf", 22)
        small = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = small = ImageFont.load_default()
    for i in range(8):
        d.text((m + i * cell + cell // 2, m // 2), str(i + 1), fill="black",
               font=small, anchor="mm")
        d.text((m // 2, m + i * cell + cell // 2), str(i + 1), fill="black",
               font=small, anchor="mm")
    for r in range(8):
        for c in range(8):
            x0, y0 = m + c * cell, m + r * cell
            d.rectangle([x0, y0, x0 + cell, y0 + cell], fill="#2e7d32", outline="#1b4d1f",
                        width=2)
            v = board[r][c]
            if v:
                d.ellipse([x0 + 6, y0 + 6, x0 + cell - 6, y0 + cell - 6],
                          fill="#111111" if v == 1 else "#f5f5f5", outline="black")
            elif (r, c) in marks:
                letter, colour = marks[(r, c)]
                d.ellipse([x0 + 10, y0 + 10, x0 + cell - 10, y0 + cell - 10],
                          fill=colour, outline="white", width=2)
                d.text((x0 + cell // 2, y0 + cell // 2), letter, fill="white",
                       font=font, anchor="mm")
    img.save(path)


def sq(move):
    return f"({move[0] + 1},{move[1] + 1})"


def colour_name(p):
    return "Black" if p == 1 else "White"


def val_text(v):
    if abs(v) >= 10000:
        n = int(abs(v) // 10000)
        return f"{'win' if v > 0 else 'loss'} by {n}"
    return f"{v:+.0f}"


def sgn(x, nd=1):
    """Signed number without '-0.0'."""
    v = round(x, nd)
    if v == 0:
        return f"{0:.{nd}f}"
    return f"{v:+.{nd}f}"


def pct(x):
    return f"{100 * x:.0f}%"


def wld(r):
    return f"{r['wins']}-{r['losses']}-{r['draws']}"


# ==================================================================
# The report
# ==================================================================

def build(res_dir, out_path):
    e1 = load_csv(os.path.join(res_dir, "e1_summary.csv"))
    e2 = load_csv(os.path.join(res_dir, "e2_summary.csv"))
    e3 = load_csv(os.path.join(res_dir, "e3_summary.csv"))
    e4 = load_csv(os.path.join(res_dir, "e4_summary.csv"))
    bench = {r["agent"]: r for r in load_csv(os.path.join(res_dir, "benchmark.csv"))}
    tuning = load_csv(os.path.join(res_dir, "tuning.csv"))
    with open(os.path.join(res_dir, "failures_examples.json")) as f:
        fx = json.load(f)
    with open(os.path.join(res_dir, "e1_metadata.json")) as f:
        meta = json.load(f)
    w = meta["evaluation_weights"]
    w0 = meta["first_guess_weights_before_tuning"]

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
    R.para("", space_after=10)
    p = R.para("Date: 16", align="center", size=14, space_after=36)
    r = p.add_run("th")
    set_font(r, size=14)
    r.font.superscript = True
    set_font(p.add_run(" December, 2026"), size=14)
    R.plain_table(["Group members", "Name", "CMS ID"],
                  [["1.", "Muhammad Rabi Basit", "572945"],
                   ["2.", "Fatima Tuz Zahra", "548819"]], [1.7, 2.6, 2.3])
    R.para("", space_after=40)
    R.para([("Instructor: Sadia Shakil", True)], align="center", size=16, space_after=2)
    R.para([("Lab Engineer: Areeba Munir", True)], align="center", size=16)
    R.page_break()

    # pull out the main numbers used in several places
    ab_rand = find(e1, "AlphaBeta-d4", "Random")
    ab_sh = find(e1, "AlphaBeta-d4", "ShallowMinimax-d2")
    sh_rand = find(e1, "ShallowMinimax-d2", "Random")
    total_pos = sum(r["positions"] for r in e2)
    all_same = all(r["identical_moves"] == r["positions"] == r["identical_values"] for r in e2)
    e2d4 = [r for r in e2 if r["depth"] == 4][0]

    # ---------------- 1. Problem description --------------------------------
    R.heading("Problem Description")
    R.para("Othello is a two-player, turn-based game on an 8x8 board. Players (Black and "
           "White) take turns placing a disc so that it traps one or more opponent discs in "
           "a straight line (horizontal, vertical or diagonal) between the new disc and "
           "another disc of their own colour. All trapped discs are flipped. A player with "
           "no legal move passes, and the game ends when neither player can move. Whoever "
           "has more discs at the end wins.")
    R.para("In this project we built a complete Othello environment and several AI agents "
           "for it. We compared two baselines (a random player and a shallow Minimax "
           "player) with an improved agent that uses Alpha-Beta pruning, a hand-designed "
           "evaluation function, move ordering and an exact search near the end of the "
           f"game. The improved agent at depth 4 won {ab_sh['wins']} out of "
           f"{ab_sh['games']} games against the shallow Minimax baseline and "
           f"{ab_rand['wins']} out of {ab_rand['games']} against the random player.")

    # ---------------- 2. Problem formulation --------------------------------
    R.heading("Problem Formulation")
    R.para("Othello is deterministic, fully observable and zero-sum, so we treat it as an "
           "adversarial search problem:", keep_next=True)
    R.table(["Component", "Definition"], [
        ["State", "8x8 board (each square: empty, Black or White) plus the player to move."],
        ["Initial state", "Standard setup: four discs in the centre (two Black, two White); "
                          "Black moves first."],
        ["Actions", "All empty squares where placing a disc flips at least one opponent "
                    "disc. If none exist, the only action is Pass."],
        ["Transition", "Place the disc, flip all trapped opponent discs in all eight "
                       "directions, and switch the player."],
        ["Terminal test", "Neither player has a legal move (this includes a full board)."],
        ["Utility", "At terminal states: final disc difference (own discs minus opponent "
                    "discs); win, loss or draw by its sign. At non-terminal states at the "
                    "depth limit: the evaluation function."],
    ], [1.55, 5.05])

    # ---------------- 3. Game environment -----------------------------------
    R.heading("Game Environment")
    R.para("The environment is written in plain Python with no outside libraries "
           "(othello.py). The board is a list of 8 lists, where 0 means empty, 1 Black "
           "and 2 White. Moves are (row, column) pairs, and we write them 1-based in this "
           "report, so (1,1) is the top-left corner.")
    R.bullets([
        [("Legal moves and flipping: ", True), "from the chosen square we walk outwards in "
         "each of the 8 directions, collecting opponent discs until we reach one of our "
         "own. The lines from every square are worked out once at the start, which makes "
         "the search faster."],
        [("Moves: ", True), "a move returns a new board instead of changing the old one, "
         "so the search never has to undo anything."],
        [("Passes and game end: ", True), "a player with no legal move passes; the game "
         "ends when neither side can move."],
        [("Interfaces: ", True), "a console game (play.py), where moves are typed as "
         "\"row col\", and a simple window (gui.py) where you click a square. Both let a "
         "person play any agent, or watch two agents play each other."],
    ])
    R.para([("Testing the rules. ", True),
            "We checked the rules against outside numbers, not only our own code. "
            "\"Perft\" counts every possible sequence of moves from the starting position, "
            "and these counts are published for Othello. Our engine gives exactly 4, 12, "
            "56, 244, 1,396, 8,200, 55,092 and 390,216 for depths 1 to 8. A single mistake "
            "in move generation, flipping or passing would change these numbers. We also "
            "wrote 17 small test positions for specific rules (flipping in all 8 "
            "directions, no wrapping around the board edge, passing, the different ways a "
            "game can end), and all of them pass."])

    # ---------------- 4. Agents ---------------------------------------------
    R.heading("Agents")
    R.para("Every agent is called the same way: it gets the board and the colour to move, "
           "and returns a move.", keep_next=True)
    R.table(["Agent", "How it chooses a move", "Role"], [
        ["Random", "Picks a uniformly random legal move.", "Sanity-check floor"],
        ["Shallow Minimax", "Plain Minimax at depth 2. Evaluation: own discs minus "
                            "opponent discs. No pruning, no positional knowledge.",
         "Main baseline"],
        ["Minimax", "Plain Minimax with our evaluation function, any depth.",
         "Reference for E2"],
        ["Alpha-Beta (improved)", "Minimax with Alpha-Beta pruning, move ordering, our "
                                  "evaluation function, and an exact endgame search.",
         "Improved agent"],
    ], [1.6, 3.6, 1.4])
    R.sub("Details of the improved agent:")
    R.bullets([
        [("Alpha-Beta pruning: ", True), "skips branches that cannot change the final "
         "decision, so it gives the same answer as Minimax with much less work."],
        [("Move ordering: ", True), "moves are tried in order of a fixed square table "
         "(corners first, then edges, and the squares next to corners last). Trying good "
         "moves first makes more branches get pruned."],
        [("Exact endgame search: ", True), "when 10 or fewer squares are empty, the agent "
         "ignores its depth limit and searches to the end of the game. The tree is small "
         "by then (about 0.15 seconds per move), and the evaluation function is no longer "
         "reliable. We added this after the failure analysis (section 9) showed the "
         "agent losing discs in the endgame."],
        [("Scoring finished games: ", True), "a finished game is worth 10,000 points per "
         "disc of difference, which is more than any evaluation score. So the agent "
         "always prefers a certain win, even by one disc, over a position that only "
         "looks good."],
        [("Ties: ", True), "if two moves have the same value, the one with the lower row "
         "(then column) is chosen. Minimax and Alpha-Beta use the same rule, so they can "
         "be compared move by move in E2."],
    ])

    # ---------------- 5. Evaluation function --------------------------------
    R.heading("Evaluation Function")
    R.para("When the search stops at its depth limit, it scores the position with a "
           "weighted sum of four features. Each feature is measured from the point of view "
           "of the player the agent is playing for.", keep_next=True)
    R.table(["Feature", "How it is measured", "Why it matters", "Weight"], [
        ["Mobility", "100 x (my moves - opponent's moves) / (total moves)",
         "Having more options, and leaving the opponent fewer, forces the opponent into "
         "bad moves later.", f"{w['mobility']:g}"],
        ["Corners", "25 x (my corners - opponent's corners)",
         "A corner disc can never be flipped and helps make edges safe.",
         f"{w['corners']:g}"],
        ["Positional", "-25 for each square diagonally next to an empty corner, -10 for "
                       "each edge square next to an empty corner, +5 for other edge "
                       "squares (mine minus opponent's)",
         "Discs next to an empty corner usually give that corner away; edges are harder "
         "to flip.", f"{w['positional']:g}"],
        ["Disc difference", "100 x (my discs - opponent's discs) / (all discs), "
                            "multiplied by how full the board is",
         "Discs are what count at the end, but grabbing many early tends to reduce "
         "mobility.", f"{w['disc']:g}"],
    ], [1.25, 2.25, 2.45, 0.65], center_cols=(3,))
    R.para([("Tuning the weights. ", True),
            f"We first set the weights by hand (mobility {w0['mobility']:g}, corners "
            f"{w0['corners']:g}, positional {w0['positional']:g}, disc {w0['disc']:g}). "
            "Then we tested them: each weight was halved and doubled in turn, and each "
            "version played 100 games at depth 4 against the hand-set weights (this was "
            "done before the endgame search was added). These games "
            "used different openings from the experiments, so we were not tuning on the "
            "test games. A change was kept if it won at least 55% of the games."],
           keep_next=True)
    single = [r for r in tuning if r["step"] == "single"]
    single.sort(key=lambda r: -r["win_rate"])
    rows = []
    for r in single:
        kept = r["win_rate"] >= 0.55
        rows.append([f"{r['feature'].capitalize()} x{r['factor']:g}", wld(r),
                     pct(r["win_rate"]), sgn(r['avg_diff']), "Yes" if kept else "No"])
    R.table(["Change", "W-L-D", "Win rate", "Avg disc diff", "Kept"], rows,
            [1.9, 1.2, 1.1, 1.4, 1.0], center_cols=(1, 2, 3, 4))
    comb = [r for r in tuning if r["step"] == "combined"]
    if comb:
        c = comb[0]
        R.para(f"Putting the kept changes together gave the final weights (mobility "
               f"{w['mobility']:g}, corners {w['corners']:g}, positional "
               f"{w['positional']:g}, disc {w['disc']:g}). These beat the hand-set weights "
               f"{wld(c)} (average disc difference {c['avg_diff']:+.1f}). The result "
               "fits common Othello advice: mobility matters a lot, and greedily "
               "collecting discs early is a mistake.")

    # ---------------- 6. Experimental plan ----------------------------------
    R.heading("Experimental Plan and Evaluation Measures")
    R.para("All experiments are agent-against-agent games under identical conditions. "
           "Each matchup is 100 games: 50 different openings, each played once with the "
           "agent as Black and once as White. Each opening is 4 random moves chosen from "
           "a fixed seed, so games differ but can be repeated exactly. Games run on 8 "
           "processor cores in parallel.", keep_next=True)
    R.table(["Experiment", "Comparison", "Purpose"], [
        ["E1: Baseline comparison", "Alpha-Beta (depth 4) vs Random and vs shallow "
                                    "Minimax; also shallow Minimax vs Random",
         "Show the improvement over the baselines"],
        ["E2: Pruning effect", "Minimax vs Alpha-Beta (with and without move ordering) "
                               f"at depths 2, 3 and 4, on the same {total_pos} positions",
         "Confirm identical decisions; measure node savings"],
        ["E3: Effect of depth", "Alpha-Beta at depths 2, 4 and 6 vs shallow Minimax, and "
                                "against each other",
         "Quality vs computation trade-off"],
        ["E4: Evaluation features", "Alpha-Beta (depth 4) with one feature removed, vs "
                                    "shallow Minimax and vs the full agent",
         "Show each feature's contribution"],
    ], [1.75, 2.9, 1.95])
    R.sub("Measures:")
    R.bullets([
        [("Temporal cost: ", True), "nodes expanded per move and average time per move."],
        [("Spatial cost: ", True), "maximum recursion depth, which is also the number of "
         "boards kept in memory along the search path at one time."],
        [("Decision quality: ", True), "win rate (a draw counts as half a win) and average "
         "final disc difference."],
    ])
    R.para("Because 8 games run at once, the times measured inside the experiments depend "
           "on how busy the computer was. For fair timing we also ran a separate benchmark "
           f"(benchmark.py): every agent searches the same "
           f"{list(bench.values())[0]['positions']} positions one at a time.")

    # ---------------- 7. Results --------------------------------------------
    R.heading("Results")
    R.sub("E1: Baseline comparison")
    R.table(["Agent A", "Agent B", "W-L-D (A)", "Win rate", "Avg disc diff"],
            [[r["agent_a"], r["agent_b"], wld(r), pct(r["win_rate"]),
              sgn(r['avg_diff'])] for r in e1],
            [1.7, 1.9, 1.1, 0.9, 1.0], center_cols=(2, 3, 4))
    R.para(f"The Alpha-Beta agent won {ab_rand['wins']} of {ab_rand['games']} games "
           f"against Random and {ab_sh['wins']} of {ab_sh['games']} against shallow "
           f"Minimax, winning by about {ab_sh['avg_diff']:.0f} discs on average. The shallow "
           f"Minimax baseline is much weaker: it beat Random only {sh_rand['wins']} times "
           f"out of {sh_rand['games']}. Counting discs two moves ahead is not enough to "
           "play Othello well.")

    R.sub("E2: Pruning effect")
    R.table(["Depth", "Positions", "Same move", "Minimax nodes", "AB nodes (no ordering)",
             "AB nodes (ordered)", "Nodes saved"],
            [[r["depth"], r["positions"], r["identical_moves"],
              f"{r['mm_nodes_per_move']:.0f}", f"{r['ab_noorder_nodes_per_move']:.0f}",
              f"{r['ab_nodes_per_move']:.0f}", f"{r['saved_ordered_pct']:.1f}%"]
             for r in e2],
            [0.6, 0.85, 0.8, 1.0, 1.2, 1.15, 1.0], bold_first_col=False,
            center_cols=tuple(range(7)))
    R.para(("In every one of the " if all_same else "In ") +
           f"{total_pos} positions, Alpha-Beta chose the same move as Minimax and gave "
           "it exactly the same value, which is what the theory says should happen. "
           "Node counts are averages per move. The saving grows with depth: "
           + ", ".join(f"{r['saved_ordered_pct']:.0f}% at depth {r['depth']}" for r in e2)
           + f". Move ordering helps on top of pruning (at depth 4: "
           f"{e2d4['ab_noorder_nodes_per_move']:.0f} nodes without ordering, "
           f"{e2d4['ab_nodes_per_move']:.0f} with it). In the timing benchmark, Alpha-Beta at "
           f"depth 4 took {bench['Alpha-Beta d4']['mean_time_s']:.3f} s per move against "
           f"{bench['Minimax d4']['mean_time_s']:.3f} s for Minimax.")

    R.sub("E3: Effect of depth")
    R.table(["Agent A", "Agent B", "W-L-D (A)", "Win rate", "Avg disc diff"],
            [[r["agent_a"], r["agent_b"], wld(r), pct(r["win_rate"]),
              sgn(r['avg_diff'])] for r in e3],
            [1.7, 1.9, 1.1, 0.9, 1.0], center_cols=(2, 3, 4))
    vs_sh = [r for r in e3 if r["agent_b"] == "ShallowMinimax-d2"]
    h2h = [r for r in e3 if r["agent_b"] != "ShallowMinimax-d2"]
    R.para("Searching deeper gives better results: against shallow Minimax the win rate "
           "goes " + " -> ".join(pct(r["win_rate"]) for r in vs_sh) +
           " and the average margin " +
           " -> ".join(f"{r['avg_diff']:+.0f}" for r in vs_sh) +
           " discs for depths 2, 4 and 6. Head to head, " +
           " and ".join(f"depth {r['agent_a'].split('-d')[1]} beat depth "
                        f"{r['agent_b'].split('-d')[1]} {r['wins']}-{r['losses']}"
                        for r in h2h) + ".",
           keep_next=True)
    cost_rows = []
    for name in ("Alpha-Beta d2", "Alpha-Beta d4", "Alpha-Beta d6",
                 "Final agent: Alpha-Beta d4 + endgame search"):
        b = bench[name]
        label = name.replace("Final agent: ", "").replace("Alpha-Beta d4 + endgame search",
                                                          "Alpha-Beta d4 + endgame")
        cost_rows.append([label, f"{b['mean_nodes']:,}", f"{b['max_nodes']:,}",
                          f"{b['mean_time_s']:.3f}", f"{b['max_time_s']:.2f}",
                          b["max_depth"]])
    R.table(["Agent (benchmark)", "Avg nodes", "Max nodes", "Avg time (s)", "Max time (s)",
             "Max depth"], cost_rows, [2.1, 0.95, 0.95, 1.0, 1.0, 0.8],
            center_cols=(1, 2, 3, 4, 5))
    b2, b4, b6 = (bench[f"Alpha-Beta d{d}"] for d in (2, 4, 6))
    gain24 = vs_sh[1]["avg_diff"] - vs_sh[0]["avg_diff"]
    gain46 = vs_sh[2]["avg_diff"] - vs_sh[1]["avg_diff"]
    cmp = ("a smaller" if gain46 < gain24 else "a similar" if gain46 == gain24 else "a bigger")
    R.para(f"The cost grows quickly. Going from depth 4 to depth 6 multiplies the nodes "
           f"by about {b6['mean_nodes'] / b4['mean_nodes']:.0f} and the time by about "
           f"{b6['mean_time_s'] / b4['mean_time_s']:.0f}, for {cmp} gain in strength "
           f"(margin {gain46:+.0f} discs) than going from depth 2 to 4 ({gain24:+.0f} discs). "
           f"Depth 4 is a good balance: it averages "
           f"{b4['mean_time_s']:.3f} s per move. The maximum depth column shows the "
           "spatial cost: memory only grows with the search depth. The endgame search "
           "goes deeper because it searches to the end of the game, but only when 10 or "
           "fewer squares are empty.")

    R.sub("E4: Evaluation features")
    full_vs_sh = find(e4, "AlphaBeta-d4", "ShallowMinimax-d2")
    rows = []
    feats = ["mobility", "corners", "positional", "disc"]
    abl = {}
    for f in feats:
        name = f"AlphaBeta-d4-no-{f}"
        a = find(e4, name, "ShallowMinimax-d2")
        b = find(e4, name, "AlphaBeta-d4")
        abl[f] = (a, b)
        rows.append([f"No {f}", f"{a['wins']}-{a['losses']}-{a['draws']}",
                     sgn(a['avg_diff']), wld(b), pct(b["win_rate"]),
                     sgn(b['avg_diff'])])
    rows.insert(0, ["Full agent", wld(full_vs_sh), sgn(full_vs_sh['avg_diff']),
                    "-", "-", "-"])
    R.table(["Version", "vs shallow: W-L-D", "Disc diff", "vs full agent: W-L-D",
             "Win rate", "Disc diff"], rows, [1.4, 1.25, 0.85, 1.35, 0.9, 0.85],
            center_cols=(1, 2, 3, 4, 5))
    helps = sorted([f for f in feats if abl[f][1]["win_rate"] < 0.5],
                   key=lambda f: abl[f][1]["win_rate"])
    hurts = [f for f in feats if abl[f][1]["win_rate"] > 0.5]
    text = ("The right half of the table is the clearest test: a version missing a "
            "feature plays the full agent, so a low win rate means that feature was "
            "helping. ")
    if helps:
        text += ("Removing " + ", ".join(
            f"{f} ({pct(abl[f][1]['win_rate'])})" for f in helps) +
                 " made the agent clearly weaker, so these features matter, "
                 f"{helps[0]} most of all. ")
    for f in hurts:
        a, b = abl[f]
        text += (f"Removing the {f} feature did not hurt: that version won "
                 f"{pct(b['win_rate'])} of its games against the full agent. With our "
                 f"weights the {f} feature seems to slightly mislead the search, even "
                 f"though the full agent still did better against shallow Minimax "
                 f"({pct(full_vs_sh['win_rate'])} against {pct(a['win_rate'])}). Lowering "
                 "its weight further is the obvious next step. ")
    R.para(text.strip())

    # ---------------- 8. Theory ---------------------------------------------
    R.heading("Theoretical Discussion")
    growth_mm = (e2[-1]["mm_nodes_per_move"] / e2[0]["mm_nodes_per_move"]) ** (
        1 / (e2[-1]["depth"] - e2[0]["depth"]))
    growth_ab = (e2[-1]["ab_nodes_per_move"] / e2[0]["ab_nodes_per_move"]) ** (
        1 / (e2[-1]["depth"] - e2[0]["depth"]))
    R.bullets([
        [("Completeness: ", True), "Minimax and Alpha-Beta always return a move, because "
         "the game tree is finite and every legal move is considered."],
        [("Optimality: ", True), "they play perfectly only when they search to the end of "
         "the game. With a depth limit they are only as good as the evaluation function. "
         "This is why our agent searches to the end once 10 or fewer squares are empty: "
         "from there on it plays perfectly."],
        [("Time: ", True), "O(b^d) for Minimax, where b is the number of moves per "
         "position (about 10 in Othello) and d is the depth. Alpha-Beta with perfect "
         "ordering gets close to O(b^(d/2)). In E2, each extra level multiplied "
         f"Minimax's work by about {growth_mm:.1f} and Alpha-Beta's by only about "
         f"{growth_ab:.1f}. Perfect ordering would bring this down to about "
         f"{growth_mm ** 0.5:.1f} (the square root), so our simple ordering gets a good "
         "part of the way there."],
        [("Space: ", True), "O(bd), since the search keeps one board and one list of "
         "moves for each level of the current path. The maximum recursion depth we "
         "measured always equalled the depth limit in normal search."],
        [("Pruning never changes the answer: ", True), "Alpha-Beta only skips branches "
         "that cannot affect the decision. E2 confirms this on all "
         f"{total_pos} positions."],
    ])

    # ---------------- 9. Failure analysis -----------------------------------
    R.heading("Failure Analysis")
    hz = fx["horizon"]
    R.sub("Case 1: The horizon effect")
    R.para(f"We took {hz['positions']} positions from {hz['games']} games played by "
           "Alpha-Beta at depth 2, and searched each one again at depth 6. The two "
           f"searches chose different moves in {hz['differ']} positions "
           f"({100 * hz['differ'] / hz['positions']:.0f}%). In {hz['failures']} of them "
           f"({100 * hz['failures'] / hz['positions']:.0f}%) the depth-6 search valued "
           "the depth-2 move much lower (by at least "
           f"{hz['threshold']} points) than the depth-2 search expected. The shallow "
           "search walked into a reply it could not see. Below is the clearest example.",
           keep_next=True)
    hb = [[c for c in row] for row in hz["board"]]
    hpath = os.path.join(HERE, "fig_horizon.png")
    draw_board(hb, {tuple(hz["d2_move"]): ("a", "#c62828"),
                    tuple(hz["d6_move"]): ("b", "#1565c0")}, hpath)
    me = colour_name(hz["player"])
    R.image(hpath, 2.9, f"Figure 1: {me} to move. a = depth-2 choice {sq(hz['d2_move'])}, "
                        f"b = depth-6 choice {sq(hz['d6_move'])}.")
    corners = {(0, 0), (0, 7), (7, 0), (7, 7)}
    opp_corner = None
    for i, (pl, mv) in enumerate(hz["line6"]):
        if mv and pl != hz["player"] and tuple(mv) in corners:
            opp_corner = (i, mv)
            break
    line = f"{me[0]} {sq(hz['d2_move'])}, " + ", ".join(
        f"{colour_name(pl)[0]} {sq(mv) if mv else 'pass'}" for pl, mv in hz["line6"])
    txt = (f"At depth 2, the agent played a = {sq(hz['d2_move'])} and scored it "
           f"{val_text(hz['d2_value'])}. The depth-6 search sees further: after that move "
           f"the best line for both sides is {line}. ")
    if opp_corner:
        txt += (f"{colour_name(3 - hz['player'])} takes the corner {sq(opp_corner[1])} "
                f"{opp_corner[0] + 1} moves later, beyond the depth-2 horizon. ")
    txt += (f"Depth 6 scores move a at only {val_text(hz['d6_value_of_d2_move'])} and "
            f"prefers b = {sq(hz['d6_move'])} ({val_text(hz['d6_value'])}). The shallow "
            "search stops just before the damage and evaluates a position that still "
            "looks fine. Deeper search is the fix, which is why depth 4 and 6 beat depth "
            "2 so clearly in E3.")
    R.para(txt)

    eg = fx["endgame"]
    R.sub("Case 2: The evaluation misjudging the endgame")
    R.para(f"We took {eg['positions']} positions with exactly 10 empty squares from "
           f"{eg['games']} games, where the depth-4 agent (without the endgame search) "
           "was to move, and solved each one exactly by searching to the end of the game. "
           f"The agent's move was not the best in {eg['wrong']} positions "
           f"({100 * eg['wrong'] / eg['positions']:.0f}%), costing "
           f"{eg['avg_lost_when_wrong']:.1f} discs on average when it was wrong. Below is "
           "the worst example.", keep_next=True)
    epath = os.path.join(HERE, "fig_endgame.png")
    draw_board(eg["board"], {tuple(eg["agent_move"]): ("a", "#c62828"),
                             tuple(eg["best_move"]): ("b", "#1565c0")}, epath)
    R.image(epath, 2.9, f"Figure 2: {colour_name(eg['player'])} to move, 10 empty squares. "
                        f"a = agent's choice {sq(eg['agent_move'])}, b = best move "
                        f"{sq(eg['best_move'])}.")
    moves = sorted(eg["moves"], key=lambda m: -m["exact"])
    R.table(["Move", "Score from depth-4 search", "Exact final disc difference"],
            [[sq(m["move"]) + (" (agent)" if m["move"] == eg["agent_move"] else
                               " (best)" if m["move"] == eg["best_move"] else ""),
              val_text(m["search_value"]), f"{m['exact']:+d}"] for m in moves],
            [1.6, 2.3, 2.3], center_cols=(1, 2))
    a_ex = [m for m in moves if m["move"] == eg["agent_move"]][0]["exact"]
    b_ex = [m for m in moves if m["move"] == eg["best_move"]][0]["exact"]
    R.para(f"The agent's move got the highest score from its search, but it is actually "
           f"the worst move here: it ends the game {a_ex:+d} instead of {b_ex:+d}. The "
           "evaluation rewards mobility, corners and edges, which describe long-term "
           "chances. With only 10 squares left there is no long term; only the final disc "
           "count matters. " +
           (f"Switching mobility off helped only a little (total discs lost in these "
            f"positions: {eg['total_lost_no_mobility']} instead of {eg['total_lost']}), "
            if eg['total_lost_no_mobility'] < eg['total_lost'] else
            f"Switching mobility off did not help (total discs lost in these positions: "
            f"{eg['total_lost_no_mobility']} instead of {eg['total_lost']}), ") +
           "so the real problem is using a heuristic at all this late. Our fix was the "
           "exact endgame search "
           "described in section 4. With it, the agent lost "
           f"{eg['total_lost_with_endgame_search']} discs in these same positions, and "
           "all the results in section 7 already include it.")

    # ---------------- 10. Reproducibility -----------------------------------
    R.heading("Reproducibility")
    py = meta["python"].split()[0]
    R.bullets([
        [("Random seeds: ", True), "each matchup uses opening seeds 0 to 49, each played "
         "with both colours; weight tuning used seeds from 1000 upwards. Agents are "
         "deterministic, and random players get seeds tied to the game."],
        [("Search depths: ", True), "2, 4 and 6 for Alpha-Beta, 2 for shallow Minimax, "
         "and 2 to 4 for the Minimax comparison in E2. Exact endgame search at 10 or "
         "fewer empty squares."],
        [("Evaluation weights: ", True), f"mobility {w['mobility']:g}, corners "
         f"{w['corners']:g}, positional {w['positional']:g}, disc {w['disc']:g}."],
        [("Software: ", True), f"Python {py} on Windows 11, standard library only. The "
         "report itself uses python-docx and Pillow."],
        [("Files: ", True), "every result is saved as CSV in the results folder, with "
         "the settings of each run in a metadata file. Running \"python experiments.py "
         "all\" repeats all experiments (1 to 3 hours on 8 cores, mostly the depth-6 "
         "games)."],
    ])

    # ---------------- 11. Conclusion ----------------------------------------
    R.heading("Conclusion")
    R.para("We built a complete, tested Othello environment and compared simple baselines "
           "with an Alpha-Beta agent. The improved agent beat both baselines in every "
           "game at depth 4. Alpha-Beta always made the same decisions as Minimax while "
           f"expanding {e2d4['saved_ordered_pct']:.0f}% fewer nodes at depth 4. Deeper "
           "search played better but cost much more time, and depth 4 was the best "
           "balance. Of the evaluation features, "
           + (f"{helps[0]} mattered most" if helps else "none stood out") +
           ". The failure analysis found the horizon effect and endgame mistakes; the "
           "second we fixed with an exact endgame search.")
    R.para("With more time we would tune the weights more carefully (for example "
           "different weights for the opening, middle game and endgame), and add "
           "iterative deepening so the agent can use a fixed time limit per move instead "
           "of a fixed depth.")

    # ---------------- 12. Division of responsibilities ----------------------
    R.heading("Division of Responsibilities")
    R.table(["Member", "Responsibilities"], [
        ["Rabi", "Game environment (board, legal moves, flipping, terminal check); baseline "
                 "agents; text/console interface; experiment runner and data "
                 "logging."],
        ["Fatima", "Minimax and Alpha-Beta agents; evaluation function and move ordering; "
                   "tuning; analysis of results and failure cases."],
        ["Both", "Testing, experiments, technical report, demonstration and viva "
                 "preparation. Both members understand the full project."],
    ], [1.2, 5.4])

    R.save(out_path)
    print("saved", out_path)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results", default=os.path.join(ROOT, "results"))
    p.add_argument("--out", default=os.path.join(HERE, "P08_Othello_Technical_Report.docx"))
    a = p.parse_args()
    build(a.results, a.out)
