"""Home: the landing page, in the grammar of shubhamtanna.in on the tool's dark ground.

From the portfolio design system: Playfair Display statements, Newsreader for reading, JetBrains
Mono labels; hairline rules instead of boxes; square corners; an 8px red square on every eyebrow;
one red thing per view; numbers first; arrows instead of icons. The About block is a strip of the
site's own paper, so the developer's part reads as his. The tool's cyan stays for links into the app.
Every figure is read from the data files, never typed in.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import common as c
import viz

PORTFOLIO = "https://shubhamtanna.in"
LINKEDIN = "https://www.linkedin.com/in/shubhamtanna/"
GITHUB = "https://github.com/ShubhamTanna"
REPO = "https://github.com/ShubhamTanna/fpl-tool"

# portfolio tokens (tokens.css), and the tool's own cyan
RED, PAPER, INK, MUTED = "#ff0000", "#e8e7e2", "#121211", "#5d5b56"
NIGHT_TEXT, NIGHT_MUTED, NIGHT_RULE, CYAN = "#ebeae5", "#9d9b95", "#3a3a38", viz.ACCENT
DISPLAY = "'Playfair Display', Didot, Georgia, serif"
BODY = "'Newsreader', Georgia, 'Times New Roman', serif"
MONO = "'JetBrains Mono', ui-monospace, Menlo, monospace"

st.html(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,700;0,900;1,700&family=Newsreader:opsz,wght@6..72,400;6..72,500&display=swap');
.h-eyebrow {{ font: 500 12px/1.4 {MONO}; letter-spacing: .1em; text-transform: uppercase; color: {NIGHT_MUTED};
  display: flex; align-items: center; gap: 10px; }}
.h-eyebrow::before {{ content: ""; width: 8px; height: 8px; background: {RED}; flex: none; }}
.h-rule {{ border-top: 1.5px solid {NIGHT_TEXT}; margin: 72px 0 14px; }}
.h-hero {{ font: 900 clamp(2.6rem, 6.2vw, 6rem)/0.98 {DISPLAY}; letter-spacing: -.015em; color: {NIGHT_TEXT};
  text-wrap: balance; margin: 22px 0 22px; max-width: 15ch; }}
.h-hero em {{ font-style: italic; font-weight: 700; color: {NIGHT_MUTED}; }}
.h-lede {{ font: 400 19px/1.6 {BODY}; color: {NIGHT_MUTED}; max-width: 60ch; margin: 0; }}
.h-lede b {{ color: {NIGHT_TEXT}; font-weight: 500; }}
.h-section {{ font: 900 clamp(2rem, 4.2vw, 3.4rem)/1.04 {DISPLAY}; color: {NIGHT_TEXT}; text-wrap: balance;
  margin: 10px 0 28px; max-width: 22ch; }}
.h-proof {{ display: grid; grid-template-columns: repeat(3, 1fr); border-top: 1.5px solid {NIGHT_TEXT};
  margin-top: 44px; }}
.h-proof > div {{ padding: 18px 22px 4px 0; }}
.h-proof > div + div {{ padding-left: 22px; border-left: 1px solid {NIGHT_RULE}; }}
.h-num {{ font: 900 clamp(1.8rem, 4.2vw, 3.3rem)/1 {DISPLAY}; font-variant-numeric: lining-nums; color: {NIGHT_TEXT}; }}
.h-num.red {{ color: {RED}; }}
.h-label {{ font: 400 11.5px/1.45 {MONO}; letter-spacing: .1em; text-transform: uppercase; color: {NIGHT_MUTED};
  margin-top: 10px; }}
.h-step {{ display: grid; grid-template-columns: 84px 1fr; gap: 6px 18px; padding: 22px 0;
  border-top: 1px solid {NIGHT_RULE}; }}
.h-step .n {{ font: 900 46px/1 {DISPLAY}; color: transparent; -webkit-text-stroke: 1px {NIGHT_MUTED};
  font-variant-numeric: lining-nums; }}
.h-step .t {{ font: 500 20px/1.3 {BODY}; color: {NIGHT_TEXT}; }}
.h-step .d {{ font: 400 16px/1.55 {BODY}; color: {NIGHT_MUTED}; max-width: 58ch; margin-top: 4px; }}
.h-answer {{ border-left: 4px solid {RED}; padding: 4px 0 4px 22px; }}
.h-answer .l {{ font: 500 12px/1.4 {MONO}; letter-spacing: .1em; text-transform: uppercase; color: {RED}; }}
.h-answer .a {{ font: 700 clamp(1.4rem, 2.6vw, 2.2rem)/1.25 {DISPLAY}; color: {NIGHT_TEXT}; max-width: 32ch;
  margin-top: 8px; }}
.h-body {{ font: 400 18px/1.6 {BODY}; color: {NIGHT_TEXT}; max-width: 62ch; }}
.h-body p {{ margin: 0 0 14px; }}
.h-body b {{ font-weight: 500; }}
.h-body span {{ color: {NIGHT_MUTED}; }}
.h-cap {{ font: 400 12px/1.45 {MONO}; color: {NIGHT_MUTED}; margin-top: 6px; }}
.h-paper {{ background: {PAPER}; color: {INK}; padding: 44px clamp(20px, 4vw, 48px) 40px; margin-top: 80px; }}
.h-paper .h-eyebrow {{ color: {MUTED}; }}
.h-paper .big {{ font: 900 clamp(2.2rem, 5vw, 4.2rem)/1 {DISPLAY}; margin: 14px 0 18px; color: {INK}; }}
.h-paper p {{ font: 400 18px/1.6 {BODY}; color: {INK}; max-width: 60ch; margin: 0 0 12px; }}
.h-paper p.m {{ color: {MUTED}; font-size: 16px; }}
.h-paper .badge {{ display: inline-block; font: 600 11px/1.4 {MONO}; letter-spacing: .08em; text-transform: uppercase;
  border: 1.5px solid {INK}; padding: 4px 8px; }}
.h-paper .links {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 22px; }}
.h-paper .links a {{ font: 600 13px/1.3 {MONO}; letter-spacing: .02em; color: {INK}; text-decoration: none;
  border: 1.5px solid {INK}; padding: 11px 16px; transition: transform .15s, background .15s, color .15s; }}
.h-paper .links a:hover {{ background: {INK}; color: {PAPER}; transform: translateY(-2px); }}
.h-paper .links a.primary {{ background: {RED}; border-color: {RED}; color: {INK}; }}
.h-paper .links a.primary:hover {{ background: {INK}; border-color: {INK}; color: {PAPER}; }}
@media (max-width: 640px) {{
  .h-step {{ grid-template-columns: 52px 1fr; }} .h-step .n {{ font-size: 32px; }}
  .h-proof > div {{ padding-right: 10px; }} .h-proof > div + div {{ padding-left: 10px; }}
}}
.st-key-cta a {{ border: 1.5px solid {NIGHT_TEXT}; border-radius: 0 !important; padding: 12px 18px !important;
  transition: transform .15s, background .15s; }}
.st-key-cta a p, .st-key-cta a span {{ color: {NIGHT_TEXT} !important; font: 600 13px/1.3 {MONO} !important; }}
.st-key-cta a:hover {{ background: {NIGHT_TEXT}; transform: translateY(-2px); }}
.st-key-cta a:hover p {{ color: {INK} !important; }}
[class*="st-key-step_link"] a p, [class*="st-key-cell_"] a p {{ font: 600 13px/1.3 {MONO} !important; color: {CYAN} !important; }}
[class*="st-key-cell_"] {{ border-radius: 0 !important; border-color: {NIGHT_RULE} !important; transition: transform .2s; }}
[class*="st-key-cell_"]:hover {{ transform: translateY(-4px); border-color: {NIGHT_MUTED} !important; }}
</style>""")


