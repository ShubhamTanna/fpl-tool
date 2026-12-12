"""My team: transfer plan, XI, bench and captain for the entered team."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import common as c
import viz
from fpl import pipeline
from fpl.optimize.checker import check_plan
from fpl.ingest.fpl_api import game_rules
from fpl.insights.grade import grade
from fpl.optimize.chips import NAMES, available, chip_plan, chip_table, chip_values

NAMES_REV = {v: k for k, v in NAMES.items()}
from fpl.optimize.models import MIN_GAIN, plan_transfers


@st.cache_data(show_spinner=False)
def run_plan(stamp: str, tid: int, horizon: int, ft_override: int | None, min_gain: float,
             lock: tuple, ban: tuple, max_transfers: int | None):
    r, players, proj = c.rules(), c.table("players"), c.proj()
    gws = c.gameweeks()[:horizon]
    team = dict(c.my_team())
    if ft_override is not None:
        team["free_transfers"] = ft_override
    plan = plan_transfers(team, proj, players, r, gws, min_gain=min_gain, lock=list(lock), ban=list(ban),
                          max_transfers=max_transfers)
    hold = plan_transfers(team, proj, players, r, gws, allow_transfers=False)
    errs = check_plan(plan, team, players, r) + check_plan(hold, team, players, r)
    return team, plan, hold, errs


@st.cache_data(show_spinner=False)
def run_chips(stamp: str, tid: int):
    team, players, proj = c.my_team(), c.table("players"), c.proj()
    gws = c.gameweeks()
    avail = available(game_rules().get("chips", []), team["chips_used"], gws[0])
    if avail.empty:
        return avail, None
    values = chip_values(team, proj, players, c.rules(), gws, sorted(set(avail.chip)))
    return avail, values


@st.cache_data(show_spinner=False)
def run_chip_plan(stamp: str, tid: int, chip: str, gw: int) -> dict:
    return chip_plan(c.my_team(), c.proj(), c.table("players"), c.rules(), c.gameweeks(), chip, gw)


@st.cache_data(show_spinner=False)
def run_grade(stamp: str, tid: int, weeks: int):
    gws = c.gameweeks()[:weeks]
    top = c.table("top_picks") if (c.P / "top_picks.parquet").exists() else None
    return grade(c.my_team(), c.proj(), c.table("players"), c.rules(), gws, top)


st.title("My team")
base_team = c.require_team()
head = st.container(horizontal=True, vertical_alignment="bottom")
head.caption(c.deadline_text() + ".")
rescan = False if c.is_public() else head.checkbox("Also re-scan top 1,000", help="Re-reads the squads of the top 1,000 managers for the "
                       "ownership columns. One request per manager: about 17 minutes.")
if not c.is_public() and head.button("Refresh data", help="Fetches prices, injury news and fixtures, then rebuilds projections. "
                                    "After a gameweek it also re-reads every player's match history, "
                                    "which takes about 12 minutes at one request per second."):
    with st.status("Refreshing data...", expanded=True) as status:
        bar = st.progress(0.0, text="Fetching FPL data")
        info = pipeline.refresh(lambda i, n: bar.progress(i / n, text=f"Player histories {i}/{n}"))
        if rescan:
            n = pipeline.rebuild_template(progress=lambda i, n: bar.progress(i / n, text=f"Top managers {i}/{n}"))
            st.write(f"Template re-scanned: {n} managers.")
        st.cache_data.clear()
        status.update(label=f"Done: {info['players']} players, {info['matches']} matches, next GW{info['next_gw']}.",
                      state="complete")
    st.rerun()

stamp = c.data_stamp()

lab, p, proj = c.labels(), c.table("players").set_index("player_id"), c.proj()
with st.form("plan_controls"):
    a, b, d, e = st.columns(4)
    horizon = a.slider("Gameweeks to plan", 1, 5, 5)
    min_gain = b.number_input("Minimum gain per transfer (xP)", 0.0, 10.0, MIN_GAIN, 0.5,
                              help="A transfer is suggested only if it adds more than this many xP over the "
                                   "gameweeks planned. Higher = roll transfers more often.")
    max_tr = d.selectbox("Max transfers per gameweek", ["No limit", 0, 1, 2, 3], index=0)
    ft_choice = e.selectbox("Free transfers", ["Work it out", 0, 1, 2, 3, 4, 5],
                            help="FPL does not publish this. 'Work it out' replays your season.")
    f, g = st.columns(2)
    lock = f.multiselect("Lock (never sell)", base_team["squad"], format_func=lab.get)
    ban = g.multiselect("Ban (never buy)", [i for i in lab if i not in base_team["squad"]], format_func=lab.get)
    st.form_submit_button("Update plan", type="primary")

with st.spinner("Solving..."):
    team, plan, hold, errs = run_plan(stamp, c.current_team_id(), horizon, None if ft_choice == "Work it out" else ft_choice,
                                      min_gain, tuple(lock), tuple(ban), None if max_tr == "No limit" else max_tr)
r, nm = c.rules(), c.names()
gws = [x["gw"] for x in plan["gws"]]

st.subheader(team["name"])
if team["pending"]:
    moves = ", ".join(f"{nm[o]} to {nm[i]}" for o, i in team["pending"])
    st.info(f"Transfers already made for GW{gws[0]} are applied: {moves}."
            + (f" Hits taken: {team['hits_taken']}." if team["hits_taken"] else ""))
m = st.columns(4)
m[0].metric("Bank", f"{team['bank'] / 10:.1f}m")
m[1].metric("Free transfers", team["free_transfers"],
            help=f"Replaying your season gives {base_team['free_transfers']}.")
m[2].metric(f"Plan xP, GW{gws[0]}-{gws[-1]}", f"{plan['xp_net']:.1f}",
            f"{plan['xp_net'] - hold['xp_net']:+.1f} vs no transfers")
m[3].metric("Rule check", "Pass" if not errs else "FAIL")
if errs:
    st.error("The plan broke a rule: " + "; ".join(errs))

fig = go.Figure()
fig.add_bar(name="No transfers", x=[f"GW{x}" for x in gws], y=[round(h["xp_net"], 1) for h in hold["gws"]],
            marker_color=viz.MUTED, text=[f"{h['xp_net']:.1f}" for h in hold["gws"]], textposition="outside")
fig.add_bar(name="Plan (after hits)", x=[f"GW{x}" for x in gws], y=[round(g["xp_net"], 1) for g in plan["gws"]],
            marker_color=viz.ACCENT, text=[f"{g['xp_net']:.1f}" for g in plan["gws"]], textposition="outside")
lo = min(h["xp_net"] for h in hold["gws"] + plan["gws"])
fig.update_layout(barmode="group", yaxis=dict(title="xP", range=[lo * 0.85, None]), title="Plan against no transfers")
viz.chart(fig, "Look for the gameweeks where the plan's bar clears the grey one: that is where the transfers pay. "
               "The y-axis does not start at zero. The gain is measured with the same projections that chose "
               "the transfers, so it is an upper estimate.", height=300)

for tab, g, h in zip(st.tabs([f"GW{x}" for x in gws]), plan["gws"], hold["gws"]):
    with tab:
        a, b, d = st.columns(3)
        a.metric("xP after hits", f"{g['xp_net']:.1f}", f"{g['xp_net'] - h['xp_net']:+.1f} vs no transfers")
        b.metric("Free transfers / hits", f"{g['free_transfers']} / {g['hits']}",
                 f"-{g['hits'] * r.hit_cost} pts" if g["hits"] else None, delta_color="inverse")
        d.metric("Bank after", f"{g['bank'] / 10:.1f}m")
        if g["transfers_in"]:
            outs = sorted(g["transfers_out"], key=lambda i: p.position[i])
            ins = sorted(g["transfers_in"], key=lambda i: p.position[i])
            rest = [x for x in gws if x >= g["gw"]]
            xo, xi = c.breakdown(outs, rest), c.breakdown(ins, rest)
            c.show(pd.DataFrame({
                "Out": xo.Player, "Club": xo.Club, f"Out xP GW{rest[0]}-{rest[-1]}": xo.xP,
                "In": xi.Player, "In club": xi.Club, "In price": xi.Price,
                f"In xP GW{rest[0]}-{rest[-1]}": xi.xP, "In top 1k %": xi["Top 1k %"]}), decimals=1)
            grid = c.xp_grid(rest)
            for col, o, i in zip(st.columns(len(outs)), outs, ins):
                f2 = go.Figure()
                f2.add_bar(name=f"Out: {nm[o]}", x=[f"GW{x}" for x in rest], y=grid.loc[o, rest].round(2),
                           marker_color=viz.line(p.team[o]), marker_pattern_shape="/")
                f2.add_bar(name=f"In: {nm[i]}", x=[f"GW{x}" for x in rest], y=grid.loc[i, rest].round(2),
                           marker_color=viz.line(p.team[i]))
                f2.update_layout(barmode="group", yaxis_title="xP")
                with col:
                    viz.chart(f2, "Solid = player coming in, hatched = player going out. Look for weeks where "
                                  "the solid bar is not higher: the swap is not a gain every week.", height=250,
                              key=f"swap_{g['gw']}_{o}_{i}")
        else:
            st.write("No transfers this week: roll the free transfer.")
        viz.chart(viz.pitch(c.cards(g, g["gw"])), c.PITCH_CAPTION, height=560, key=f"pitch_{g['gw']}")
        role = {g["captain"]: "Captain", g["vice"]: "Vice"}
        ids = g["xi"] + g["bench"]
        c.show(c.breakdown(ids, [g["gw"]], {
            "Slot": ["XI"] * len(g["xi"]) + [f"Bench {k}" for k in range(1, len(g["bench"]) + 1)],
            "Role": [role.get(i, "") for i in ids]}), height=563)

st.subheader("Team grade")
weeks = st.segmented_control("Weeks graded", [3, 5, 8], default=5, key="grade_weeks") or 5
with st.spinner("Grading the squad..."):
    gr = run_grade(stamp, c.current_team_id(), weeks)
gw_txt = f"GW{gr['gws'][0]}-{gr['gws'][-1]}"
m = st.columns(4)
if "grade" in gr:
    m[0].metric("Grade", gr["grade"], help="From where the squad ranks among the top 1,000 squads: A top 10%, "
                "B next 20%, C next 30%, D next 20%, E the rest. Cut-offs are a judgement call.")
    m[2].metric("Top 1,000 squads ahead", f"{gr['pct_beaten']:.0f}%")
    m[3].metric("Against their median", f"{gr['squad_xp'] - gr['top_median']:+.1f} xP")
m[1].metric("Share of the best squad", f"{gr['pct_of_best']:.1f}%",
            help=f"{gr['squad_xp']:.1f} xP against {gr['best_xp']:.1f} for the best squad within your "
                 f"{gr['budget'] / 10:.1f}m (selling value + bank), {gw_txt}.")
if "top_scores" in gr:
    fig = go.Figure(go.Histogram(x=gr["top_scores"], nbinsx=40, marker_color=viz.MUTED, name="Top 1,000"))
    fig.add_vline(x=gr["squad_xp"], line=dict(color=viz.ACCENT, width=3), annotation_text="Yours",
                  annotation_font=dict(color=viz.ACCENT, family=viz.MONO))
    fig.add_vline(x=gr["best_xp"], line=dict(color=viz.GOOD, width=2, dash="dot"), annotation_text="Best possible",
                  annotation_font=dict(color=viz.GOOD, family=viz.MONO), annotation_position="top left")
    fig.update_layout(title=f"Squad xP {gw_txt}, no transfers: yours against the top 1,000", xaxis_title="xP",
                      yaxis_title="Squads", showlegend=False)
    viz.chart(fig, "Where your line sits in the grey pile is the grade. The gap to the green line is what perfect "
                   "squad-building with your money would add.", height=300, key="grade_hist")
a, b = st.columns([2, 3])
with a:
    st.markdown("**Where the gap is (XI xP by position)**")
    c.show(gr["by_position"], decimals=1)
with b:
    st.markdown("**Best like-for-like swap for each player**")
    up = gr["upgrades"].head(6).copy()
    up.insert(0, "Player", up.pop("player_id").map(nm))
    up["Best swap"] = up["Best swap"].map(nm)
    c.show(up[["Player", "Pos", "Best swap", "Gain", "Swap price", "xP", "Swap xP"]], decimals=1)
st.caption(f"Squad xP = the best XI from your 15 each week, captain doubled, no transfers, {gw_txt}. The top 1,000 "
           "squads are from the last scan (Free Hit squads left out) and are not adjusted for budget. Swaps keep the "
           "position and the 3-per-club rule and cost no more than his selling price plus the bank; they ignore the "
           "minimum-gain rule and hits, so treat them as where to look, not what to do: the plan above decides "
           "transfers.")

st.subheader("Chips")
with st.spinner("Valuing chips..."):
    avail, values = run_chips(stamp, c.current_team_id())
used = team["chips_used"]
st.caption("Played: " + (", ".join(f"{NAMES.get(n, n)} GW{g}" for g, n in sorted(used.items())) or "none") + ".")
if avail.empty:
    st.write("No chips left to play this season.")
else:
    tab = chip_table(values, avail)
    for _, r in tab[tab["Expires in view"] & tab["Best gain"].notna()].iterrows():
        st.warning(f"{r.Chip} ({r.Window}) is lost if not played by the end of its window. Its best week in view is "
                   f"{r['Best week']}, worth about {r['Best gain']:.1f} xP over keeping the squad as it is.")
    shown = tab.drop(columns="Expires in view")
    weeks = [col for col in shown.columns if col.startswith("GW")]
    shown[weeks] = shown[weeks].map(lambda v: "" if pd.isna(v) else f"{v:.1f}")   # blank, not "None", outside a window
    c.show(shown, decimals=1)
    capt = values.set_index("gw")["3xc_who"] if "3xc_who" in values else None
    st.caption("Extra xP each chip would add in each week, against keeping the current squad with no transfers "
               "(blank = outside that chip's window). Triple Captain = the captain's xP once more"
               + (f" (captain each week: {', '.join(f'GW{g} {nm[i]}' for g, i in capt.items())})" if capt is not None else "")
               + ". Bench Boost = the bench's xP. Free Hit = best squad for that week within your selling value. "
               "Wildcard = best squad from that week to the end of the view, later weeks weighted down; weeks past "
               "the view are not counted, so a late Wildcard looks worse than it is. Doubles and blanks change these "
               "most: none are scheduled in view yet. Estimates from projections, not backtested.")

    # ---- each chip in its best week: the score to expect
    ctid = c.current_team_id()
    copies = [r for _, r in tab.iterrows() if pd.notna(r.get("Best week"))]
    copies.sort(key=lambda r: (int(r.Window.split("-")[1]), list(NAMES).index(NAMES_REV[r.Chip])))   # soonest to expire first
    keys = {(NAMES_REV[r.Chip], r.Window): r for r in copies}
    summary = []
    with st.spinner("Building the chip teams..."):
        for (chip, window), r in keys.items():
            cplan = run_chip_plan(stamp, ctid, chip, int(r["Best week"][2:]))
            summary.append({"Chip": r.Chip, "Window": window, "Play in": r["Best week"],
                            "Weeks counted": f"GW{cplan['weeks'][0]}" + (f"-{cplan['weeks'][-1]}" if len(cplan["weeks"]) > 1 else ""),
                            "Score without": cplan["without"], "Score with chip": cplan["with"], "Gain": cplan["gain"]})
    st.markdown("**If you play each chip in its best week**")
    c.show(pd.DataFrame(summary), decimals=1)
    st.caption("Expected points for those weeks: your best XI with the captain doubled, without the chip and with it. "
               "Wildcard counts every week from the one it is played to the end of the view, with no weighting, so its "
               "gain here is larger than in the table above. FPL allows one chip per gameweek, so two chips with the same "
               "best week cannot both be played then.")

    # ---- pick a chip and a week, see the team
    st.markdown("**See the team for a chip**")
    labels = [f"{r.Chip} ({w})" for (_, w), r in keys.items()]
    pick_i = st.segmented_control("Chip", list(range(len(labels))), format_func=lambda i: labels[i], default=0,
                                  key="chip_pick") if labels else None
    if pick_i is not None:
        (chip, window), r = list(keys.items())[pick_i]
        lo, hi = (int(v) for v in window[2:].split("-"))
        options = [g for g in c.gameweeks() if lo <= g <= hi]
        best_gw = int(r["Best week"][2:])
        gw_pick = st.selectbox("Gameweek to play it", options, index=options.index(best_gw),
                               format_func=lambda g: f"GW{g}" + ("  (best)" if g == best_gw else ""), key=f"chip_gw_{chip}_{window}")
        with st.spinner("Building the team..."):
            cplan = run_chip_plan(stamp, ctid, chip, gw_pick)
        wk = f"GW{cplan['weeks'][0]}" + (f"-{cplan['weeks'][-1]}" if len(cplan["weeks"]) > 1 else "")
        m = st.columns(4)
        m[0].metric(f"Score without, {wk}", f"{cplan['without']:.1f}")
        m[1].metric(f"Score with {NAMES[chip]}", f"{cplan['with']:.1f}")
        m[2].metric("Gain", f"{cplan['gain']:+.1f}")
        if chip in ("freehit", "wildcard"):
            m[3].metric("Squad cost", f"{cplan['cost'] / 10:.1f}m",
                        help=f"{cplan['budget'] / 10:.1f}m available: your selling value plus the bank.")
        first = cplan["picks"][gw_pick]
        if chip == "3xc":
            st.write("Triple-captain **" + nm[first["captain"]] + "**. The three best captain options in your XI that week: "
                     + ", ".join(f"{nm[i]} {x:.2f} xP" for i, x in cplan["captain_options"]) + ". Close numbers mean the choice "
                     "is nearly a coin toss on projections alone.")
        elif chip == "bboost":
            st.write("Your bench scores too: " + ", ".join(f"{nm[i]} {float(proj[(proj.player_id == i) & (proj.gw == gw_pick)].xp.sum()):.2f}"
                                                          for i in first["bench"]) + ".")
        else:
            if cplan["outs"]:
                pp = c.table("players").set_index("player_id")
                tot = proj[proj.gw.isin(cplan["weeks"])].groupby("player_id").xp.sum()
                n = max(len(cplan["outs"]), len(cplan["ins"]))
                swap = pd.DataFrame({
                    "Out": [nm[i] for i in cplan["outs"]] + [""] * (n - len(cplan["outs"])),
                    "Out club": [pp.team[i] for i in cplan["outs"]] + [""] * (n - len(cplan["outs"])),
                    "In": [nm[i] for i in cplan["ins"]] + [""] * (n - len(cplan["ins"])),
                    "In club": [pp.team[i] for i in cplan["ins"]] + [""] * (n - len(cplan["ins"])),
                    "In price": [pp.now_cost[i] / 10 for i in cplan["ins"]] + [None] * (n - len(cplan["ins"])),
                    f"In xP {wk}": [float(tot.get(i, 0.0)) for i in cplan["ins"]] + [None] * (n - len(cplan["ins"]))})
                c.show(swap, decimals=1, height=36 * (n + 1) + 3)
            st.caption("Free Hit: this squad plays one week, then your current squad comes back." if chip == "freehit" else
                       "Wildcard: this squad is kept afterwards. Unlimited free transfers that week; prices in the game may "
                       "move before you confirm.")
        viz.chart(viz.pitch(c.cards(first, gw_pick)), c.PITCH_CAPTION, height=560, key=f"chip_pitch_{chip}_{gw_pick}")
        if chip == "wildcard" and len(cplan["weeks"]) > 1:
            c.show(pd.DataFrame({"GW": cplan["weeks"],
                                 "Score without": [cplan["without_by_week"][g] for g in cplan["weeks"]],
                                 "Score with Wildcard": [cplan["picks"][g]["xp"] for g in cplan["weeks"]],
                                 "Captain": [nm[cplan["picks"][g]["captain"]] for g in cplan["weeks"]]}), decimals=1)
            st.caption("Week by week, the Wildcard squad picks its own XI and captain each week.")

st.subheader("Current squad")
ids = team["squad"]
sq = proj[proj.gw.isin(gws) & proj.player_id.isin(ids)].groupby("player_id")[list(c.PARTS)].sum()
sq = sq.loc[sq.sum(axis=1).sort_values(ascending=False).index]
viz.chart(viz.stacked_parts(viz.parts_frame(sq), [f"{nm[i]} ({p.team[i]})" for i in sq.index],
                            title=f"Where each player's xP comes from, GW{gws[0]}-{gws[-1]}"),
          "Look at what each total is made of: a bar that is mostly grey (appearance points) has little upside; "
          "blue and purple (goals, assists) are the volatile part. Red left of zero = points lost to goals "
          "conceded and cards.", height=470)
c.show(c.breakdown(ids, gws, {
    "Bought": [team["purchase_price"][i] / 10 for i in ids],
    "Sell": [team["sell_price"][i] / 10 for i in ids],
    "Status": [p.status[i] for i in ids], "News": [p.news[i] for i in ids]}), height=563)
st.caption(f"xP and its parts are totals for GW{gws[0]}-{gws[-1]}. Selling prices are estimates from the 50% "
           "rule: purchase price plus half of any rise, rounded down. " + c.top1k_caption())

st.subheader("Fixtures")
every = st.toggle("Show all 20 clubs", value=False)
ticker = c.table("ticker")
mine = sorted(set(p.team[ids]))


def heat(value: str, good_high: bool, title: str) -> go.Figure:
    t = ticker if every else ticker[ticker.team.isin(mine)]
    z = t.pivot(index="team", columns="gw", values=value)
    z = z.loc[z.sum(axis=1).sort_values(ascending=not good_high).index]
    text = t.pivot(index="team", columns="gw", values="opp").loc[z.index]
    label = text + "<br>" + z.map("{:.2f}".format)
    scale = [[0, "#B03A3A"], [0.5, "#3A3A38"], [1, "#1F8F52"]]
    fig = go.Figure(go.Heatmap(z=z.values, x=[f"GW{g}" for g in z.columns], y=list(z.index), text=label.values,
                               texttemplate="%{text}", textfont=dict(size=11, family=viz.MONO, color=viz.TEXT),
                               colorscale=scale if good_high else [[0, "#1F8F52"], [0.5, "#3A3A38"], [1, "#B03A3A"]],
                               zmin=ticker[value].min(), zmax=ticker[value].max(), showscale=False, xgap=2, ygap=2,
                               hovertemplate="%{y} %{x}: %{z:.2f}<extra></extra>"))
    fig.update_layout(title=title, yaxis=dict(autorange="reversed", tickfont=dict(family=viz.SANS)), xaxis=dict(side="top"))
    return fig


a, b = st.columns(2)
rows = 20 if every else len(mine)
with a:
    viz.chart(heat("xg_for", True, "Attack: expected goals scored"),
              "Green = the club is expected to score more. Use it for your attackers and for captain choices.",
              height=110 + 36 * rows, key="heat_att")
with b:
    viz.chart(heat("xg_against", False, "Defence: expected goals conceded"),
              "Green = the club is expected to concede less. Use it for your defenders and goalkeeper.",
              height=110 + 36 * rows, key="heat_def")
st.caption("From our own xG-based team ratings, not the official FDR. Each cell shows the opponent and the "
           "expected goals; best run at the top. Colours are scaled across all 20 clubs. Ratings rest on few "
           "matches, so small gaps are noise.")
