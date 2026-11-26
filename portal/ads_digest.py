#!/usr/bin/env python3
"""Motionfy acquisition digest — all sources, to the Portal_GPU chat.

Fetches the whole partner picture from the local tracker API (Adjust proxy),
renders one image (blended KPIs + spend/day + installs/day stacked by source +
a per-source table + top Facebook creatives) and posts it to Telegram with a
clickable tracker link. Runs 2x/day via ads-digest.timer (12:00 & 19:00 MSK).
Use --dry to only render the PNG (no send).

Successor to fb_digest.py, which reported Facebook alone into the buying chat.
"""
import io, os, sys, json, time, urllib.request, urllib.parse, datetime
from PIL import Image, ImageDraw, ImageFont

# Posts as @SeperElasticContent_bot — the bot that already sits in Portal_GPU.
# (@fb_adjust_track_bot, used by the old buying-chat digest, is not a member.)
def _bot_token():
    env = "/home/claudeg/.claude/channels/telegram/.env"
    try:
        for line in open(env):
            if line.startswith("TELEGRAM_BOT_TOKEN="):
                return line.split("=", 1)[1].strip()
    except Exception:
        pass
    return os.getenv("TELEGRAM_BOT_TOKEN", "")

CHAT_ID   = "-1003853554186"          # Portal_GPU
TRACKER   = "https://portal.motionfy.app/track/"
API       = "http://127.0.0.1:8899/api/track/report"
FONT_DIR  = "/usr/share/fonts/truetype/dejavu/"
DAYS_BACK = 60                        # 61-day window including today (~2 months)
MRR_WINDOW = 30                       # rolling revenue window behind the MRR run-rate
X_LABEL_EVERY = 7                     # 61 day-ticks do not fit — label one per week

# palette (validated light) — chrome
BG=(244,246,251); CARD=(255,255,255); INK=(11,11,11); INK2=(82,81,78); MUTED=(137,135,129)
GRID=(232,234,240); GOOD=(12,143,10); BAD=(208,59,59)
BORDER=(224,228,238); GREENBG=(233,248,237); HEADBG=(247,249,253)
# categorical slots 1,2,3,4,5,7,8 in documented order (slot 6 green is skipped —
# it collides with the GOOD status color). Adjacent-pair CVD/contrast gates are
# the documented ones for this ordering; sources are also named in the legend and
# spelled out in the table, so identity is never carried by color alone.
S_BLUE=(42,120,214); S_ORANGE=(235,104,52); S_AQUA=(27,175,122); S_YELLOW=(237,161,0)
S_MAGENTA=(232,123,164); S_VIOLET=(74,58,167); S_RED=(227,73,72)
BLUE=S_BLUE; VIOLET=S_VIOLET

# partner -> (label, color). Color follows the entity, never its rank.
PARTNERS = {
    "facebook":      ("Facebook",     S_BLUE),
    "adwords":       ("Google Ads",   S_ORANGE),
    "Organic":       ("Органика",     S_AQUA),
    "facebook_web":  ("Facebook Web", S_YELLOW),
    "tiktok":        ("TikTok",       S_MAGENTA),
}
SPARE = [S_VIOLET, S_RED]             # for networks that appear later
OTHER = ("Другие", MUTED)
SUM_KEYS = ("clicks", "installs", "cost", "revenue", "events",
            "subscription_started_events", "tokens_purchased_events")

def F(name, size): return ImageFont.truetype(FONT_DIR+name, size)
R = "DejaVuSans.ttf"; B = "DejaVuSans-Bold.ttf"

def fetch(dims, partner, d_from, d_to):
    q = urllib.parse.urlencode({"dimensions":dims,"partner":partner,"from":d_from,"to":d_to,"sort":"-cost"})
    last = None
    for attempt in range(4):  # Adjust/DNS can blip — retry with backoff
        try:
            with urllib.request.urlopen(f"{API}?{q}", timeout=90) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(5 * (attempt + 1))
    raise last

def f_(v):
    try: return float(v or 0)
    except (TypeError, ValueError): return 0.0

