"""Model lab: how the projections have performed, and how the model was tuned. Read-only."""
from dataclasses import asdict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import common as c
import viz
from fpl.model.dials import DIALS
from fpl.optimize.models import BENCH_GKP, BENCH_OUTFIELD, DECAY, FT_VALUE, MIN_GAIN

st.title("Model lab")
st.caption("Results of replaying past gameweeks: each one is projected from the matches before it and compared "
           "with what happened. Rebuild with scripts/backtest.py, scripts/run_trials.py and "
           "scripts/backtest_threshold.py. Nothing on this page can be edited: dials change only through the backtest.")

summ, comp, buck = c.table("backtest_summary"), c.table("backtest_components"), c.table("backtest_buckets")
which = st.segmented_control("Model", ["after", "before"], default="after",
                             format_func={"after": "Current model", "before": "Before Step 6"}.get)

st.subheader("Summary by season")
s = summ[summ.model == which]
c.show(pd.DataFrame({
    "Season": s.season, "Role": s.role, "Player-gameweeks": s.player_gws, "Projected pts": s.proj_pts.round(0),
    "Actual pts": s.actual_pts, "RMSE": s.rmse, "MAE": s.mae, "MAE (played)": s.mae_played,
    "Correlation (played)": s.corr_played, "Points-per-game correlation": s.corr_played_ppg,
    "Best XI pts per GW": s.xi_model, "Points-per-game XI": s.xi_ppg}).round(3))
st.caption("Role: dials were chosen on the tune seasons, accepted on the hold-out, and the live season was never "
           "used for tuning. RMSE and MAE are in points per player per gameweek. 'Played' = players with minutes. "
           "Best XI = actual points of the eleven the model ranks highest (valid formation, captain doubled, no "
           "budget), against the same pick made from points per game. Past injury flags are not available, so "
           "regular starters are over-projected in every replay.")

fig = go.Figure()
fig.add_bar(x=s.season, y=s.xi_ppg.round(1), name="Points-per-game XI", marker_color=viz.MUTED,
            text=s.xi_ppg.round(1), textposition="outside")
fig.add_bar(x=s.season, y=s.xi_model.round(1), name="Model XI", marker_color=viz.ACCENT,
            text=s.xi_model.round(1), textposition="outside")
fig.update_layout(barmode="group", title="Best XI: actual points per gameweek", yaxis_title="Points per gameweek",
                  xaxis=dict(tickfont=dict(family=viz.SANS)))
viz.chart(fig, "The gap between the bars is what the model's ranking is worth over simply picking on points per "
               "game. It should be positive in every season, including the hold-out and the live one.", height=340, key="xi")

st.subheader("Calibration by xP bucket")
fig = go.Figure()
kb = buck[buck.model == which]
top = max(kb.mean_xp.max(), kb.mean_actual.max()) * 1.05
fig.add_scatter(x=[0, top], y=[0, top], mode="lines", line=dict(color=viz.MUTED, dash="dot"), name="Perfect", hoverinfo="skip")
for k, (season_name, d) in enumerate(kb.groupby("season", sort=False)):
    fig.add_scatter(x=d.mean_xp.round(2), y=d.mean_actual.round(2), mode="lines+markers", name=season_name,
                    marker=dict(size=(d.player_gws ** 0.5 / 6).clip(6, 22)),
                    hovertemplate=season_name + ": projected %{x:.2f}, actual %{y:.2f}<extra></extra>")
fig.update_layout(title="Average projected against average actual points, by xP bucket",
                  xaxis_title="Average xP in the bucket", yaxis_title="Average actual points")
viz.chart(fig, "Points on the dotted line = players projected X points averaged X. Below the line the model is "
               "too generous, above it too cautious. Bigger markers hold more player-gameweeks; the top bucket "
               "is small and noisy.", height=420, key="calib")

st.subheader("Calibration by part of the score")
season = st.selectbox("Season", list(s.season), index=len(s) - 1)
k = comp[(comp.model == which) & (comp.season == season)]
fig = go.Figure()
fig.add_bar(x=k.part, y=k.actual.round(0), name="Actual", marker_color=viz.MUTED)
fig.add_bar(x=k.part, y=k.projected.round(0), name="Projected", marker_color=viz.ACCENT)
fig.update_layout(barmode="group", title=f"Projected against actual points by part, {season}", yaxis_title="Points",
                  xaxis=dict(tickfont=dict(family=viz.SANS)))
viz.chart(fig, "Each pair should be level. A blue bar taller than the grey one means that part is over-projected; "
               "the ratio is in the table below.", height=340, key="parts")
