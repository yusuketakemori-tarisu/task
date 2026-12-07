"""入社者向けオンボーディング資料を、入社者リスト（Excel）から一人ずつ自動生成する.

実行:  python build_onboarding.py
入力:  入社者リスト.xlsx（1行 = 1人）、content.yaml（全員共通の内容）
出力:  output/オンボーディング資料_<氏名>.pptx

・新卒/中途の区分で「最初の1週間」「90日のゴール」「基本ルール」のスライドが切り替わります
・表紙、組織図（配属先を強調）、相談先（上長・メンター）は本人用に差し込まれます
"""

from pathlib import Path

import yaml
from openpyxl import load_workbook
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = Path(__file__).parent

# ---------------------------------------------------------------------------
# デザイン定義（新しいスタートをイメージした緑系）
# ---------------------------------------------------------------------------
FONT = "Meiryo"
PRIMARY = RGBColor(0x2C, 0x5F, 0x2D)    # フォレストグリーン（主色）
SECOND = RGBColor(0x6F, 0x9E, 0x4F)     # 若葉色（補助）
ACCENT = RGBColor(0xE8, 0x8F, 0x1A)     # サンオレンジ（強調・本人に関わる所）
LIGHT = RGBColor(0xF1, 0xF6, 0xEC)      # カード背景
TEXT = RGBColor(0x22, 0x2B, 0x22)
MUTED = RGBColor(0x66, 0x73, 0x66)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PALE = RGBColor(0xCF, 0xE3, 0xC2)       # 濃い背景上の淡色テキスト
LINE = RGBColor(0xB5, 0xC4, 0xAD)

SLIDE_W, SLIDE_H = 13.333, 7.5
X0, CONTENT_W = 0.6, 12.1


# ---------------------------------------------------------------------------
# 共通ヘルパー
# ---------------------------------------------------------------------------
def set_font(font, size=None, bold=None, color=None):
    """フォント指定。日本語は東アジアフォント(a:ea)も設定しないと反映されない."""
    font.name = FONT
    rpr = font._rPr
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = rpr.makeelement(qn("a:ea"), {})
        rpr.find(qn("a:latin")).addnext(ea)
    ea.set("typeface", FONT)
    if size is not None:
        font.size = Pt(size)
    if bold is not None:
        font.bold = bold
    if color is not None:
        font.color.rgb = color


def write(tf, paragraphs, size, color, bold, align, spacing):
    if isinstance(paragraphs, str):
        paragraphs = paragraphs.split("\n")  # 改行で段落を分ける
    tf.text = ""
    for i, item in enumerate(paragraphs):
        text, opt = (item, {}) if isinstance(item, str) else item
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = opt.get("align", align)
        if spacing:
            p.space_after = Pt(spacing)
        run = p.add_run()
        run.text = text
        set_font(run.font, opt.get("size", size), opt.get("bold", bold), opt.get("color", color))


def add_text(slide, x, y, w, h, paragraphs, size=16, color=TEXT, bold=False,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    write(tf, paragraphs, size, color, bold, align, spacing)
    return box


def add_shape(slide, x, y, w, h, fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08,
              text=None, size=16, color=WHITE, bold=True, align=PP_ALIGN.CENTER):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    shp.shadow.inherit = False  # テーマ既定の影を消す
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = radius
    if text is not None:
        tf = shp.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Inches(0.1)
        tf.margin_top = tf.margin_bottom = 0
        write(tf, text, size, color, bold, align, None)
    return shp


def add_line(slide, x1, y1, x2, y2, color=LINE, width=2):
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                    Inches(x2), Inches(y2))
    ln.line.color.rgb = color
    ln.line.width = Pt(width)
    return ln


def badge(slide, x, y, d, label, fill=ACCENT, size=16):
    """丸いアイコン（この資料のモチーフ）."""
    return add_shape(slide, x, y, d, d, fill, shape=MSO_SHAPE.OVAL, text=label, size=size)