def money(v): return "$"+f"{f_(v):,.2f}"
def num(v):   return f"{int(round(f_(v))):,}"
def xf(v):    return f"{f_(v):.2f}×"
def dash(s, ok): return s if ok else "—"

def nice_max(v, step):
    """Round the axis top up to a clean step so the peak label clears the gridline."""
    import math
    return max(step, math.ceil((v * 1.12) / step) * step)

def _sum_rows(rows):
    """Totals over an explicit row set — the API's own totals cover the fetched range,
    which is wider than the window we report."""
    t = {k: 0.0 for k in SUM_KEYS}
    for r in rows:
        for k in SUM_KEYS:
            t[k] += f_(r.get(k))
    return t


def _date_range(d_from, d_to):
    a = datetime.date.fromisoformat(d_from); b = datetime.date.fromisoformat(d_to)
    return [str(a + datetime.timedelta(days=i)) for i in range((b - a).days + 1)]


def derive(r):
    cost=f_(r.get("cost")); inst=f_(r.get("installs")); rev=f_(r.get("revenue"))
    subs=f_(r.get("subscription_started_events"))
    r["cpi"]  = cost/inst if inst else 0.0
    r["arpu"] = rev/inst if inst else 0.0
    r["roas"] = rev/cost if cost else 0.0
    r["cpa_sub"] = cost/subs if subs else 0.0
    return r

def style(partner, spare_idx):
    if partner in PARTNERS: return PARTNERS[partner], spare_idx
    if spare_idx < len(SPARE):
        return (partner[:14], SPARE[spare_idx]), spare_idx+1
    return OTHER, spare_idx

def short_creative(row):
    camp = row.get("campaign",""); cr = row.get("creative","")
    import re
    m = re.search(r"(\d{2}\.\d{2})\.\d{4}", camp)
    date = m.group(1) if m else ""
    ad = re.sub(r"\s*\(\d+\)\s*$", "", cr) or "—"
    return (f"{date} · {ad}" if date else ad)[:26]

def collect():
    today = datetime.date.today()
    d_from = str(today - datetime.timedelta(days=DAYS_BACK)); d_to = str(today)
    # The rolling MRR needs MRR_WINDOW days of runway before the first shown day,
    # so the fetch reaches further back than the report does.
    d_hist = str(today - datetime.timedelta(days=DAYS_BACK + MRR_WINDOW))
    dp        = fetch("day,partner", "all", d_hist, d_to)
    creatives = fetch("campaign,creative", "facebook", d_from, d_to)

    all_rows = dp.get("rows", [])
    # Everything except the MRR runway is reported on the visible window only, so the
    # KPI cards and the tables agree with the dates in the header.
    rows = [r for r in all_rows if r.get("day", "") >= d_from]
    totals = derive(_sum_rows(rows))

    # per-partner aggregate, ordered: known partners first (fixed order), then new ones
    agg = {}
    for r in rows:
        p = r.get("partner") or "—"
        a = agg.setdefault(p, {k: 0.0 for k in SUM_KEYS})
        for k in SUM_KEYS: a[k] += f_(r.get(k))
    known = [p for p in PARTNERS if p in agg]
    extra = sorted(p for p in agg if p not in PARTNERS)
    order = known + extra
    spare = 0; sources = []
    for p in order:
        (label, color), spare = style(p, spare)
        sources.append({"partner": p, "label": label, "color": color, **derive(agg[p])})

    # per-day series over the whole visible window, stacked in the fixed source order.
    # Days Adjust reports nothing for are still plotted, as zero — the x-axis has to
    # stay evenly spaced for the three day-charts to line up column for column.
    days = _date_range(d_from, d_to)
    by_day = {d: {} for d in days}
    for r in rows:
        if r.get("day") in by_day:
            by_day[r["day"]][r.get("partner")] = r
    spend_day = [(d, sum(f_(v.get("cost")) for v in by_day[d].values())) for d in days]
    rev_day   = [(d, sum(f_(v.get("revenue")) for v in by_day[d].values())) for d in days]
    inst_day  = [(d, [(s, f_(by_day[d].get(s["partner"], {}).get("installs"))) for s in sources]) for d in days]

    # MRR run-rate: revenue booked in the MRR_WINDOW days ending on each day. Adjust
    # reports billed revenue, not contract value, so this is a run-rate on real money
    # rather than an accounting MRR — labelled as such everywhere it is shown.
    rev_all = {}
    for r in all_rows:
        rev_all[r.get("day")] = rev_all.get(r.get("day"), 0.0) + f_(r.get("revenue"))
    mrr_day = []
    for d in days:
        w_from = str(datetime.date.fromisoformat(d) - datetime.timedelta(days=MRR_WINDOW - 1))
        mrr_day.append((d, sum(v for dd, v in rev_all.items() if w_from <= dd <= d)))
    mrr_now = mrr_day[-1][1] if mrr_day else 0.0
    mrr_prev = mrr_day[-1 - MRR_WINDOW][1] if len(mrr_day) > MRR_WINDOW else (mrr_day[0][1] if mrr_day else 0.0)
    subs_new = sum(f_(r.get("subscription_started_events")) for r in rows)
    subs_ren = sum(f_(r.get("subscription_renewed_events")) for r in rows)

    crows = [r for r in creatives.get("rows", []) if f_(r.get("cost")) > 0]
    crows.sort(key=lambda r: -f_(r.get("cost")))
    crows = crows[:12]
    return dict(d_from=d_from, d_to=d_to, totals=totals, sources=sources,
                spend_day=spend_day, rev_day=rev_day, inst_day=inst_day,
                mrr_day=mrr_day, mrr_now=mrr_now, mrr_prev=mrr_prev,
                subs_new=subs_new, subs_ren=subs_ren, creatives=crows)


