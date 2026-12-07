"""python-pptx で月次売上レポート（サンプル）を自動生成するスクリプト.

実行:  python generate_report.py   →  sales_report.pptx が出力されます。
DATA の数値を差し替えて再実行するだけで、グラフ・表・KPI がすべて更新されます。
"""

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

# ---------------------------------------------------------------------------
# データ（実務では CSV / Excel / DB から読み込む部分）
# ---------------------------------------------------------------------------
DATA = {
    "company": "サンプル株式会社",
    "period": "2026年11月",
    "months": ["12月", "1月", "2月", "3月", "4月", "5月",
               "6月", "7月", "8月", "9月", "10月", "11月"],
    "sales": [82, 78, 85, 88, 91, 87, 94, 97, 92, 99, 104, 112],  # 百万円
    "orders": 1284,
    "orders_prev": 1190,
    "regions": [("関東", 42), ("関西", 23), ("中部", 15), ("九州", 11), ("その他", 9)],
    "products": [  # 製品名, 目標, 実績（百万円）
        ("スタンダード", 40, 43.2),
        ("プレミアム", 30, 31.5),
        ("ライト", 20, 17.8),
        ("法人向け", 15, 13.9),
        ("オプション", 5, 5.6),
    ],
    "roadmap": [  # 時期, 施策, 状態
        ("10月", "冬季キャンペーン企画", "完了"),
        ("11月", "キャンペーン実施", "完了"),
        ("12月", "効果検証・ライト製品テコ入れ", "進行中"),
        ("1月", "全国展開", "予定"),
    ],
}

# ---------------------------------------------------------------------------
# デザイン定義
# ---------------------------------------------------------------------------
FONT = "Meiryo"
PRIMARY = RGBColor(0x0F, 0x4C, 0x5C)   # ディープティール（主色）
ACCENT = RGBColor(0xE3, 0x64, 0x14)    # オレンジ（強調）
SUB = RGBColor(0x5F, 0x9E, 0xA0)       # 補助色
LIGHT = RGBColor(0xEE, 0xF4, 0xF4)     # カード背景
TEXT = RGBColor(0x1F, 0x2D, 0x33)
MUTED = RGBColor(0x6B, 0x7C, 0x85)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GOOD = RGBColor(0x2E, 0x7D, 0x32)
BAD = RGBColor(0xC6, 0x28, 0x28)

SLIDE_W, SLIDE_H = 13.333, 7.5
TOTAL_SLIDES = 7


def set_font(font, size=None, bold=None, color=None, name=FONT):
    """フォント指定。日本語は東アジアフォント(a:ea)も設定しないと反映されない."""
    font.name = name
    rpr = font._rPr
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = rpr.makeelement(qn("a:ea"), {})
        rpr.find(qn("a:latin")).addnext(ea)
    ea.set("typeface", name)
    if size is not None:
        font.size = Pt(size)
    if bold is not None:
        font.bold = bold
    if color is not None:
        font.color.rgb = color


