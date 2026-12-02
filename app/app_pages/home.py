"""Home: what the tool does, a step-by-step first visit, and a word about the developer."""
import streamlit as st

import common as c

PORTFOLIO = "https://shubhamtanna.in"
GITHUB = "https://github.com/ShubhamTanna"
REPO = "https://github.com/ShubhamTanna/fpl-tool"

st.title("FPL Tool")
st.markdown("Expected points, transfer plans and chip timing for any Fantasy Premier League team, "
            "built only from free data and checked against three past seasons.")

players, gws = c.table("players"), c.gameweeks()
m = st.columns(4)
m[0].metric("Players projected", f"{len(players):,}")
m[1].metric("Gameweeks ahead", f"GW{gws[0]}-{gws[-1]}")
m[2].metric("Seasons backtested", "3")
m[3].metric("Model ideas tested", "13 trials")

st.subheader("Start here")
steps = [
    ("1. Enter your team ID",
     "Type it in the box at the top of the page. It is the number after /entry/ in the address of your "
     "Points page on the FPL site. It stays in the address, so you can bookmark your view.", None),
    ("2. Check your squad on My team",
     "Your team grade, the transfers worth making over the next 1-5 weeks, your XI, bench and captain each "
     "week, and which chips to play and when.", ("app_pages/my_team.py", "Open My team", ":material/groups:")),
    ("3. Look into a player",
     "Before you buy, see his match log, shot map, xP by part and price trend, or compare 2 to 4 players "
     "side by side.", ("app_pages/player.py", "Open Player", ":material/person_search:")),
    ("4. Find candidates",
     "Scout lists underperformers, players gaining minutes, value picks and fixture swings. Projections "
     "ranks everyone by xP.", ("app_pages/scout.py", "Open Scout", ":material/travel_explore:")),
    ("5. Try ideas safely",
     "Drafts lets you build alternative squads and see how they would compare with yours. Boosts lets you "
     "add your own eye-test adjustment to a player.", ("app_pages/drafts.py", "Open Drafts", ":material/edit_note:")),
]
for title, text, link in steps:
    with st.container(border=True):
        a, b = st.columns([5, 1], vertical_alignment="center")
        a.markdown(f"**{title}**  \n:gray[{text}]")
        if link:
            b.page_link(link[0], label=link[1], icon=link[2])

st.subheader("Every page")
pages = [
    ("app_pages/my_team.py", "My team", ":material/groups:", "Your plan, grade, chips and fixtures. Needs a team ID."),
    ("app_pages/drafts.py", "Drafts", ":material/edit_note:", "Alternative squads scored the same way as yours. Needs a team ID."),
    ("app_pages/player.py", "Player", ":material/person_search:", "One player in full, or 2 to 4 compared."),
    ("app_pages/boosts.py", "Boosts", ":material/tune:", "Your own adjustment to a player, applied everywhere and scored later."),
    ("app_pages/scout.py", "Scout", ":material/travel_explore:", "Underperformers, rising minutes, value, fixture swings."),
    ("app_pages/clubs.py", "Clubs", ":material/shield:", "Attack and defence ratings, form, each club's players."),
    ("app_pages/projections.py", "Projections", ":material/leaderboard:", "xP for every player, split into its nine parts."),
    ("app_pages/model_lab.py", "Model lab", ":material/science:", "How the projections did on past seasons, and every test run."),
]
for i in range(0, len(pages), 4):
    cols = st.columns(4)
    for col, (path, label, icon, text) in zip(cols, pages[i:i + 4]):
        with col.container(border=True, height="stretch"):
            st.page_link(path, label=label, icon=icon)
            st.caption(text)

st.subheader("How it works, in short")
st.markdown(
    "- **Expected points (xP)** for each player and fixture, built from nine parts (minutes, goals, assists, clean "
    "sheet, goals conceded, saves, defensive contribution, bonus, cards), each scored with FPL's own rules.\n"
    "- **Team strength** from xG for and against, blended with bookmaker odds for the coming round.\n"
    "- **An optimizer** picks transfers, XI and captain under the game's rules, and only suggests a transfer "
    "when it is worth more than a set gain.\n"
    "- **Every model change is tested** on past seasons before it is kept: tuned on 2023-24 and 2024-25, "
    "accepted only if 2025-26 improves. Ideas that failed stay listed on Model lab.")
st.caption("Projections are estimates, not promises. Small differences between players are noise. Not affiliated "
           "with the Premier League or Fantasy Premier League.")

st.subheader("About the developer")
with st.container(border=True):
    st.markdown(
        "Built by **Shubham Tanna**: an FPL manager who wanted his own decisions to rest on data rather than "
        "hunches. The tool started as a personal project and grew into this public version. Two of his own "
        "scouting rules are tested openly on Model lab, including where they did not beat the simple baseline.")
    links = st.container(horizontal=True)
    links.link_button("Portfolio: shubhamtanna.in", PORTFOLIO, icon=":material/language:")
    links.link_button("More projects on GitHub", GITHUB, icon=":material/code:")
    links.link_button("This project's code", REPO, icon=":material/folder_open:")