a, b = st.columns(2)
with a:
    c.show(k[["part", "projected", "actual", "ratio"]].rename(columns={
        "part": "Part", "projected": "Projected pts", "actual": "Actual pts", "ratio": "Projected / actual"}).round(2))
    st.caption("1.00 = projected exactly what was scored. Defensive contribution did not exist before 2025-26.")
with b:
    k = buck[(buck.model == which) & (buck.season == season)]
    c.show(k[["xp_bucket", "player_gws", "mean_xp", "mean_actual"]].rename(columns={
        "xp_bucket": "xP bucket", "player_gws": "Player-gameweeks", "mean_xp": "Average xP",
        "mean_actual": "Average actual"}).round(2))
    st.caption("Do players projected 4-5 points average 4-5? The two averages should match in each row.")

st.subheader("Trial log")
log = pd.read_csv(c.P / "trial_log.csv")
c.show(log.round(5), height=420)
st.caption(f"{log.trial.nunique()} trials, {(log.decision == 'ACCEPTED').sum()} accepted. One dial at a time: every "
           "candidate is scored on the tune set, the best is taken to the hold-out once, and the change is kept "
           "only if the hold-out improves. A fix aimed at one part of the score is judged on that part.")

st.subheader("Current dials")
a, b = st.columns(2)
with a:
    c.show(pd.DataFrame({"Projection dial": list(asdict(DIALS)), "Value": [str(v) for v in asdict(DIALS).values()]}))
with b:
    opt = {"DECAY (weight lost per further gameweek)": DECAY, "BENCH_OUTFIELD (bench outfielder's share of xP)": BENCH_OUTFIELD,
           "BENCH_GKP (reserve keeper's share)": BENCH_GKP, "FT_VALUE (xP credited per unused free transfer)": FT_VALUE,
           "MIN_GAIN (default transfer threshold, xP)": MIN_GAIN}
    c.show(pd.DataFrame({"Optimizer setting": list(opt), "Value": [str(v) for v in opt.values()]}))
    st.caption("The optimizer settings are judgement calls and have not been through the backtest.")

st.subheader("Transfer threshold backtest")
t = c.table("backtest_threshold")
pts = t.groupby(["threshold", "season"]).points.sum().unstack()
moves = t.groupby(["threshold", "season"]).transfers.sum().unstack().add_prefix("Transfers ")
out = pd.concat([pts.add_prefix("Points "), moves], axis=1).reset_index().rename(columns={"threshold": "Threshold (xP)"})
c.show(out)
st.caption(f"One simulated manager per threshold, GW{int(t.gw.min())}-{int(t.gw.max())}, best single swap each week "
           "if its projected gain beats the threshold. 99 = never transfer. Prices ignore the 50% rule and there "
           "are no automatic substitutions. Totals for thresholds 0 to 6 show no pattern, so the default of "
           f"{MIN_GAIN} is a judgement call, not a fitted value.")

st.subheader("Chip timing backtest")
cw = pd.read_csv(c.P / "chip_backtest_weeks.csv")
cp = pd.read_csv(c.P / "chip_backtest_plays.csv")
LABEL = {"none": "No chips", "calendar": "Calendar (late in each window)", "xp": "xP only (best projected week)",
         "rules": "Research rules (used in the app)", "hybrid": "Hybrid (xP first half, rules second)"}
order = ["none", "calendar", "xp", "rules", "hybrid"]
tot = cw.pivot_table(index="season", columns="strategy", values="points", aggfunc="sum")[order]
gain = tot.sub(tot["none"], axis=0).drop(columns="none")
fig = go.Figure()
colours = {"calendar": viz.MUTED, "xp": "#A78BFA", "rules": viz.ACCENT, "hybrid": viz.WARN}
for s in gain.columns:
    fig.add_trace(go.Bar(x=list(gain.index), y=gain[s], name=LABEL[s], marker_color=colours[s],
                         text=gain[s].map("{:+.0f}".format), textposition="outside"))
fig.update_layout(barmode="group", title="Points gained over playing no chips, per season", yaxis_title="points")
viz.chart(fig, "Every strategy that times chips with the model beats no chips in every season. Between the model-based "
               "strategies the order changes from season to season: the differences are smaller than the noise.",
          height=360, key="chip_bt")
summary = pd.DataFrame({"Strategy": [LABEL[s] for s in order],
                        "Points, 3 seasons": [tot[s].sum() for s in order],
                        "Over no chips": [tot[s].sum() - tot["none"].sum() for s in order]})
c.show(summary, decimals=0)
chip_pts = cp.pivot_table(index="chip", columns="strategy", values="chip_points", aggfunc="sum").reindex(
    index=["3xc", "bboost", "freehit"], columns=[s for s in order if s != "none"])
