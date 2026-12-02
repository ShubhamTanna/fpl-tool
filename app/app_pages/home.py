"""Home: what the tool does, a step-by-step first visit, this week's top picks, and the developer."""
import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import common as c
import viz

PORTFOLIO = "https://shubhamtanna.in"
LINKEDIN = "https://www.linkedin.com/in/shubhamtanna/"
GITHUB = "https://github.com/ShubhamTanna"
REPO = "https://github.com/ShubhamTanna/fpl-tool"

CYAN, GREEN, AMBER, PURPLE, PINK, BLUE = viz.ACCENT, viz.GOOD, viz.WARN, "#A78BFA", "#F472B6", "#4C9AFF"

# Styling for this page only. Bordered containers are targeted through their key (.st-key-<key>),
# so the cards stay native Streamlit elements and page links keep the team ID in the address.
STEP_COLOURS = [CYAN, GREEN, AMBER, PURPLE, PINK]
PAGE_COLOURS = {"my_team": CYAN, "drafts": PURPLE, "player": GREEN, "boosts": PINK, "scout": AMBER,
                "clubs": BLUE, "projections": CYAN, "model_lab": GREEN}
css = [f"""
.home-hero {{ position: relative; overflow: hidden; border-radius: 14px; padding: 34px 34px 28px;
  border: 1px solid #2A3441;
  background: radial-gradient(900px 300px at 0% 0%, rgba(34,211,238,.18), transparent 60%),
              radial-gradient(700px 280px at 100% 100%, rgba(167,139,250,.16), transparent 60%),
              linear-gradient(135deg, #111821 0%, #0B0F14 100%); }}
.home-hero .eyebrow {{ font-family: {viz.MONO}; font-size: 12px; letter-spacing: .14em; color: {CYAN};
  text-transform: uppercase; }}
.home-hero h1 {{ font-size: 2.6rem; line-height: 1.1; margin: 10px 0 10px; font-weight: 700; color: {viz.TEXT}; }}
.home-hero h1 span {{ background: linear-gradient(90deg, {CYAN}, {PURPLE}); -webkit-background-clip: text;
  background-clip: text; color: transparent; }}
.home-hero p {{ color: {viz.MUTED}; font-size: 1.05rem; max-width: 760px; margin: 0 0 18px; }}
.home-hero .chips {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.home-hero .chip {{ font-family: {viz.MONO}; font-size: 12px; padding: 5px 11px; border-radius: 999px;
  border: 1px solid; }}
.home-badge {{ display: inline-flex; align-items: center; justify-content: center; width: 34px; height: 34px;
  border-radius: 10px; font-family: {viz.MONO}; font-weight: 700; font-size: 15px; color: #0B0F14; }}
.home-tile {{ border-radius: 12px; padding: 16px 16px 14px; background: #151B23; border: 1px solid #2A3441;
  height: 100%; }}
.home-tile .k {{ font-family: {viz.MONO}; font-size: 11px; letter-spacing: .12em; text-transform: uppercase; }}
.home-tile .v {{ font-family: {viz.MONO}; font-size: 1.7rem; font-weight: 700; color: {viz.TEXT}; margin-top: 4px; }}
.home-tile .s {{ color: {viz.MUTED}; font-size: 12.5px; margin-top: 2px; }}
.home-flow {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
@media (max-width: 760px) {{ .home-flow {{ grid-template-columns: 1fr; }} .home-hero h1 {{ font-size: 2rem; }} }}
.home-flow .f {{ border-radius: 12px; padding: 16px; background: #151B23; border: 1px solid #2A3441;
  border-top: 3px solid; }}
.home-flow .f b {{ display: block; margin-bottom: 4px; }}
.home-flow .f span {{ color: {viz.MUTED}; font-size: 13.5px; }}
.home-avatar {{ width: 64px; height: 64px; border-radius: 50%; display: flex; align-items: center;
  justify-content: center; font-weight: 700; font-size: 22px; color: #0B0F14;
  background: linear-gradient(135deg, {CYAN}, {PURPLE}); }}
.home-section {{ font-family: {viz.MONO}; font-size: 12px; letter-spacing: .14em; text-transform: uppercase;
  color: {viz.MUTED}; margin: 6px 0 -4px; }}
"""]
for i, col in enumerate(STEP_COLOURS):
    css.append(f".st-key-step{i} {{ border-left: 4px solid {col} !important; }}")