def add_text(slide, x, y, w, h, paragraphs, size=16, color=TEXT, bold=False,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=None):
    """テキストボックスを追加。paragraphs は文字列 or (文字列, {上書き設定}) のリスト."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    if isinstance(paragraphs, str):
        paragraphs = [paragraphs]
    for i, item in enumerate(paragraphs):
        text, opt = (item, {}) if isinstance(item, str) else item
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = opt.get("align", align)
        if spacing:
            p.space_after = Pt(spacing)
        run = p.add_run()
        run.text = text
        set_font(run.font, opt.get("size", size), opt.get("bold", bold), opt.get("color", color))
    return box


def add_box(slide, x, y, w, h, fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.fill.background()
    shp.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = radius
    return shp


def new_slide(prs, dark=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # 白紙レイアウト
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = PRIMARY if dark else WHITE
    return slide


def content_slide(prs, no, title, lead):
    """本文スライドの共通枠: タイトル・リード文・ページ番号を同じ位置に置く."""
    slide = new_slide(prs)
    add_text(slide, 0.6, 0.45, 12.1, 0.7, title, size=30, bold=True, color=PRIMARY)
    add_text(slide, 0.6, 1.2, 12.1, 0.45, lead, size=16, color=MUTED)
    add_text(slide, 11.2, 6.95, 1.5, 0.3, f"{no} / {TOTAL_SLIDES}", size=10,
             color=MUTED, align=PP_ALIGN.RIGHT)
    add_text(slide, 0.6, 6.95, 6, 0.3, f"{DATA['company']}  月次売上レポート",
             size=10, color=MUTED)
    return slide


def style_chart_text(chart, size=12):
    set_font(chart.font, size=size, color=MUTED)


# ---------------------------------------------------------------------------
# 各スライド
# ---------------------------------------------------------------------------
def slide_title(prs):
    s = new_slide(prs, dark=True)
    add_text(s, 0.9, 2.3, 11.5, 0.5, DATA["period"], size=20, color=RGBColor(0xB8, 0xD8, 0xD8))
    add_text(s, 0.9, 2.9, 11.5, 1.2, "月次売上レポート", size=48, bold=True, color=WHITE)
    add_text(s, 0.9, 4.2, 11.5, 0.5,
             "11月売上は過去12か月で最高の1.12億円、キャンペーン効果が鮮明に",
             size=20, color=WHITE)
    add_text(s, 0.9, 6.4, 11.5, 0.4, f"{DATA['company']}  営業企画部（Pythonで自動生成）",
             size=12, color=RGBColor(0xB8, 0xD8, 0xD8))
    s.notes_slide.notes_text_frame.text = "表紙。結論を先に伝える: 11月は過去最高の売上。"


def slide_summary(prs):
    sales = DATA["sales"]
    mom = (sales[-1] / sales[-2] - 1) * 100
    target = sum(p[1] for p in DATA["products"])
    rate = sales[-1] / target * 100
    orders_mom = (DATA["orders"] / DATA["orders_prev"] - 1) * 100

    s = content_slide(prs, 2, "サマリー", "売上・目標達成・受注件数の3指標がそろって前月を上回りました")
    kpis = [
        ("当月売上", f"{sales[-1]}", "百万円", f"前月比 +{mom:.1f}%"),
        ("目標達成率", f"{rate:.0f}", "%", f"目標 {target} 百万円"),
        ("受注件数", f"{DATA['orders']:,}", "件", f"前月比 +{orders_mom:.1f}%"),
    ]
    card_w, gap, x0, y0 = 3.8, 0.35, 0.6, 2.1
    for i, (label, value, unit, sub) in enumerate(kpis):
        x = x0 + i * (card_w + gap)
        add_box(s, x, y0, card_w, 3.0, LIGHT)
        add_text(s, x + 0.4, y0 + 0.35, card_w - 0.8, 0.4, label, size=16, bold=True, color=PRIMARY)
        box = add_text(s, x + 0.4, y0 + 0.9, card_w - 0.8, 1.2, value, size=60, bold=True,
                       color=ACCENT if i == 0 else PRIMARY)
        run = box.text_frame.paragraphs[0].add_run()
        run.text = f" {unit}"
        set_font(run.font, 18, False, MUTED)
        add_text(s, x + 0.4, y0 + 2.25, card_w - 0.8, 0.4, sub, size=14, color=MUTED)
    add_text(s, 0.6, 5.5, 12.1, 0.9,
             "▶ 次のアクション: 12月にライト製品（達成率89%）の販促を強化し、1月に全国展開へ",
             size=16, color=TEXT)
    s.notes_slide.notes_text_frame.text = "KPIの数値はすべてDATAから計算している。"


def slide_trend(prs):
    s = content_slide(prs, 3, "月次売上推移（直近12か月）",
                      "夏以降は右肩上がりで推移し、11月はキャンペーン効果で大きく伸びました")
    cd = CategoryChartData()
    cd.categories = DATA["months"]
    cd.add_series("売上（百万円）", DATA["sales"])
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.9),
                            Inches(8.4), Inches(4.8), cd)
    ch = gf.chart
    style_chart_text(ch)
    ch.has_legend = False
    plot = ch.plots[0]
    plot.gap_width = 60
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    set_font(dl.font, 11, False, TEXT)
    ser = plot.series[0]
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = SUB
    last = ser.points[len(DATA["sales"]) - 1]  # 最新月だけ強調色に
    last.format.fill.solid()
    last.format.fill.fore_color.rgb = ACCENT
    va = ch.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xDD, 0xE3, 0xE6)
    va.format.line.fill.background()
    va.minimum_scale = 0
    ch.category_axis.format.line.color.rgb = RGBColor(0xC0, 0xC8, 0xCC)

    # 右側コメント
    add_box(s, 9.4, 1.9, 3.3, 4.8, LIGHT)
    add_text(s, 9.7, 2.2, 2.7, 4.3, [
        ("ポイント", {"bold": True, "color": PRIMARY, "size": 18}),
        ("11月に過去最高を更新", {"bold": True}),
        "前月から+8百万円の大幅増",
        ("12か月で+37%の成長", {"bold": True}),
        "12月の82百万円から伸長",
        ("1月・8月の減少は季節要因", {"bold": True}),
        "例年と同じ傾向で懸念なし",
    ], size=14, spacing=8)
    s.notes_slide.notes_text_frame.text = (
        "グラフはPowerPoint上で編集可能なネイティブグラフ。右クリック→データの編集で数値も確認できる。")


def slide_region(prs):
    s = content_slide(prs, 4, "地域別売上構成",
                      "関東が4割強を占め、関東・関西の2地域で売上の3分の2を構成しています")
    cd = CategoryChartData()
    cd.categories = [r[0] for r in DATA["regions"]]
    cd.add_series("構成比", [r[1] / 100 for r in DATA["regions"]])
    gf = s.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Inches(0.6), Inches(1.9),
                            Inches(5.6), Inches(4.8), cd)
    ch = gf.chart
    style_chart_text(ch, 12)
    ch.has_legend = False
    colors = [PRIMARY, SUB, ACCENT, RGBColor(0x9C, 0xC5, 0xC6), RGBColor(0xC9, 0xD3, 0xD6)]
    ser = ch.plots[0].series[0]
    for i, c in enumerate(colors):
        pt = ser.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = c
        pt.format.line.color.rgb = WHITE

    # 右側: 凡例を兼ねた横棒リスト（図形で描画）
    x, y = 6.9, 2.2
    max_v = max(r[1] for r in DATA["regions"])
    for i, (name, v) in enumerate(DATA["regions"]):
        yy = y + i * 0.85
        add_box(s, x, yy + 0.08, 0.28, 0.28, colors[i], shape=MSO_SHAPE.OVAL)
        add_text(s, x + 0.45, yy, 1.3, 0.45, name, size=16, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        add_box(s, x + 1.8, yy + 0.06, 3.0 * v / max_v, 0.32, colors[i], radius=0.3)
        add_text(s, x + 1.9 + 3.0 * v / max_v, yy, 1.0, 0.45, f"{v}%", size=16,
                 bold=True, color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
    s.notes_slide.notes_text_frame.text = "右側の横棒は図形をデータから計算して配置している。"


def slide_products(prs):
    s = content_slide(prs, 5, "製品別の目標達成状況",
                      "5製品中3製品が目標を達成。ライトと法人向けが未達です")
    rows = DATA["products"]
    header = ["製品", "目標（百万円）", "実績（百万円）", "達成率", "判定"]
    n_rows = len(rows) + 2
    tbl = s.shapes.add_table(n_rows, len(header), Inches(0.6), Inches(1.9),
                             Inches(12.1), Inches(0.6 * n_rows)).table
    widths = [3.3, 2.4, 2.4, 2.0, 2.0]
    for i, w in enumerate(widths):
        tbl.columns[i].width = Inches(w)

    def fill(cell, text, bg, color=TEXT, bold=False, align=PP_ALIGN.RIGHT):
        cell.fill.solid()
        cell.fill.fore_color.rgb = bg
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = cell.margin_right = Inches(0.2)
        tf = cell.text_frame
        tf.text = ""
        p = tf.paragraphs[0]
        p.alignment = align
        r = p.add_run()
        r.text = text
        set_font(r.font, 15, bold, color)

    for c, h in enumerate(header):
        fill(tbl.cell(0, c), h, PRIMARY, WHITE, True, PP_ALIGN.LEFT if c == 0 else PP_ALIGN.RIGHT)

    tot_t = tot_a = 0
    for r, (name, target, actual) in enumerate(rows, start=1):
        rate = actual / target * 100
        tot_t += target
        tot_a += actual
        bg = WHITE if r % 2 else LIGHT
        ok = rate >= 100
        fill(tbl.cell(r, 0), name, bg, align=PP_ALIGN.LEFT, bold=True)
        fill(tbl.cell(r, 1), f"{target:.1f}", bg)
        fill(tbl.cell(r, 2), f"{actual:.1f}", bg)
        fill(tbl.cell(r, 3), f"{rate:.0f}%", bg, GOOD if ok else BAD, True)  # 条件付き書式
        fill(tbl.cell(r, 4), "達成" if ok else "未達", bg, GOOD if ok else BAD, True)

    last = n_rows - 1
    total_rate = tot_a / tot_t * 100
    for c, v in enumerate(["合計", f"{tot_t:.1f}", f"{tot_a:.1f}", f"{total_rate:.0f}%",
                           "達成" if total_rate >= 100 else "未達"]):
        fill(tbl.cell(last, c), v, RGBColor(0xD9, 0xE8, 0xE8), PRIMARY, True,
             PP_ALIGN.LEFT if c == 0 else PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = "達成率100%未満のセルを自動で赤字にしている（条件付き書式の代わり）。"


def slide_roadmap(prs):
    s = content_slide(prs, 6, "今後の施策スケジュール",
                      "12月に効果検証とライト製品のテコ入れを行い、1月に全国展開します")
    status_color = {"完了": SUB, "進行中": ACCENT, "予定": RGBColor(0xB0, 0xBC, 0xC2)}
    n = len(DATA["roadmap"])
    w, gap, x0, y0 = 3.05, -0.05, 0.6, 2.3
    for i, (when, what, status) in enumerate(DATA["roadmap"]):
        x = x0 + i * (w + gap)
        shape = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
        shp = add_box(s, x, y0, w, 1.1, status_color[status], shape=shape)
        tf = shp.text_frame
        tf.text = ""
        r = tf.paragraphs[0].add_run()
        r.text = when
        set_font(r.font, 22, True, WHITE)
        add_text(s, x + 0.35, y0 + 1.45, w - 0.6, 0.4, status, size=14, bold=True,
                 color=status_color[status] if status != "予定" else MUTED)
        add_text(s, x + 0.35, y0 + 1.9, w - 0.6, 1.0, what, size=16, color=TEXT)
    add_box(s, 0.6, 5.4, 12.1, 1.1, LIGHT)
    add_text(s, 0.9, 5.4, 11.5, 1.1,
             "12月のテコ入れ: ライト製品は価格訴求のWeb広告と、既存顧客向けのアップセル提案を並行して実施",
             size=16, color=TEXT, anchor=MSO_ANCHOR.MIDDLE)
    s.notes_slide.notes_text_frame.text = "矢印はオートシェイプ。状態（完了/進行中/予定）に応じて色を自動で切り替え。"


def slide_features(prs):
    s = new_slide(prs, dark=True)
    add_text(s, 0.6, 0.45, 12.1, 0.7, "この資料で使ったpython-pptxの機能", size=30, bold=True, color=WHITE)
    add_text(s, 0.6, 1.2, 12.1, 0.45, "すべてPythonスクリプト1本から生成。数値を差し替えて再実行すれば全スライドが更新されます",
             size=16, color=RGBColor(0xB8, 0xD8, 0xD8))
    items = [
        ("ネイティブグラフ", "棒グラフ・ドーナツ。PowerPointで編集できる本物のグラフ"),
        ("表と条件付き色分け", "達成率に応じてセルの文字色や判定を自動で切り替え"),
        ("図形とフロー図", "矢印・円・角丸。データから座標とサイズを計算"),
        ("日本語フォント指定", "東アジアフォントをXMLで指定してメイリオに統一"),
        ("発表者ノート", "各スライドに読み上げ用のメモを自動挿入"),
        ("データ連動", "KPI・前月比・合計はすべてデータから自動計算"),
    ]
    cw, ch_, gx, gy, x0, y0 = 3.8, 2.1, 0.35, 0.35, 0.6, 2.1
    for i, (head, body) in enumerate(items):
        x = x0 + (i % 3) * (cw + gx)
        y = y0 + (i // 3) * (ch_ + gy)
        add_box(s, x, y, cw, ch_, RGBColor(0x1A, 0x60, 0x72))
        add_box(s, x + 0.35, y + 0.4, 0.45, 0.45, ACCENT, shape=MSO_SHAPE.OVAL)
        add_text(s, x + 0.35, y + 0.4, 0.45, 0.45, str(i + 1), size=16, bold=True,
                 color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, x + 0.95, y + 0.4, cw - 1.2, 0.45, head, size=18, bold=True,
                 color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
        add_text(s, x + 0.35, y + 1.05, cw - 0.7, 0.9, body, size=14, color=RGBColor(0xDD, 0xEE, 0xEE))
    s.notes_slide.notes_text_frame.text = "締めのスライド。自動生成でできることのまとめ。"


def main():
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    prs.core_properties.title = f"月次売上レポート {DATA['period']}"
    prs.core_properties.author = DATA["company"]

    slide_title(prs)
    slide_summary(prs)
    slide_trend(prs)
    slide_region(prs)
    slide_products(prs)
    slide_roadmap(prs)
    slide_features(prs)

    out = "sales_report.pptx"
    prs.save(out)
    print(f"saved: {out} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
