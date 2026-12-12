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
from fpl.optimize import chip_strategy as cs
from fpl.optimize.chips import NAMES, available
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
def run_chip_strategy(stamp: str, tid: int):
    team, gws = c.my_team(), c.gameweeks()
    copies = available(game_rules().get("chips", []), team["chips_used"], gws[0])
    if copies.empty:
        return None
    return cs.evaluate(team, c.proj(), c.table("players"), c.rules(), gws, copies)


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

lab, p, proj, nm, r = c.labels(), c.table("players").set_index("player_id"), c.proj(), c.names(), c.rules()
team = base_team
st.subheader(team["name"])
if team["pending"]:
    moves = ", ".join(f"{nm[o]} to {nm[i]}" for o, i in team["pending"])
    st.info(f"Transfers already made for the next gameweek are applied: {moves}."
            + (f" Hits taken: {team['hits_taken']}." if team["hits_taken"] else ""))
copies_left = available(game_rules().get("chips", []), team["chips_used"], c.gameweeks()[0])
m = st.columns(4)
m[0].metric("Bank", f"{team['bank'] / 10:.1f}m")
m[1].metric("Free transfers", team["free_transfers"], help="FPL does not publish this; it comes from replaying your season.")
m[2].metric("Squad value", f"{(sum(team['sell_price'].values()) + team['bank']) / 10:.1f}m",
            help="Selling value of your 15 plus the bank: what you could spend on a Wildcard or Free Hit.")
m[3].metric("Chips left", len(copies_left))

SECTIONS = {"plan": "Transfer plan", "squad": "Squad", "grade": "Team grade", "chips": "Chips", "fixtures": "Fixtures"}
view = st.segmented_control("Section", list(SECTIONS), format_func=SECTIONS.get, default="plan", key="view",
                            bind="query-params", label_visibility="collapsed") or "plan"

if view == "plan":
    st.subheader("Transfer plan")
    with st.expander("Plan settings: horizon, minimum gain, transfers, lock and ban"), st.form("plan_controls"):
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
    gws = [x["gw"] for x in plan["gws"]]

    m = st.columns(4)
    m[0].metric("Transfers in the plan", sum(len(x["transfers_in"]) for x in plan["gws"]))
    m[1].metric("Free transfers used for the plan", team["free_transfers"],
                help=f"Replaying your season gives {base_team['free_transfers']}; change it in Plan settings.")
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

elif view == "grade":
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
               "minimum-gain rule and hits, so treat them as where to look, not what to do: the Transfer plan section "
               "decides transfers.")