for k, col in PAGE_COLOURS.items():
    css.append(f".st-key-page_{k} {{ border-top: 3px solid {col} !important; }}")
css.append(f".st-key-about {{ background: linear-gradient(135deg, rgba(34,211,238,.07), rgba(167,139,250,.07)); }}")
st.html("<style>" + "\n".join(css) + "</style>")


def chip(text: str, colour: str) -> str:
    return f'<span class="chip" style="color:{colour};border-color:{colour}55;background:{colour}14">{text}</span>'


def section(label: str, title: str) -> None:
    st.html(f'<div class="home-section">{label}</div>')
    st.subheader(title)


# ---------------------------------------------------------------- hero
st.html(f"""
<div class="home-hero">
  <div class="eyebrow">Fantasy Premier League &middot; data tool</div>
  <h1>Make every FPL decision <span>with the numbers</span></h1>
  <p>Expected points for every player, a transfer planner, chip timing and a team grade, for any FPL team.
     Built only from free data and checked against three past seasons before anything is trusted.</p>
  <div class="chips">
    {chip("Free data", CYAN)}{chip("Backtested on 3 seasons", GREEN)}{chip("Bookmaker odds blended in", AMBER)}
    {chip("Transfer optimizer", PURPLE)}{chip("Updated daily", PINK)}
  </div>
</div>""")

players, gws, proj = c.table("players"), c.gameweeks(), c.proj()
summ = c.table("backtest_summary")
trials = pd.read_csv(c.P / "trial_log.csv")
n_trials, n_kept = trials.trial.nunique(), int((trials.decision == "ACCEPTED").sum())
past = summ[(summ.model == "after") & (summ.season == "all past seasons")].iloc[0]
tiles = [
    ("Players projected", f"{len(players):,}", f"GW{gws[0]}-{gws[-1]}, every fixture", CYAN),
    ("Best XI vs baseline", f"+{past.xi_model - past.xi_ppg:.1f}", "points a week over points-per-game, past seasons", GREEN),
    ("Ideas tested", f"{n_trials}", f"model changes tried; {n_kept} kept", AMBER),
    ("Seasons replayed", "3", "2023-24 to 2025-26, week by week", PURPLE),
]
cols = st.columns(4)
for col, (k, v, s, colour) in zip(cols, tiles):
    col.html(f'<div class="home-tile" style="border-top:3px solid {colour}"><div class="k" style="color:{colour}">{k}</div>'
             f'<div class="v">{v}</div><div class="s">{s}</div></div>')

# ---------------------------------------------------------------- start here
section("First visit", "Start here in five steps")
steps = [
    ("Enter your team ID", "Type it in the box at the top of the page: the number after /entry/ in the address of "
     "your Points page on the FPL site. It stays in the address, so you can bookmark your view.", None),
    ("Check your squad on My team", "Your team grade, the transfers worth making over the next 1-5 weeks, your XI, "
     "bench and captain each week, and when to play each chip.", ("app_pages/my_team.py", "Open My team", ":material/groups:")),
    ("Look into a player", "Before you buy: match log, shot map, xP by part and price trend. Or compare 2 to 4 "
     "players side by side.", ("app_pages/player.py", "Open Player", ":material/person_search:")),
    ("Find candidates", "Scout lists underperformers, players gaining minutes, value picks and fixture swings. "
     "Projections ranks everyone by xP.", ("app_pages/scout.py", "Open Scout", ":material/travel_explore:")),
    ("Try ideas safely", "Drafts builds alternative squads and scores them against yours. Boosts adds your own "
     "eye-test adjustment to a player.", ("app_pages/drafts.py", "Open Drafts", ":material/edit_note:")),
]
left, right = st.columns([3, 2], gap="large")
with left:
    for i, (title, text, link) in enumerate(steps):
        with st.container(border=True, key=f"step{i}"):
            a, b, d = st.columns([0.6, 5, 1.6], vertical_alignment="center")
            a.html(f'<span class="home-badge" style="background:{STEP_COLOURS[i]}">{i + 1}</span>')
            b.markdown(f"**{title}**  \n:gray[{text}]")
            if link:
                d.page_link(link[0], label=link[1], icon=link[2])