chip_pts.index = chip_pts.index.map({"3xc": "Triple Captain (captain's extra points)", "bboost": "Bench Boost (bench points)",
                                     "freehit": "Free Hit (over the planned squad that week)"})
SHORT = {"calendar": "Calendar", "xp": "Best projected week", "rules": "Research rules", "hybrid": "Hybrid"}
c.show(chip_pts.rename(columns=SHORT).reset_index().rename(columns={"chip": "Chip"}), decimals=0)
st.caption("One simulated manager per season, 2023-24 to 2025-26: starts with the model's best squad at GW2, makes the "
           "transfer planner's moves each week using only earlier matches, and scores the points that actually happened. "
           "Only the chip timing differs. Today's chip windows (two of each, split at GW19) in every season; no 50% sell "
           "rule, injury flags or automatic substitutions. The hybrid was proposed from the two tuning seasons, was worse "
           "on them (4,496 against 4,569) and better on the 2025-26 hold-out: rejected, so the app keeps the research "
           "rules. Path noise is about 90 points a season (in 2024-25 the same second-half rules scored 1,157 and 1,244 "
           "after different first halves), larger than the gaps between strategies. Script: scripts/backtest_chips.py.")

st.subheader("Scouting methods (Shubham's methods)")
st.markdown(
    "Two rules Shubham Tanna, who built this tool, uses to pick players, written down and tested on three past "
    "seasons:\n\n"
    "- **xG underperformer (Shubham's \"Barry\" method).** Buy attackers who create a lot (high xGI per 90) but "
    "whose goals and assists lag well behind, with secure or rising minutes and low ownership, before the goals, "
    "price and ownership catch up. Named after Thierno Barry (Everton), owned on this basis since GW1 of 2026-27.\n"
    "- **Form x zone matchup (Shubham's flank method).** Back an in-form attacker against an opponent that is weak "
    "on the side he attacks from, for example a right winger against a weak left side.")
mb = pd.read_csv(c.P / "methods_backtest.csv")
mb = mb[mb.outcome.str.startswith("points")].copy()
mb.loc[(mb.method == "Barry") & (mb.baseline == "vs control"), "baseline"] = "vs all secure attackers"
mb.loc[(mb.method == "Zone") & (mb.baseline == "vs control"), "baseline"] = "vs other in-form sided players"
allm = mb[mb.season == "all"].iloc[::-1]
labels = allm.method.map({"Barry": "xG underperformer", "Zone": "Form x zone"}) + ": " + allm.baseline
fig = go.Figure(go.Scatter(
    x=allm.difference, y=labels, mode="markers", marker=dict(size=11, color=viz.ACCENT),
    error_x=dict(type="data", symmetric=False, array=allm.ci_high - allm.difference,
                 arrayminus=allm.difference - allm.ci_low, color=viz.ACCENT, thickness=2),
    hovertemplate="%{y}<br>%{x:+.2f} points<extra></extra>"))
fig.add_vline(x=0, line=dict(color=viz.MUTED, dash="dot"))
fig.update_layout(title="Extra points from following each method, 2023-24 to 2025-26 (95% interval)",
                  xaxis_title="Points: next 5 GWs (xG underperformer), next match (form x zone)")
viz.chart(fig, "A bar that crosses the dotted zero line is no measurable edge. Both methods beat a plain pool of "
               "players, but neither beats the FDR pick or the control built to test its specific idea.", height=340,
          key="methods")
show = mb.assign(Method=mb.method.map({"Barry": "xG underperformer", "Zone": "Form x zone"}))[
    ["season", "Method", "baseline", "picks", "baseline_n", "method_mean", "baseline_mean", "difference", "ci_low", "ci_high"]]
c.show(show.rename(columns={"season": "Season", "baseline": "Compared with", "picks": "Picks", "baseline_n": "Compared n",
                            "method_mean": "Method avg", "baseline_mean": "Compared avg", "difference": "Difference",
                            "ci_low": "Low (95%)", "ci_high": "High (95%)"}), decimals=2)
st.caption("Each rule applied every gameweek with only earlier data. xG underperformer: the Scout rule (high xGI/90, "
           "goals + assists 1.0+ below xGI, secure or rising minutes, under 10% owned); points over the next 5 "
           "gameweeks. Form x zone: in-form attacker who takes 60%+ of his shots from one half of the pitch's width, "
           "against an opponent in the top third for xG conceded from that half; points in that match. Display only: "
           "neither enters xP. Script: scripts/backtest_methods.py.")