def head(n: str, label: str, title: str) -> None:
    st.html(f'<div class="h-rule"></div><div class="h-eyebrow">{n} · {label}</div><div class="h-section">{title}</div>')


players, gws, proj = c.table("players"), c.gameweeks(), c.proj()
summ = c.table("backtest_summary")
past = summ[(summ.model == "after") & (summ.season == "all past seasons")].iloc[0]
trials = pd.read_csv(c.P / "trial_log.csv")
n_trials, n_kept = trials.trial.nunique(), int((trials.decision == "ACCEPTED").sum())
seasons = summ[(summ.model == "after") & summ.role.isin(["tune", "hold-out"])]
corr_lo, corr_hi = seasons.corr_played.min(), seasons.corr_played.max()
base_lo, base_hi = seasons.corr_played_ppg.min(), seasons.corr_played_ppg.max()

# ---------------------------------------------------------------- hero
st.html(f"""
<div class="h-eyebrow">FPL Tool · Personal project by Shubham Tanna</div>
<div class="h-hero">Pick your team on numbers, <em>not hunches.</em></div>
<p class="h-lede">I built this to run my own Fantasy Premier League team. It projects every player for the next
eight gameweeks, plans transfers and chips, and grades the squad. <b>Nothing goes into the model until it has
beaten three past seasons.</b> Type any FPL team ID in the box above to try it on yours.</p>
<div class="h-proof">
  <div><div class="h-num red">+{past.xi_model - past.xi_ppg:.1f}</div>
       <div class="h-label">Points a week: the model's best XI over points-per-game, 2023-24 to 2025-26</div></div>
  <div><div class="h-num">{n_kept} of {n_trials}</div>
       <div class="h-label">Model ideas kept after testing. The rest are on Model lab</div></div>
  <div><div class="h-num">{len(players):,}</div>
       <div class="h-label">Players projected, GW{gws[0]}–{gws[-1]}, updated every morning</div></div>
</div>""")
with st.container(key="cta"):
    st.page_link("app_pages/my_team.py", label="Start with my team →")