class Deck:
    def __init__(self, hire, content):
        self.hire = hire
        self.c = content
        self.kind = hire["区分"]
        self.prs = Presentation()
        self.prs.slide_width = Inches(SLIDE_W)
        self.prs.slide_height = Inches(SLIDE_H)
        self.no = 0

    def new_slide(self, dark=False):
        self.no += 1
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])  # 白紙レイアウト
        bg = slide.background.fill
        bg.solid()
        bg.fore_color.rgb = PRIMARY if dark else WHITE
        return slide

    def content_slide(self, title, lead, notes):
        """本文スライドの共通枠: タイトル・リード文・フッターを毎回同じ位置に置く."""
        s = self.new_slide()
        add_text(s, X0, 0.45, CONTENT_W, 0.7, title, size=30, bold=True, color=PRIMARY)
        add_text(s, X0, 1.2, CONTENT_W, 0.45, lead, size=16, color=MUTED)
        add_text(s, X0, 6.95, 8, 0.3,
                 f"{self.c['company']['name']}  入社者ガイド（{self.hire['氏名']}さん用）",
                 size=10, color=MUTED)
        add_text(s, 11.2, 6.95, 1.5, 0.3, str(self.no), size=10, color=MUTED, align=PP_ALIGN.RIGHT)
        s.notes_slide.notes_text_frame.text = notes
        return s

    # -----------------------------------------------------------------------
    def cover(self):
        h, c = self.hire, self.c
        s = self.new_slide(dark=True)
        add_text(s, 0.9, 1.6, 11.5, 0.5, f"{h['入社日']} 入社", size=20, color=PALE)
        add_text(s, 0.9, 2.2, 11.5, 1.1, f"ようこそ、{h['氏名']}さん", size=48, bold=True, color=WHITE)
        add_text(s, 0.9, 3.5, 11.5, 0.5,
                 f"{c['company']['name']}へ。最初の90日に必要なことを、この1冊にまとめました",
                 size=20, color=WHITE)
        info = [("配属先", f"{h['配属本部']} {h['配属部署']}"), ("上長", h["上長"]),
                ("メンター", h["メンター"])]
        widths = [5.0, 2.9, 2.9]
        x = 0.9
        for (label, value), w in zip(info, widths):
            add_shape(s, x, 4.7, w, 1.2, RGBColor(0x3B, 0x73, 0x3C))
            add_text(s, x + 0.3, 4.88, w - 0.6, 0.35, label, size=14, color=PALE)
            add_text(s, x + 0.3, 5.25, w - 0.6, 0.5, value, size=20, bold=True, color=WHITE)
            x += w + 0.3
        add_text(s, 0.9, 6.6, 11.5, 0.4, "人事部 作成（Pythonで自動生成）", size=12, color=PALE)
        s.notes_slide.notes_text_frame.text = (
            f"{h['氏名']}さん（{self.kind}）向けに自動生成。入社者リストの行から差し込み。")

    def company(self):
        co = self.c["company"]
        s = self.content_slide(f"数字で見る{co['name']}",
                               "まずは会社の規模感をつかみましょう",
                               "会社の基本情報。数値はcontent.yamlで一元管理。")
        n = len(co["facts"])
        gap = 0.3
        w = (CONTENT_W - gap * (n - 1)) / n
        for i, (value, unit, label) in enumerate(co["facts"]):
            x = X0 + i * (w + gap)
            add_shape(s, x, 2.0, w, 2.5, LIGHT)
            box = add_text(s, x + 0.3, 2.35, w - 0.6, 1.0, str(value) if unit == "年" else f"{value:,}",
                           size=40, bold=True, color=PRIMARY)
            run = box.text_frame.paragraphs[0].add_run()
            run.text = f" {unit}"
            set_font(run.font, 18, False, MUTED)
            add_text(s, x + 0.3, 3.5, w - 0.6, 0.8, label, size=14, color=TEXT)
        add_shape(s, X0, 4.9, CONTENT_W, 1.5, LIGHT)
        badge(s, X0 + 0.35, 5.3, 0.7, "事")
        add_text(s, X0 + 1.35, 5.05, CONTENT_W - 1.7, 0.4, "事業内容", size=16, bold=True, color=PRIMARY)
        add_text(s, X0 + 1.35, 5.5, CONTENT_W - 1.7, 0.7, co["business"], size=16)

    def mvv(self):
        m = self.c["mvv"]
        s = self.content_slide("私たちが大切にしていること",
                               "迷ったときの判断基準になる、ミッション・ビジョン・バリューです",
                               "MVVの紹介。バリューは日々の行動指針として評価にも使われる。")
        cards = [
            ("M", "ミッション", "私たちの存在意義", m["mission"], m["mission_note"]),
            ("V", "ビジョン", "目指す姿", m["vision"], m["vision_note"]),
        ]
        w, gap, y = 3.8, 0.35, 1.95
        for i, (icon, head, sub, main, note) in enumerate(cards):
            x = X0 + i * (w + gap)
            add_shape(s, x, y, w, 4.6, LIGHT)
            badge(s, x + 0.4, y + 0.4, 0.7, icon, size=20)
            add_text(s, x + 1.3, y + 0.4, w - 1.6, 0.4, head, size=18, bold=True, color=PRIMARY)
            add_text(s, x + 1.3, y + 0.8, w - 1.6, 0.35, sub, size=12, color=MUTED)
            add_text(s, x + 0.4, y + 1.5, w - 0.8, 1.2, main, size=19, bold=True, color=TEXT)
            add_text(s, x + 0.4, y + 2.9, w - 0.8, 1.4, note, size=14, color=TEXT)
        x = X0 + 2 * (w + gap)
        add_shape(s, x, y, w, 4.6, PRIMARY)
        badge(s, x + 0.4, y + 0.4, 0.7, "V", size=20)
        add_text(s, x + 1.3, y + 0.4, w - 1.6, 0.4, "バリュー", size=18, bold=True, color=WHITE)
        add_text(s, x + 1.3, y + 0.8, w - 1.6, 0.35, "日々の行動指針", size=12, color=PALE)
        for j, v in enumerate(m["values"]):
            yy = y + 1.55 + j * 0.95
            add_shape(s, x + 0.4, yy, 0.5, 0.5, SECOND, shape=MSO_SHAPE.OVAL, text=str(j + 1), size=14)
            add_text(s, x + 1.1, yy, w - 1.4, 0.5, v, size=17, bold=True, color=WHITE,
                     anchor=MSO_ANCHOR.MIDDLE)

    def org_chart(self):
        org = self.c["organization"]
        mine = self.hire["配属本部"]
        s = self.content_slide("組織図とあなたの配属先",
                               f"{self.hire['氏名']}さんは{mine}・{self.hire['配属部署']}の一員になります",
                               "配属先の本部と部署を自動で強調表示している。線はコネクタで描画。")
        top_w, top_y = 3.2, 1.95
        add_shape(s, (SLIDE_W - top_w) / 2, top_y, top_w, 0.75, PRIMARY, text=org["top"], size=18)
        depts = list(org["departments"].items())
        n, gap = len(depts), 0.35
        w = (CONTENT_W - gap * (n - 1)) / n
        bar_y, box_y = 3.05, 3.4
        centers = [X0 + i * (w + gap) + w / 2 for i in range(n)]
        add_line(s, SLIDE_W / 2, top_y + 0.75, SLIDE_W / 2, bar_y)
        add_line(s, centers[0], bar_y, centers[-1], bar_y)
        for i, (dept, teams) in enumerate(depts):
            x = X0 + i * (w + gap)
            is_mine = dept == mine
            add_line(s, centers[i], bar_y, centers[i], box_y, ACCENT if is_mine else LINE)
            add_shape(s, x, box_y, w, 0.8, ACCENT if is_mine else SECOND, text=dept, size=18)
            for j, team in enumerate(teams):
                yy = box_y + 1.05 + j * 0.62
                team_mine = is_mine and team == self.hire["配属部署"]
                add_shape(s, x + 0.25, yy, w - 0.5, 0.5,
                          RGBColor(0xFC, 0xE9, 0xD0) if team_mine else LIGHT,
                          text=team, size=14, color=TEXT, bold=team_mine)
            if is_mine:
                add_text(s, x, box_y + 1.05 + len(teams) * 0.62 + 0.05, w, 0.4,
                         "▲ あなたの配属先", size=14, bold=True, color=ACCENT, align=PP_ALIGN.CENTER)

    def first_week(self):
        days = self.c["first_week"][self.kind]
        s = self.content_slide("最初の1週間の過ごし方",
                               f"{self.kind}入社の方向けのスケジュールです。焦らず一歩ずつ進めましょう",
                               f"{self.kind}用の1週間。content.yamlのfirst_week.{self.kind}から生成。")
        names = ["月", "火", "水", "木", "金"]
        row_h, gap, y0 = 0.78, 0.17, 1.95
        for i, (title, body) in enumerate(days):
            y = y0 + i * (row_h + gap)
            add_shape(s, X0, y, CONTENT_W, row_h, LIGHT)
            add_shape(s, X0 + 0.2, y + 0.14, 1.9, row_h - 0.28, ACCENT if i == 0 else PRIMARY,
                      text=f"{i + 1}日目（{names[i]}）", size=16)
            add_text(s, X0 + 2.5, y, 4.2, row_h, title, size=18, bold=True, color=PRIMARY,
                     anchor=MSO_ANCHOR.MIDDLE)
            add_text(s, X0 + 6.9, y, 5.0, row_h, body, size=16, anchor=MSO_ANCHOR.MIDDLE)

    def goals(self):
        goals = self.c["goals"][self.kind]
        s = self.content_slide("最初の90日のゴール",
                               "30日ごとに上長と振り返り、できるようになったことを確認します",
                               f"{self.kind}用の30/60/90日ゴール。")
        n = len(goals)
        w, overlap, y = 4.15, 0.18, 2.05
        for i, (head, body) in enumerate(goals):
            x = X0 + i * (w - overlap)
            shape = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
            fill = [SECOND, PRIMARY, ACCENT][i % 3]
            add_shape(s, x, y, w, 1.05, fill, shape=shape, text=f"{(i + 1) * 30}日後", size=22)
            add_text(s, x + 0.4, y + 1.45, w - 0.9, 0.9, head, size=20, bold=True, color=fill)
            add_text(s, x + 0.4, y + 2.3, w - 0.9, 1.6, body, size=15)
        add_shape(s, X0, 5.65, CONTENT_W, 0.85, LIGHT)
        add_text(s, X0 + 0.35, 5.65, CONTENT_W - 0.7, 0.85,
                 f"30日・60日・90日の節目に、上長の{self.hire['上長']}さんと1on1で振り返ります",
                 size=16, anchor=MSO_ANCHOR.MIDDLE)

    def key_points(self):
        kp = self.c["key_points"][self.kind]
        s = self.content_slide(kp["title"], kp["lead"], f"{self.kind}だけに表示されるスライド。")
        cw, chh, gx, gy, y0 = 5.9, 2.05, 0.3, 0.3, 1.95
        for i, (head, body) in enumerate(kp["items"]):
            x = X0 + (i % 2) * (cw + gx)
            y = y0 + (i // 2) * (chh + gy)
            add_shape(s, x, y, cw, chh, LIGHT)
            badge(s, x + 0.4, y + 0.4, 0.7, str(i + 1), size=20)
            add_text(s, x + 1.35, y + 0.4, cw - 1.7, 0.7, head, size=20, bold=True,
                     color=PRIMARY, anchor=MSO_ANCHOR.MIDDLE)
            add_text(s, x + 0.4, y + 1.3, cw - 0.8, 0.6, body, size=15)

    def tools(self):
        tools = self.c["tools"]
        s = self.content_slide("よく使う社内ツール",
                               "初日にアカウントが発行されます。「最初にやること」から始めてみましょう",
                               "ツール一覧は表で作成。行の背景は交互に色分け。")
        header = ["ツール", "用途", "最初にやること"]
        rows = len(tools) + 1
        tbl = s.shapes.add_table(rows, 3, Inches(X0), Inches(1.95), Inches(CONTENT_W),
                                 Inches(0.8 * rows)).table
        for i, w in enumerate([2.9, 4.0, 5.2]):
            tbl.columns[i].width = Inches(w)
        for r in range(rows):
            tbl.rows[r].height = Inches(0.8)

        def cell(r, c, text, bg, color=TEXT, bold=False):
            ce = tbl.cell(r, c)
            ce.fill.solid()
            ce.fill.fore_color.rgb = bg
            ce.vertical_anchor = MSO_ANCHOR.MIDDLE
            ce.margin_left = ce.margin_right = Inches(0.25)
            write(ce.text_frame, text, 16, color, bold, PP_ALIGN.LEFT, None)

        for c, h in enumerate(header):
            cell(0, c, h, PRIMARY, WHITE, True)
        for r, (name, use, first) in enumerate(tools, start=1):
            bg = WHITE if r % 2 else LIGHT
            cell(r, 0, name, bg, PRIMARY, True)
            cell(r, 1, use, bg)
            cell(r, 2, first, bg)

    def contacts(self):
        h, hr = self.hire, self.c["hr_contact"]
        s = self.content_slide("困ったときの相談先",
                               "ひとりで抱え込まないことがいちばん大切です。気軽に声をかけてください",
                               "上長・メンター名は入社者リストから差し込み。")
        people = [
            ("上長", h["上長"], f"{h['配属部署']}", "仕事の優先順位・目標・評価"),
            ("メンター", h["メンター"], "あなた専任の相談役", "日々の疑問や職場の困りごと"),
            ("人事", hr["name"], "管理本部 人事部", hr["note"]),
        ]
        w, gap, y = 3.8, 0.35, 1.95
        for i, (role, name, sub, when) in enumerate(people):
            x = X0 + i * (w + gap)
            add_shape(s, x, y, w, 4.55, LIGHT)
            initial = name[0]
            badge(s, x + (w - 1.3) / 2, y + 0.4, 1.3, initial,
                  fill=ACCENT if role == "メンター" else PRIMARY, size=32)
            add_text(s, x + 0.3, y + 1.9, w - 0.6, 0.35, role, size=14, bold=True,
                     color=ACCENT if role == "メンター" else SECOND, align=PP_ALIGN.CENTER)
            add_text(s, x + 0.3, y + 2.3, w - 0.6, 0.5, name, size=20 if role != "人事" else 17,
                     bold=True, align=PP_ALIGN.CENTER)
            add_text(s, x + 0.3, y + 2.85, w - 0.6, 0.35, sub, size=12, color=MUTED,
                     align=PP_ALIGN.CENTER)
            add_line(s, x + 0.5, y + 3.4, x + w - 0.5, y + 3.4, LINE, 1)
            add_text(s, x + 0.4, y + 3.6, w - 0.8, 0.8, when, size=14, align=PP_ALIGN.CENTER)

    def faq(self):
        s = self.content_slide("よくある質問",
                               "入社者から毎回いただく質問をまとめました",
                               "FAQはcontent.yamlに追記すれば増やせる（4件まで1枚に収まる）。")
        cw, chh, gx, gy, y0 = 5.9, 2.05, 0.3, 0.3, 1.95
        for i, (q, a) in enumerate(self.c["faq"][:4]):
            x = X0 + (i % 2) * (cw + gx)
            y = y0 + (i // 2) * (chh + gy)
            add_shape(s, x, y, cw, chh, LIGHT)
            badge(s, x + 0.35, y + 0.35, 0.55, "Q", fill=PRIMARY, size=16)
            add_text(s, x + 1.1, y + 0.35, cw - 1.4, 0.55, q, size=17, bold=True, color=PRIMARY,
                     anchor=MSO_ANCHOR.MIDDLE)
            badge(s, x + 0.35, y + 1.1, 0.55, "A", fill=ACCENT, size=16)
            add_text(s, x + 1.1, y + 1.1, cw - 1.4, 0.8, a, size=15)

    def closing(self):
        s = self.new_slide(dark=True)
        add_text(s, X0, 0.45, CONTENT_W, 0.7, "初日にやることチェックリスト", size=30, bold=True, color=WHITE)
        add_text(s, X0, 1.2, CONTENT_W, 0.45, "この4つが終われば、初日は大成功です", size=16, color=PALE)
        for i, item in enumerate(self.c["first_day_checklist"]):
            y = 2.0 + i * 0.95
            add_shape(s, X0, y, 7.2, 0.75, RGBColor(0x3B, 0x73, 0x3C))
            box = add_shape(s, X0 + 0.25, y + 0.18, 0.4, 0.4, WHITE, shape=MSO_SHAPE.RECTANGLE)
            box.line.color.rgb = PALE
            add_text(s, X0 + 0.95, y, 6.0, 0.75, item, size=17, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
        add_shape(s, 8.3, 2.0, 4.4, 3.6, ACCENT)
        add_text(s, 8.65, 2.3, 3.7, 3.0, [
            (f"{self.hire['氏名']}さん", {"size": 22, "bold": True}),
            ("一緒に働ける日を、", {"size": 20}),
            ("チーム全員で楽しみに", {"size": 20}),
            ("していました。", {"size": 20}),
            ("ようこそ！", {"size": 28, "bold": True}),
        ], color=WHITE, spacing=6)
        add_text(s, X0, 6.6, CONTENT_W, 0.4, f"{self.c['company']['name']} 人事部", size=12, color=PALE)
        s.notes_slide.notes_text_frame.text = "締め。チェックリストは印刷して使ってもらう想定。"

    def build(self):
        self.cover()
        self.company()
        self.mvv()
        self.org_chart()
        self.first_week()
        self.goals()
        self.key_points()
        self.tools()
        self.contacts()
        self.faq()
        self.closing()
        props = self.prs.core_properties
        props.title = f"入社者ガイド {self.hire['氏名']}さん"
        props.author = f"{self.c['company']['name']} 人事部"
        return self.prs


def load_hires(path):
    ws = load_workbook(path, read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    return [dict(zip(header, r)) for r in rows[1:] if r and r[0]]


def main():
    content = yaml.safe_load((HERE / "content.yaml").read_text(encoding="utf-8"))
    out_dir = HERE / "output"
    out_dir.mkdir(exist_ok=True)
    for hire in load_hires(HERE / "入社者リスト.xlsx"):
        if hire["区分"] not in ("新卒", "中途"):
            raise ValueError(f"区分は「新卒」か「中途」にしてください: {hire}")
        if hire["配属本部"] not in content["organization"]["departments"]:
            raise ValueError(f"配属本部が組織図にありません: {hire['配属本部']}")
        prs = Deck(hire, content).build()
        out = out_dir / f"オンボーディング資料_{hire['氏名'].replace(' ', '')}.pptx"
        prs.save(out)
        print(f"saved: {out.name}（{hire['区分']}・{len(prs.slides)}枚）")


if __name__ == "__main__":
    main()