def build_image(D):
    W = 1080; M = 40
    rowh = 38; chart_h = 168; mrr_h = 176
    n_src = len(D["sources"]); n_cre = len(D["creatives"])
    H = (118 + 96 + 32                       # header + KPI
         + (26 + chart_h + 16) * 2           # spend/day + revenue/day
         + 26 + chart_h + 30 + 16            # installs/day + source legend
         + 26 + mrr_h + 30                   # MRR run-rate + its dynamics
         + 44 + 34 + max(n_src,1)*rowh       # sources table
         + 44 + 34 + max(n_cre,1)*rowh + 40) # creatives table
    img = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(img)

    def rr(box, rad, fill, outline=None, width=1):
        d.rounded_rectangle(box, radius=rad, fill=fill, outline=outline, width=width)
    def txt(xy, s, font, fill, anchor="la"):
        d.text(xy, s, font=font, fill=fill, anchor=anchor)
    def tw(s, font): return d.textlength(s, font=font)

    t = D["totals"]
    # ---- header ----
    txt((M, 34), "Motionfy · Все источники", F(B,34), VIOLET)
    now_msk = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)+datetime.timedelta(hours=3)).strftime("%d.%m %H:%M")
    txt((M, 76), f"{D['d_from']} → {D['d_to']}  ·  обновлено {now_msk} МСК", F(R,17), MUTED)
    y = 118

    # ---- blended KPI cards ----
    kpi_h = 96
    kpis = [("SPEND", money(t.get("cost")), INK), ("INSTALLS", num(t.get("installs")), INK),
            ("CPI (blended)", money(t.get("cpi")), INK), ("REVENUE", money(t.get("revenue")), INK),
            ("ROAS", xf(t.get("roas")), GOOD if f_(t.get("roas"))>=1 else BAD),
            ("SUBS", num(t.get("subscription_started_events")), INK)]
    n=len(kpis); gap=14; cw=(W-2*M-(n-1)*gap)/n
    for i,(k,v,col) in enumerate(kpis):
        x=M+i*(cw+gap); rr((x,y,x+cw,y+kpi_h), 16, CARD, BORDER, 1)
        d.rectangle((x,y+14,x+4,y+kpi_h-14), fill=BLUE)
        vf = F(B,27)
        while tw(v, vf) > cw-30 and vf.size > 17:   # a 5-figure spend must not bleed out
            vf = F(B, vf.size-1)
        txt((x+16, y+18+(27-vf.size)//2), v, vf, col)
        txt((x+16, y+62), k, F(B,12), MUTED)
    y += kpi_h + 32

    # ---- day charts, three panels sharing one x-axis ----
    # Spend and revenue are two orders of magnitude apart, so they get one panel each
    # rather than a second y-axis: same day columns, same width, read top to bottom.
    px_pad_l, px_pad_r = 62, 16

    def day_panel(title, top, height, series, color, fmt, axis_step, label_peak=True):
        """One full-width bar panel over the shared day columns."""
        txt((M, top), title, F(B,14), MUTED)
        cy0 = top+26; cy1 = cy0+height
        rr((M,cy0,W-M,cy1), 16, CARD, BORDER, 1)
        pty = cy0+20; pby = cy1-32; ph = pby-pty
        px0, px1 = M+px_pad_l, W-M-16
        mx = nice_max(max([v for _,v in series]+[1.0]), axis_step)
        for fr in (0,.5,1):
            yy = pby-fr*ph; d.line((px0,yy,px1,yy), fill=GRID, width=1)
            txt((px0-8, yy), fmt(mx*fr), F(R,11), MUTED, anchor="rm")
        if not series:
            return cy1
        step=(px1-px0)/len(series); bwd=max(3, min(30, step-2))  # 2px gap between bars
        peak=max(v for _,v in series); last_i=len(series)-1
        for i,(dd,v) in enumerate(series):
            h=(v/mx)*ph; bx=px0+step*i+(step-bwd)/2
            if h>0:
                if h > 6: d.rounded_rectangle((bx,pby-h,bx+bwd,pby), radius=4, fill=color)
                else:     d.rectangle((bx,pby-h,bx+bwd,pby), fill=color)
            if label_peak and v>0 and v==peak:
                txt((bx+bwd/2, pby-h-4), fmt(v), F(B,12), INK2, anchor="mb")
            if i % X_LABEL_EVERY == 0 or i == last_i:
                txt((bx+bwd/2, pby+8), dd[5:], F(R,10), MUTED, anchor="ma")
        return cy1

    m0 = lambda v: f"${int(round(v)):,}"
    n0 = lambda v: f"{int(round(v)):,}"

    cy1 = day_panel("SPEND ПО ДНЯМ", y, chart_h, D["spend_day"], BLUE, m0, 50)
    y = cy1 + 16
    cy1 = day_panel("REVENUE ПО ДНЯМ", y, chart_h, D["rev_day"], VIOLET, m0, 10)
    y = cy1 + 16

    # ---- installs per day, stacked by source ----
    txt((M, y), "INSTALLS ПО ДНЯМ · ПО ИСТОЧНИКАМ", F(B,14), MUTED)
    cy0 = y+26; cy1 = cy0+chart_h
    rr((M,cy0,W-M,cy1), 16, CARD, BORDER, 1)
    pty = cy0+20; pby = cy1-32; ph = pby-pty
    px0, px1 = M+px_pad_l, W-M-16
    stacks = D["inst_day"]
    mx = nice_max(max([sum(v for _,v in per) for _,per in stacks]+[1.0]), 10)
    for fr in (0,.5,1):
        yy = pby-fr*ph; d.line((px0,yy,px1,yy), fill=GRID, width=1)
        txt((px0-8, yy), f"{int(mx*fr)}", F(R,11), MUTED, anchor="rm")
    if stacks:
        step=(px1-px0)/len(stacks); bwd=max(3, min(30, step-2))
        peak=max(sum(v for _,v in per) for _,per in stacks); last_i=len(stacks)-1
        for i,(dd,per) in enumerate(stacks):
            bx=px0+step*i+(step-bwd)/2; base=pby; tot=sum(v for _,v in per)
            segs=[(sc,v) for sc,v in per if v>0]
            for j,(sc,v) in enumerate(segs):
                h=(v/mx)*ph
                if h<=0: continue
                top=base-h; is_top = (j == len(segs)-1)
                if is_top and h > 8:      # rounded data-end only when it fits
                    d.rounded_rectangle((bx,top,bx+bwd,base), radius=4, fill=sc["color"])
                    d.rectangle((bx,top+4,bx+bwd,base), fill=sc["color"])
                else:
                    d.rectangle((bx,top,bx+bwd,base), fill=sc["color"])
                base = top-2   # surface gap between segments
            if tot>0 and tot==peak:
                txt((bx+bwd/2, pby-(tot/mx)*ph-6), f"{int(tot)}", F(B,12), INK2, anchor="mb")
            if i % X_LABEL_EVERY == 0 or i == last_i:
                txt((bx+bwd/2, pby+8), dd[5:], F(R,10), MUTED, anchor="ma")
    y = cy1 + 8

    # ---- legend (identity is never color-alone) ----
    lx = M
    for sc in D["sources"]:
        d.ellipse((lx, y+7, lx+11, y+18), fill=sc["color"])
        txt((lx+17, y+6), sc["label"], F(R,14), INK2)
        lx += 17 + tw(sc["label"], F(R,14)) + 26
    y += 30 + 16

    # ---- MRR: the number on the left, its dynamics on the right ----
    txt((M, y), f"MRR · RUN-RATE ПО ВЫРУЧКЕ ЗА {MRR_WINDOW} ДНЕЙ", F(B,14), MUTED)
    cy0 = y+26; cy1 = cy0+mrr_h
    card_w = 300
    rr((M,cy0,M+card_w,cy1), 16, CARD, BORDER, 1)
    rr((M+card_w+16,cy0,W-M,cy1), 16, CARD, BORDER, 1)
    d.rectangle((M,cy0+16,M+4,cy1-16), fill=VIOLET)
    mrr_now = f_(D.get("mrr_now")); mrr_prev = f_(D.get("mrr_prev"))
    txt((M+22, cy0+22), money(mrr_now), F(B,38), INK)
    delta = (mrr_now-mrr_prev)/mrr_prev*100 if mrr_prev else 0.0
    dcol = GOOD if delta >= 0 else BAD
    dtxt = (f"▲ +{delta:.0f}%" if delta >= 0 else f"▼ {delta:.0f}%") if mrr_prev else "— нет базы"
    txt((M+22, cy0+74), f"{dtxt} к пред. {MRR_WINDOW} дням", F(B,13), dcol)
    txt((M+22, cy0+104), f"подписок новых: {int(D.get('subs_new',0))}", F(R,14), INK2)
    txt((M+22, cy0+126), f"продлений: {int(D.get('subs_ren',0))}", F(R,14), INK2)
    txt((M+22, cy1-24), "оценка: выручка, а не контрактная база", F(R,11), MUTED)

    # dynamics line — one series, so the panel title names it and no legend is needed
    series = D.get("mrr_day", [])
    pty = cy0+20; pby = cy1-32; ph = pby-pty
    px0, px1 = M+card_w+16+62, W-M-16
    mx = nice_max(max([v for _,v in series]+[1.0]), 50)
    for fr in (0,.5,1):
        yy = pby-fr*ph; d.line((px0,yy,px1,yy), fill=GRID, width=1)
        txt((px0-8, yy), m0(mx*fr), F(R,11), MUTED, anchor="rm")
    if len(series) > 1:
        step=(px1-px0)/(len(series)-1)
        pts=[(px0+step*i, pby-(v/mx)*ph) for i,(dd,v) in enumerate(series)]
        d.line(pts, fill=VIOLET, width=2, joint="curve")
        ex,ey = pts[-1]
        d.ellipse((ex-5,ey-5,ex+5,ey+5), fill=CARD, outline=VIOLET, width=2)  # 2px surface ring
        txt((ex-6, ey-12), money(series[-1][1]), F(B,12), INK2, anchor="rb")
        last_i=len(series)-1
        for i,(dd,v) in enumerate(series):
            if i % X_LABEL_EVERY == 0 or i == last_i:
                txt((px0+step*i, pby+8), dd[5:], F(R,10), MUTED, anchor="ma")
    y = cy1 + 44

    # ---- sources table ----
    txt((M, y-30), "ИСТОЧНИКИ · весь трафик", F(B,14), MUTED)
    cols=[("Источник","dim",M+16),("Installs","r",474),("Spend","r",584),("CPI","r",684),
          ("Revenue","r",784),("ARPU","r",864),("ROAS","r",944),("Subs","r",W-M-16)]
    th=34+len(D["sources"])*rowh
    rr((M,y,W-M,y+th), 16, CARD, BORDER, 1)
    d.rounded_rectangle((M,y,W-M,y+34), radius=16, fill=HEADBG)
    d.rectangle((M,y+18,W-M,y+34), fill=HEADBG)
    for label,al,x in cols:
        txt((x,y+17), label.upper(), F(B,12), MUTED, anchor=("lm" if al=="dim" else "rm"))
    ry=y+34
    for s in D["sources"]:
        d.line((M+12,ry,W-M-12,ry), fill=GRID, width=1)
        paid = f_(s["cost"])>0
        roas = f_(s["roas"]); rcol = GOOD if roas>=1 else (BAD if paid else MUTED)
        d.ellipse((cols[0][2], ry+rowh/2-6, cols[0][2]+11, ry+rowh/2+5), fill=s["color"])
        txt((cols[0][2]+19, ry+rowh/2), s["label"], F(B,15), INK, anchor="lm")
        vals=[(num(s["installs"]),INK,cols[1][2]),(dash(money(s["cost"]),paid),INK2,cols[2][2]),
              (dash(money(s["cpi"]),paid),INK2,cols[3][2]),(money(s["revenue"]),INK2,cols[4][2]),
              (money(s["arpu"]),INK2,cols[5][2]),(dash(xf(roas),paid),rcol,cols[6][2]),
              (num(s["subscription_started_events"]),INK2,cols[7][2])]
        for sv,col,x in vals:
            txt((x, ry+rowh/2), sv, F(R,15), col, anchor="rm")
        ry+=rowh
    y = ry + 44

    # ---- creatives table (Facebook — the only source with creative-level cost) ----
    rows = D["creatives"]
    best = None
    cand = [r for r in rows if f_(r.get("installs"))>0]
    if cand:
        best = (max(cand, key=lambda r: f_(r.get("roas")))
                if any(f_(r.get("roas"))>0 for r in cand)
                else min(cand, key=lambda r: f_(r.get("cpi")) or 1e9))
    txt((M, y), "TOP CREATIVES · FACEBOOK  (лучший подсвечен)", F(B,14), MUTED); y+=26
    cols=[("Creative","dim",M+16),("Spend","r",M+430),("Inst","r",M+540),
          ("CPI","r",M+650),("Revenue","r",M+790),("ROAS","r",M+900),("Subs","r",W-M-16)]
    th=34+max(len(rows),1)*rowh
    rr((M,y,W-M,y+th), 16, CARD, BORDER, 1)
    d.rounded_rectangle((M,y,W-M,y+34), radius=16, fill=HEADBG)
    d.rectangle((M,y+18,W-M,y+34), fill=HEADBG)
    for label,al,x in cols:
        txt((x,y+17), label.upper(), F(B,12), MUTED, anchor=("lm" if al=="dim" else "rm"))
    ry=y+34
    for r in rows:
        is_best = best is not None and r is best
        if is_best: d.rectangle((M+1,ry,W-M-1,ry+rowh), fill=GREENBG)
        else: d.line((M+12,ry,W-M-12,ry), fill=GRID, width=1)
        roas=f_(r.get("roas")); rcol=GOOD if roas>=1 else (BAD if roas>0 else MUTED)
        vals=[(short_creative(r),"dim",INK,cols[0][2]),
              (money(r.get("cost")),"r",INK,cols[1][2]),(num(r.get("installs")),"r",INK2,cols[2][2]),
              (money(r.get("cpi")),"r",INK2,cols[3][2]),(money(r.get("revenue")),"r",INK2,cols[4][2]),
              (xf(roas),"r",rcol,cols[5][2]),(num(r.get("subscription_started_events")),"r",INK2,cols[6][2])]
        for sv,al,col,x in vals:
            fnt = F(B,15) if (al=="dim" or is_best) else F(R,15)
            if al=="dim" and is_best:
                txt((x, ry+rowh/2), "★", F(B,15), GOOD, anchor="lm")
                txt((x+22, ry+rowh/2), sv, fnt, col, anchor="lm")
            else:
                txt((x, ry+rowh/2), sv, fnt, col, anchor=("lm" if al=="dim" else "rm"))
        ry+=rowh
    if not rows:
        txt((M+16, ry+rowh/2), "нет открученных крео за период", F(R,15), MUTED, anchor="lm")

    buf=io.BytesIO(); img.save(buf, "PNG"); buf.seek(0)
    return buf


def _mrr_delta(D):
    now=f_(D.get("mrr_now")); prev=f_(D.get("mrr_prev"))
    if not prev: return "нет базы для сравнения"
    dl=(now-prev)/prev*100
    return f"{'+' if dl>=0 else ''}{dl:.0f}% к предыдущим {MRR_WINDOW} дням"


def caption(D):
    t=D["totals"]
    now_msk=(datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)+datetime.timedelta(hours=3)).strftime("%d.%m %H:%M")
    lines=[f"📊 <b>Motionfy · Все источники</b> — срез {D['d_from']} → {D['d_to']}", "",
           f"💰 Spend <b>{money(t.get('cost'))}</b>  ·  Installs <b>{num(t.get('installs'))}</b>  ·  CPI <b>{money(t.get('cpi'))}</b>",
           f"📈 Revenue <b>{money(t.get('revenue'))}</b>  ·  ROAS <b>{xf(t.get('roas'))}</b>  ·  Subs <b>{num(t.get('subscription_started_events'))}</b>",
           f"🔁 MRR run-rate <b>{money(D.get('mrr_now'))}</b> ({_mrr_delta(D)}) — выручка за последние {MRR_WINDOW} дней, продлений {int(D.get('subs_ren',0))}", ""]
    for s in sorted(D["sources"], key=lambda s: -f_(s["installs"])):
        if f_(s["cost"])>0:
            lines.append(f"• <b>{s['label']}</b> — {num(s['installs'])} инст · {money(s['cost'])} · CPI {money(s['cpi'])} · ROAS {xf(s['roas'])}")
        else:
            lines.append(f"• <b>{s['label']}</b> — {num(s['installs'])} инст · без затрат · ARPU {money(s['arpu'])}")
    lines += ["", f"🔗 <a href=\"{TRACKER}\">Открыть трекер</a> — фильтры по крео/кампаниям/дням/источникам",
              f"<i>обновлено {now_msk} МСК</i>"]
    return "\n".join(lines)


def send(buf, cap):
    import requests
    token=_bot_token()
    r=requests.post(f"https://api.telegram.org/bot{token}/sendPhoto",
                    data={"chat_id":CHAT_ID,"caption":cap,"parse_mode":"HTML"},
                    files={"photo":("ads_digest.png", buf, "image/png")}, timeout=60)
    print("telegram:", r.status_code, r.text[:200])
    return r.ok


if __name__=="__main__":
    D = collect()
    buf = build_image(D)
    if "--dry" in sys.argv:
        open("/home/claudeg/portal/ads_digest_preview.png","wb").write(buf.getvalue())
        print("wrote preview: /home/claudeg/portal/ads_digest_preview.png")
        print("totals:", {k: D["totals"].get(k) for k in ("cost","installs","revenue","roas")})
        print("sources:", [(s["label"], int(f_(s["installs"]))) for s in D["sources"]])
        print(caption(D))
    else:
        send(buf, caption(D))
