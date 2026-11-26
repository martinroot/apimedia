#!/usr/bin/env python3
"""Facebook ad digest for the media-buying chat.
Fetches FB performance from the local tracker API, renders one clean image
(KPIs + spend-by-day + top creatives with best highlighted), and posts it to
Telegram with a clickable tracker link. Runs 2×/day via cron (09:00 & 16:00 UTC
= 12:00 & 19:00 MSK). Use --dry to only render the PNG (no send)."""
import io, sys, json, time, urllib.request, urllib.parse, datetime
from PIL import Image, ImageDraw, ImageFont
import os

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
CHAT_ID   = "-1003917047807"
TRACKER   = "https://portal.motionfy.app/track/"
API       = "http://127.0.0.1:8899/api/track/report"
FONT_DIR  = "/usr/share/fonts/truetype/dejavu/"

# palette (validated light)
BG=(244,246,251); CARD=(255,255,255); INK=(11,11,11); INK2=(82,81,78); MUTED=(137,135,129)
BLUE=(42,120,214); VIOLET=(74,58,167); GRID=(232,234,240); GOOD=(12,143,10); BAD=(208,59,59)
BORDER=(224,228,238); GREENBG=(233,248,237); HEADBG=(247,249,253); TRACKBLUE=(42,120,214)

def F(name, size): return ImageFont.truetype(FONT_DIR+name, size)
R = "DejaVuSans.ttf"; B = "DejaVuSans-Bold.ttf"

def fetch(dims, partner, d_from, d_to):
    q = urllib.parse.urlencode({"dimensions":dims,"partner":partner,"from":d_from,"to":d_to,"sort":"-cost"})
    last = None
    for attempt in range(4):  # Adjust/DNS can blip — retry with backoff
        try:
            with urllib.request.urlopen(f"{API}?{q}", timeout=60) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(5 * (attempt + 1))
    raise last

def money(v): return "$"+f"{float(v or 0):,.2f}"
def num(v):   return f"{int(round(float(v or 0))):,}"
def xf(v):    return f"{float(v or 0):.2f}×"

def short_creative(row):
    camp = row.get("campaign",""); cr = row.get("creative","")
    import re
    m = re.search(r"(\d{2}\.\d{2})\.\d{4}", camp)
    date = m.group(1) if m else ""
    ad = re.sub(r"\s*\(\d+\)\s*$", "", cr) or "—"
    return (f"{date} · {ad}" if date else ad)[:26]