# ---------------------------------------------------------------- 01 start
head("01", "First visit", "Five steps. About two minutes.")
steps = [
    ("Enter your team ID", "It's the number after /entry/ in the address of your Points page on the FPL site. "
     "Type it in the box at the top. It stays in the address, so you can bookmark the view.", None),
    ("Read your squad on My team", "Start with the grade, then the plan: which transfers are worth making, the XI "
     "and captain each week, and when to play each chip.", ("app_pages/my_team.py", "My team →")),
    ("Check a player before you buy", "Match log, shot map, where his expected points come from, price trend. "
     "Or put 2 to 4 players side by side.", ("app_pages/player.py", "Player →")),
    ("Look for the next buy", "Scout lists players creating more than they score, players gaining minutes, "
     "value picks and fixture swings.", ("app_pages/scout.py", "Scout →")),
    ("Test an idea without the risk", "Drafts scores an alternative squad the same way as yours. Boosts lets "
     "you add your own eye test to a player.", ("app_pages/drafts.py", "Drafts →")),
]
for i, (t, d, link) in enumerate(steps, start=1):
    a, b = st.columns([5, 1], vertical_alignment="center")
    a.html(f'<div class="h-step"><div class="n">{i:02d}</div><div><div class="t">{t}</div>'
           f'<div class="d">{d}</div></div></div>')
    if link:
        with b.container(key=f"step_link{i}"):
            st.page_link(link[0], label=link[1])

# ---------------------------------------------------------------- 02 this week
nxt = proj[proj.gw == gws[0]].nlargest(10, "xp").iloc[::-1]
top = nxt.iloc[-1]
head("02", f"Gameweek {gws[0]}", f"{top.web_name} leads the week at {top.xp:.1f} expected points.")
fig = go.Figure(go.Bar(
    x=nxt.xp, y=nxt.web_name + "  " + nxt.team, orientation="h",
    marker=dict(color=[RED if i == len(nxt) - 1 else "#5a5a57" for i in range(len(nxt))]),
    text=nxt.xp.map("{:.1f}".format), textposition="outside",
    textfont=dict(family="JetBrains Mono", size=12, color=NIGHT_TEXT),
    hovertemplate="%{y}: %{x:.2f} xP<extra></extra>"))
fig.update_layout(xaxis=dict(visible=False, range=[0, float(nxt.xp.max()) * 1.15], showgrid=False),
                  yaxis=dict(tickfont=dict(family="JetBrains Mono", size=12, color=NIGHT_MUTED), showgrid=False,
                             automargin=True, ticksuffix="  "),
                  margin=dict(l=130, r=10, t=10, b=0), bargap=0.35)
a, b = st.columns([3, 2], gap="large")
with a:
    viz.chart(fig, f"Top 10 by expected points. Source: this tool's projections for GW{gws[0]}, built from FPL "
                   "data and bookmaker odds.", height=380, key="home_top")
with b:
    st.html('<div class="h-body"><p>Expected points (xP) is what a player should score on average, given his '
            'minutes, his chances and the fixture.</p>'
            '<p><span>Small gaps are noise. Treat the order as a shortlist, not a verdict.</span></p></div>')
    with st.container(key="step_link_all"):
        st.page_link("app_pages/projections.py", label="Every player, every part →")