elif view == "chips":
    st.subheader("Chips")
    used = team["chips_used"]
    st.caption("Played: " + (", ".join(f"{NAMES.get(n, n)} GW{g}" for g, n in sorted(used.items())) or "none") + ".")
    with st.spinner("Planning the chips (about 15 seconds the first time)..."):
        ev = run_chip_strategy(stamp, c.current_team_id())
    if ev is None:
        st.write("No chips left to play this season.")
    else:
        wk = ev["weekly"]
        rows = ev["rows"]
        for r in rows:
            if r["forced"] and r["play"] is not None:
                st.warning(f"{NAMES[r['chip']]} ({r['window']}) is lost if not played by GW{r['window'].split('-')[1]}. "
                           f"Recommended: GW{r['play']}.")
        rows = sorted(rows, key=lambda r: (r["play"] is None, r["play"] or 0, r["window"]))   # plays first, by week
        t_plan, t_team, t_detail = st.tabs(["Recommendation", "See the team for a chip", "Squad cliff and gain by week"])
        with t_plan:
            plan_tab = pd.DataFrame([{
                "Chip": NAMES[r["chip"]], "Window": r["window"], "Play": f"GW{r['play']}" if r["play"] else "Hold",
                "Gain vs your plan": "" if r["gain"] is None else f"{r['gain']:+.1f}"} for r in rows])
            st.markdown("**Recommended chip plan**")
            c.show(plan_tab, decimals=1)
            for r in rows:
                why = r["why"].removeprefix("Hold: ")
                line = f"**{NAMES[r['chip']]} ({r['window']}), {'GW' + str(r['play']) if r['play'] else 'hold'}.** {why}"
                if r["warnings"]:
                    line += " *Watch out: " + "; ".join(r["warnings"]) + ".*"
                st.markdown("- " + line)
            st.caption("Each gain is measured against your free-transfer plan (the planner's best moves with your free "
                       "transfers, as in the Transfer plan section), not against doing nothing: a chip only earns what ordinary transfers "
                       "could not. One chip per gameweek. A chip whose window closes inside the view is placed in its best "
                       "week; one whose window stays open is held unless its rule fires (doubles, blanks, a Wildcard worth it). "
                       "Rules and thresholds follow the published consensus (FPL Scout, Fantasy Football Hub, Fantasy Football "
                       "Fix, FPL Copilot, FPL Oracle, OneFPL); they are judgement calls, not backtested.")

        with t_detail:
            # squad cliff: your squad against the best possible XI
            g_list = ev["gws"]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=[f"GW{g}" for g in g_list], y=[100 * ev["share_hold"][g] for g in g_list],
                                     mode="lines+markers", name="Squad as it is", line=dict(color=viz.MUTED, width=2, dash="dot")))
            fig.add_trace(go.Scatter(x=[f"GW{g}" for g in g_list], y=[100 * ev["share_plan"][g] for g in g_list],
                                     mode="lines+markers", name="With your free-transfer plan", line=dict(color=viz.ACCENT, width=3)))
            fig.update_layout(title="Your squad against the best possible XI each week (%)", yaxis_title="% of best possible")
            viz.chart(fig, "A sudden drop in the solid line is a squad cliff: several of your players hit a bad patch at once "
                           "and free transfers cannot keep up. That is the week a Wildcard pays. A flat line means free "
                           "transfers are enough.", height=300, key="chip_cliff")

            st.markdown("**Gain by week for every chip**")
            tbl = []
            for r in rows:
                lo, hi = (int(v) for v in r["window"][2:].split("-"))
                row = {"Chip": NAMES[r["chip"]], "Window": r["window"]}
                for g in g_list:
                    if lo <= g <= hi:
                        v, fired = wk[g][r["chip"]]["gain"], wk[g][r["chip"]]["check"][0]
                        row[f"GW{g}"] = f"{v:.1f}" + (" *" if fired else "")
                    else:
                        row[f"GW{g}"] = ""
                tbl.append(row)
            c.show(pd.DataFrame(tbl))
            st.caption("Gain over your free-transfer plan if the chip were played that week. * = the chip's rule fires that "
                       "week (for example 4+ players to replace and +8 for a Wildcard, a double gameweek for Triple Captain). "
                       "Wildcard gains count the five weeks from that week.")

        with t_team:
            # ---- see the team for a chip
            labels = [f"{NAMES[r['chip']]} ({r['window']})" for r in rows]
            pick_i = st.segmented_control("Chip", list(range(len(rows))), format_func=lambda i: labels[i], default=0,
                                          key="chip_pick")
            if pick_i is not None:
                r = rows[pick_i]
                chip = r["chip"]
                lo, hi = (int(v) for v in r["window"][2:].split("-"))
                options = [g for g in g_list if lo <= g <= hi]
                default = r["play"] or max(options, key=lambda g: wk[g][chip]["gain"])
                gw_pick = st.selectbox("Gameweek to play it", options, index=options.index(default),
                                       format_func=lambda g: f"GW{g}" + ("  (recommended)" if g == r["play"] else ""),
                                       key=f"chip_gw_{chip}_{lo}")
                w = wk[gw_pick][chip]
                trigger, reasons, warns = w["check"]
                weeks = w["weeks"] if chip == "wildcard" else [gw_pick]
                span = f"GW{weeks[0]}" + (f"-{weeks[-1]}" if len(weeks) > 1 else "")
                without = sum(ev["plan"][g]["xp_net"] for g in weeks)
                m = st.columns(4)
                m[0].metric(f"Your plan, {span}", f"{without:.1f}")
                m[1].metric(f"With {NAMES[chip]}", f"{without + w['gain']:.1f}")
                m[2].metric("Gain", f"{w['gain']:+.1f}")
                m[3].metric("Rule", "Fires" if trigger else "Does not fire",
                            help="Whether the chip's published rule is met that week. A chip can still be worth playing "
                                 "without it when its window is about to close.")
                st.markdown("**Why:** " + "; ".join(reasons) + "." + (("  \n**Watch out:** " + "; ".join(warns) + ".") if warns else ""))
                pick = w["pick"]
                if chip == "3xc":
                    st.write(f"Triple-captain **{nm[pick['captain']]}** ({w['start']:.0%} likely to start). Best options in "
                             "your XI: " + ", ".join(f"{nm[i]} {x:.2f}" for i, x in w["options"]) + ".")
                elif chip == "bboost":
                    st.write("Bench: " + ", ".join(f"{nm[i]} {s:.0%} to start" for i, s in zip(pick["bench"], w["bench_start"]))
                             + ". Squad as your free-transfer plan has it that week, so it assumes the plan's transfers are made.")
                elif chip in ("freehit", "wildcard"):
                    base_squad = ev["plan"][gw_pick]["squad"] if chip == "freehit" else None
                    outs = w.get("outs") if chip == "wildcard" else [i for i in base_squad if i not in w["squad"]]
                    ins = w.get("ins") if chip == "wildcard" else [i for i in w["squad"] if i not in base_squad]
                    pp = c.table("players").set_index("player_id")
                    tot = proj[proj.gw.isin(weeks)].groupby("player_id").xp.sum()
                    n = max(len(outs), len(ins))
                    if n:
                        pad = lambda L, f, e="": [f(i) for i in L] + [e] * (n - len(L))
                        c.show(pd.DataFrame({"Out": pad(outs, nm.get), "Out club": pad(outs, lambda i: pp.team[i]),
                                             "In": pad(ins, nm.get), "In club": pad(ins, lambda i: pp.team[i]),
                                             "In price": pad(ins, lambda i: pp.now_cost[i] / 10, None),
                                             f"In xP {span}": pad(ins, lambda i: float(tot.get(i, 0.0)), None)}),
                               decimals=1, height=36 * (n + 1) + 3)
                    st.caption("Free Hit: compared with the squad your plan has that week; this squad plays one week, then "
                               "yours comes back." if chip == "freehit" else
                               f"Wildcard: compared with the squad you would bring into GW{gw_pick}; this squad is kept "
                               f"afterwards. {w['replace']} players replaced, against {w['free_transfers']} free transfer(s).")
                viz.chart(viz.pitch(c.cards(pick, gw_pick)), c.PITCH_CAPTION, height=560, key=f"chip_pitch_{chip}_{lo}_{gw_pick}")

elif view == "squad":
    st.subheader("Squad")
    ids = team["squad"]
    gws = c.gameweeks()[:5]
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

elif view == "fixtures":
    st.subheader("Fixtures")
    ids = team["squad"]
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