with right:
    nxt = proj[proj.gw == gws[0]].nlargest(10, "xp").iloc[::-1]
    fig = go.Figure(go.Bar(
        x=nxt.xp, y=nxt.web_name + "  " + nxt.team, orientation="h",
        marker=dict(color=[viz.line(t) for t in nxt.team], line=dict(color=viz.BG, width=1)),
        text=nxt.xp.map("{:.1f}".format), textposition="outside", textfont=dict(family=viz.MONO),
        hovertemplate="%{y}: %{x:.2f} xP<extra></extra>"))
    fig.update_layout(title=f"Top 10 expected points, GW{gws[0]}", xaxis=dict(visible=False, range=[0, float(nxt.xp.max()) * 1.18]),
                      yaxis=dict(tickfont=dict(family=viz.SANS, size=13)), margin=dict(l=10, r=30, t=50, b=10))
    with st.container(border=True):
        viz.chart(fig, "A taste of the projections, in club colours. The full list is on Projections.", height=430,
                  key="home_top")
        st.page_link("app_pages/projections.py", label="See every player", icon=":material/leaderboard:")

# ---------------------------------------------------------------- pages
section("Explore", "What each page answers")
pages = [
    ("my_team", "app_pages/my_team.py", "My team", ":material/groups:", "Plan, grade, chips and fixtures for your team.", "Team ID"),
    ("drafts", "app_pages/drafts.py", "Drafts", ":material/edit_note:", "Alternative squads, scored the same way as yours.", "Team ID"),
    ("player", "app_pages/player.py", "Player", ":material/person_search:", "One player in full, or 2 to 4 compared.", None),
    ("boosts", "app_pages/boosts.py", "Boosts", ":material/tune:", "Your own adjustment to a player, scored later.", None),
    ("scout", "app_pages/scout.py", "Scout", ":material/travel_explore:", "Underperformers, rising minutes, value, swings.", None),
    ("clubs", "app_pages/clubs.py", "Clubs", ":material/shield:", "Attack and defence ratings, form, players.", None),
    ("projections", "app_pages/projections.py", "Projections", ":material/leaderboard:", "xP for everyone, split into nine parts.", None),
    ("model_lab", "app_pages/model_lab.py", "Model lab", ":material/science:", "Every test run on past seasons.", None),
]
for i in range(0, len(pages), 4):
    cols = st.columns(4)
    for col, (k, path, label, icon, text, need) in zip(cols, pages[i:i + 4]):
        with col.container(border=True, height="stretch", key=f"page_{k}"):
            st.page_link(path, label=label, icon=icon)
            st.caption(text)
            if need:
                st.badge("Needs a team ID", color="orange", icon=":material/key:")
            else:
                st.badge("Open to all", color="green", icon=":material/public:")

# ---------------------------------------------------------------- how it works
section("Under the hood", "How it works")
flow = [
    ("1 &middot; Data", "FPL's own API, bookmaker odds and shot maps, refreshed every morning.", CYAN),
    ("2 &middot; Expected points", "Nine parts per player per fixture: minutes, goals, assists, clean sheet, "
     "conceded, saves, defensive actions, bonus, cards.", GREEN),
    ("3 &middot; Optimizer", "Picks transfers, XI and captain within budget and the game's rules; a transfer must "
     "earn its place.", AMBER),
    ("4 &middot; Tested", "Every change is replayed on past seasons and kept only if a held-out season improves.", PURPLE),
]
st.html('<div class="home-flow">' + "".join(
    f'<div class="f" style="border-top-color:{col}"><b style="color:{col}">{t}</b><span>{d}</span></div>'
    for t, d, col in flow) + "</div>")
st.caption("Projections are estimates, not promises: small differences between players are noise. Not affiliated "
           "with the Premier League or Fantasy Premier League.")

# ---------------------------------------------------------------- about
section("The developer", "About Shubham")
with st.container(border=True, key="about"):
    a, b = st.columns([1, 9], vertical_alignment="center")
    a.html('<div class="home-avatar">ST</div>')
    b.markdown(
        "**Shubham Tanna** built this tool as an FPL manager who wanted his decisions to rest on data rather than "
        "hunches. It began as a personal project and grew into this public version. Two of his own scouting rules "
        "are tested openly on Model lab, including where they did not beat the simple baseline.")
    links = st.container(horizontal=True)
    links.link_button("Portfolio", PORTFOLIO, icon=":material/language:")
    links.link_button("LinkedIn", LINKEDIN, icon=":material/work:")
    links.link_button("GitHub projects", GITHUB, icon=":material/code:")
    links.link_button("This project's code", REPO, icon=":material/folder_open:")
st.caption(html.escape("Feedback and ideas are welcome on LinkedIn."))