# ---------------------------------------------------------------- 03 pages
head("03", "The pages", "Eight pages. Two need your team ID.")
pages = [
    ("my_team", "app_pages/my_team.py", "My team", "Grade, transfer plan, XI, captain and chips.", True),
    ("drafts", "app_pages/drafts.py", "Drafts", "Alternative squads, scored like yours.", True),
    ("player", "app_pages/player.py", "Player", "One player in full, or up to four compared.", False),
    ("boosts", "app_pages/boosts.py", "Boosts", "Your own adjustment, scored once it ends.", False),
    ("scout", "app_pages/scout.py", "Scout", "Underperformers, minutes, value, fixture swings.", False),
    ("clubs", "app_pages/clubs.py", "Clubs", "Attack and defence ratings and form.", False),
    ("projections", "app_pages/projections.py", "Projections", "Every player's xP in nine parts.", False),
    ("model_lab", "app_pages/model_lab.py", "Model lab", "Every test, including the ones that failed.", False),
]
for i in range(0, len(pages), 4):
    cols = st.columns(4, gap="small")
    for col, (k, path, label, line, need) in zip(cols, pages[i:i + 4]):
        with col.container(border=True, height="stretch", key=f"cell_{k}"):
            st.html(f'<div class="h-label" style="margin:0">{"Needs team ID" if need else "Open to all"}</div>'
                    f'<div style="font:900 26px/1.1 {DISPLAY};color:{NIGHT_TEXT};margin:8px 0 6px">{label}</div>'
                    f'<div style="font:400 15px/1.5 {BODY};color:{NIGHT_MUTED}">{line}</div>')
            st.page_link(path, label="Open →")

# ---------------------------------------------------------------- 04 method
head("04", "How it works", "Every idea has to beat a past season first.")
a, b = st.columns([1, 1], gap="large")
with a:
    st.html(f'<div class="h-answer"><div class="l">The answer</div><div class="a">The model ranks players better '
            f'than points-per-game in every season I tested, by a modest margin.</div></div>'
            f'<div class="h-cap" style="margin-top:16px">Correlation with actual points, players who played, '
            f'2023-24 to 2025-26: {corr_lo:.2f}–{corr_hi:.2f} for the model, {base_lo:.2f}–{base_hi:.2f} for '
            f'points-per-game.</div>')
with b:
    st.html('<div class="h-body">'
            '<p><b>Expected points</b> <span>are built in nine parts per player and fixture: minutes, goals, '
            'assists, clean sheet, goals conceded, saves, defensive actions, bonus and cards, each scored with '
            "FPL's own rules.</span></p>"
            '<p><b>Team strength</b> <span>comes from xG for and against, blended with bookmaker odds for the '
            'coming round.</span></p>'
            '<p><b>The optimizer</b> <span>picks transfers, XI and captain within budget and the rules. A transfer '
            'has to add at least 2 expected points, or I roll it.</span></p>'
            '<p><b>The test</b> <span>tunes on 2023-24 and 2024-25 and keeps a change only if 2025-26 improves. '
            'My own two scouting rules went through it too. Neither beat the official fixture difficulty.</span></p>'
            '</div>')
    with st.container(key="step_link_lab"):
        st.page_link("app_pages/model_lab.py", label="All tests on Model lab →")

# ---------------------------------------------------------------- about, on paper
st.html(f"""
<div class="h-paper">
  <div class="h-eyebrow">05 · Who built it</div>
  <div class="big">Shubham Tanna.</div>
  <span class="badge">Personal project</span>
  <p style="margin-top:16px">I play FPL every season and wanted my calls to rest on numbers I could check. This
  started as a script for my own team and became the tool you're using. It runs on free data only, and I publish
  the tests that failed next to the ones that worked.</p>
  <p class="m">More of my work, in consulting and analytics, is on my site.</p>
  <div class="links">
    <a class="primary" href="{PORTFOLIO}" target="_blank" rel="noopener">See my work ↗</a>
    <a href="{LINKEDIN}" target="_blank" rel="noopener">LinkedIn ↗</a>
    <a href="{GITHUB}" target="_blank" rel="noopener">GitHub ↗</a>
    <a href="{REPO}" target="_blank" rel="noopener">Code for this tool ↗</a>
  </div>
</div>""")
st.html('<div class="h-cap" style="margin-top:14px">Projections are estimates, not promises. Not affiliated with '
        'the Premier League or Fantasy Premier League.</div>')