def build_image():
    today = datetime.date.today()
    d_from = str(today - datetime.timedelta(days=13)); d_to = str(today)
    creatives = fetch("campaign,creative", "facebook", d_from, d_to)
    daily     = fetch("day", "facebook", d_from, d_to)
    t = creatives.get("totals", {})
    rows = [r for r in creatives.get("rows", []) if float(r.get("cost",0))>0]
    rows.sort(key=lambda r:-float(r.get("cost",0)))
    rows = rows[:12]
    days = sorted(daily.get("rows", []), key=lambda r:r["day"])[-10:]
    # best creative = highest ROAS among those with installs, else lowest CPI
    best = None
    cand = [r for r in rows if float(r.get("installs",0))>0]
    if cand:
        if any(float(r.get("roas",0))>0 for r in cand):
            best = max(cand, key=lambda r:float(r.get("roas",0)))
        else:
            best = min(cand, key=lambda r:float(r.get("cpi",1e9)))

    W = 1080; M = 40
    # measure height
    kpi_h = 96; chart_h = 210; rowh = 38
    H = 108 + kpi_h + 40 + (28+chart_h) + 44 + (34 + (len(rows)+1)*rowh) + 40
    img = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(img)

    def rr(box, rad, fill, outline=None, width=1):
        d.rounded_rectangle(box, radius=rad, fill=fill, outline=outline, width=width)
    def txt(xy, s, font, fill, anchor="la"):
        d.text(xy, s, font=font, fill=fill, anchor=anchor)

    # ---- header ----
    txt((M, 34), "Motionfy · Facebook Ads", F(B,34), VIOLET)
    now_msk = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)+datetime.timedelta(hours=3)).strftime("%d.%m %H:%M")
    txt((M, 76), f"{d_from} → {d_to}  ·  обновлено {now_msk} МСК", F(R,17), MUTED)
    y = 118

    # ---- KPI cards ----
    kpis = [("SPEND", money(t.get("cost")), INK), ("INSTALLS", num(t.get("installs")), INK),
            ("CPI", money(t.get("cpi")), INK), ("REVENUE", money(t.get("revenue")), INK),
            ("ROAS", xf(t.get("roas")), GOOD if float(t.get("roas",0))>=1 else BAD),
            ("SUBS", num(t.get("subscription_started_events")), INK)]
    n=len(kpis); gap=14; cw=(W-2*M-(n-1)*gap)/n
    for i,(k,v,col) in enumerate(kpis):
        x=M+i*(cw+gap); rr((x,y,x+cw,y+kpi_h), 16, CARD, BORDER, 1)
        d.rectangle((x,y+14,x+4,y+kpi_h-14), fill=BLUE)
        txt((x+16, y+18), v, F(B,27), col)
        txt((x+16, y+62), k, F(B,12), MUTED)
    y += kpi_h + 40

    # ---- spend by day ----
    txt((M, y), "SPEND BY DAY", F(B,14), MUTED); y += 26
    cx0=M; cx1=W-M; cy0=y; cy1=y+chart_h
    rr((cx0,cy0,cx1,cy1), 16, CARD, BORDER, 1)
    px0=cx0+54; px1=cx1-20; pty=cy0+22; pby=cy1-34; ph=pby-pty
    mx=max([float(r.get("cost",0)) for r in days]+[1.0])
    for f in (0,.5,1):
        yy=pby-f*ph; d.line((px0,yy,px1,yy), fill=GRID, width=1)
        txt((px0-8, yy), f"${int(mx*f)}", F(R,12), MUTED, anchor="rm")
    if days:
        step=(px1-px0)/len(days); bw=min(46, step*0.6)
        for i,r in enumerate(days):
            v=float(r.get("cost",0)); h=(v/mx)*ph; bx=px0+step*i+(step-bw)/2
            d.rounded_rectangle((bx,pby-h,bx+bw,pby), radius=4, fill=BLUE)
            if v>0: txt((bx+bw/2, pby-h-4), f"${int(round(v))}", F(B,12), INK2, anchor="mb")
            txt((bx+bw/2, pby+8), r["day"][5:], F(R,12), MUTED, anchor="ma")
    y=cy1+44

    # ---- creatives table ----
    txt((M, y), "TOP CREATIVES · FACEBOOK  (лучший подсвечен)", F(B,14), MUTED); y+=26
    cols=[("Creative","dim",M+16),("Spend","r",M+430),("Inst","r",M+540),
          ("CPI","r",M+650),("Revenue","r",M+790),("ROAS","r",M+900),("Subs","r",W-M-16)]
    tw0=M; tw1=W-M; th=34+len(rows)*rowh
    rr((tw0,y,tw1,y+th), 16, CARD, BORDER, 1)
    # header
    d.rounded_rectangle((tw0,y,tw1,y+34), radius=16, fill=HEADBG)
    d.rectangle((tw0,y+18,tw1,y+34), fill=HEADBG)
    for label,al,x in cols:
        txt((x,y+17), label.upper(), F(B,12), MUTED, anchor=("lm" if al=="dim" else "rm"))
    ry=y+34
    for r in rows:
        is_best = best is not None and r is best
        if is_best: d.rectangle((tw0+1,ry,tw1-1,ry+rowh), fill=GREENBG)
        else: d.line((tw0+12,ry,tw1-12,ry), fill=GRID, width=1)
        roas=float(r.get("roas",0)); rcol=GOOD if roas>=1 else (BAD if roas>0 else MUTED)
        vals=[(short_creative(r),"dim",INK,cols[0][2]),
              (money(r.get("cost")),"r",INK,cols[1][2]),(num(r.get("installs")),"r",INK2,cols[2][2]),
              (money(r.get("cpi")),"r",INK2,cols[3][2]),(money(r.get("revenue")),"r",INK2,cols[4][2]),
              (xf(r.get("roas")),"r",rcol,cols[5][2]),(num(r.get("subscription_started_events")),"r",INK2,cols[6][2])]
        for s,al,col,x in vals:
            fnt = F(B,15) if (al=="dim" or is_best) else F(R,15)
            if al=="dim" and is_best:
                txt((x, ry+rowh/2), "★", F(B,15), GOOD, anchor="lm")
                txt((x+22, ry+rowh/2), s, fnt, col, anchor="lm")
            else:
                txt((x, ry+rowh/2), s, fnt, col, anchor=("lm" if al=="dim" else "rm"))
        ry+=rowh

    buf=io.BytesIO(); img.save(buf, "PNG"); buf.seek(0)
    return buf, t, d_from, d_to

def send(buf, t, d_from, d_to):
    now_msk=(datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)+datetime.timedelta(hours=3)).strftime("%d.%m %H:%M")
    cap=(f"📊 <b>Motionfy · Facebook Ads</b> — срез {d_from} → {d_to}\n\n"
         f"💰 Spend <b>{money(t.get('cost'))}</b>  ·  Installs <b>{num(t.get('installs'))}</b>  ·  CPI <b>{money(t.get('cpi'))}</b>\n"
         f"📈 Revenue <b>{money(t.get('revenue'))}</b>  ·  ROAS <b>{xf(t.get('roas'))}</b>  ·  Subs <b>{num(t.get('subscription_started_events'))}</b>\n\n"
         f"🔗 <a href=\"{TRACKER}\">Открыть трекер</a> — фильтры по крео/кампаниям/дням/источникам\n"
         f"<i>обновлено {now_msk} МСК</i>")
    import requests
    r=requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto",
                    data={"chat_id":CHAT_ID,"caption":cap,"parse_mode":"HTML"},
                    files={"photo":("fb_digest.png", buf, "image/png")}, timeout=60)
    print("telegram:", r.status_code, r.text[:200])
    return r.ok

if __name__=="__main__":
    buf,t,d_from,d_to = build_image()
    if "--dry" in sys.argv:
        open("/home/claudeg/portal/fb_digest_preview.png","wb").write(buf.getvalue())
        print("wrote preview: /home/claudeg/portal/fb_digest_preview.png", "totals:", {k:t.get(k) for k in ('cost','installs','revenue','roas')})
    else:
        send(buf,t,d_from,d_to)
