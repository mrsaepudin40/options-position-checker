#!/usr/bin/env python3
"""Check an options position from a supplied snapshot. Stdlib only, no network."""
import argparse, json, sys

REQUIRED = ["underlying","option_type","side","strike","spot","entry_premium",
            "current_premium","contracts","days_to_expiry","horizon_days",
            "expected_spot_change_pct","account_equity_usd"]
OPTIONAL = ["multiplier","implied_volatility_pct","iv_percentile",
            "theta_per_contract_per_day","delta","bid","ask",
            "american_style","event_before_expiry","collateral_usd"]

def num(d,k):
    v=d[k]
    if isinstance(v,bool) or not isinstance(v,(int,float)):
        raise ValueError(f"{k} must be a number")
    return float(v)

def main():
    p=argparse.ArgumentParser(description="Options position checker")
    p.add_argument("--input",required=True); p.add_argument("--output",required=True)
    a=p.parse_args()
    try:
        with open(a.input,encoding="utf-8") as f: d=json.load(f)
        if not isinstance(d,dict): raise ValueError("input must be a JSON object")
        missing=[k for k in REQUIRED if k not in d]
        if missing: raise ValueError("missing required fields: "+", ".join(missing))
        if d["option_type"] not in ("call","put"): raise ValueError("option_type must be call or put")
        if d["side"] not in ("long","short"): raise ValueError("side must be long or short")
        strike,spot=num(d,"strike"),num(d,"spot")
        entry,current=num(d,"entry_premium"),num(d,"current_premium")
        contracts,days,horizon=num(d,"contracts"),num(d,"days_to_expiry"),num(d,"horizon_days")
        expected_chg,equity=num(d,"expected_spot_change_pct"),num(d,"account_equity_usd")
        mult=float(d.get("multiplier",1))
        for name,v in [("strike",strike),("spot",spot),("contracts",contracts),
                       ("account_equity_usd",equity),("multiplier",mult)]:
            if v<=0: raise ValueError(f"{name} must be > 0")
        if entry<0 or current<0 or horizon<0: raise ValueError("premiums and horizon_days must be >= 0")
        is_call=d["option_type"]=="call"; is_long=d["side"]=="long"
        units=contracts*mult
        intrinsic=max(spot-strike,0) if is_call else max(strike-spot,0)
        extrinsic=current-intrinsic
        moneyness_pct=((spot/strike-1) if is_call else (strike/spot-1))*100
        breakeven=strike+entry if is_call else strike-entry
        # Positive = spot must still move this far in the favourable direction.
        required_move_pct=((breakeven/spot-1) if is_call else (1-breakeven/spot))*100
        pnl=(current-entry)*units if is_long else (entry-current)*units
        position_value=current*units
        if is_long:
            max_loss=entry*units
            max_profit=None if is_call else max(strike-entry,0)*units
        else:
            max_profit=entry*units
            max_loss=None if is_call else max(strike-entry,0)*units
        # Theta: use quoted theta if given, else a labelled linear extrinsic-decay estimate.
        if "theta_per_contract_per_day" in d:
            theta_pnl=float(d["theta_per_contract_per_day"])*units*horizon
            theta_source="quoted theta"
        elif days>0:
            decay=min(horizon,days)/days*max(extrinsic,0)*units
            theta_pnl=-decay if is_long else decay
            theta_source="linear extrinsic-decay estimate (no quoted theta)"
        else:
            theta_pnl=0.0; theta_source="expired"
        theta_bleed_pct=(abs(theta_pnl)/position_value*100) if position_value>0 else 0.0
        expected_spot=spot*(1+expected_chg/100)
        exp_intrinsic=max(expected_spot-strike,0) if is_call else max(strike-expected_spot,0)
        expiry_pnl_at_expected=((exp_intrinsic-entry) if is_long else (entry-exp_intrinsic))*units
        spread_pct=None
        if "bid" in d and "ask" in d:
            bid,ask=float(d["bid"]),float(d["ask"]); mid=(bid+ask)/2
            spread_pct=((ask-bid)/mid*100) if mid>0 else None

        score=100; flags=[]; green=[]; blockers=[]
        def deduct(points,code,msg):
            nonlocal score; score-=points
            flags.append({"code":code,"deduction":points,"message":msg})
        # Hard blockers
        if days<=0: blockers.append("Option is at/past expiry (days_to_expiry <= 0) — settle or close, do not hold.")
        if max_loss is not None and max_loss>equity:
            blockers.append(f"Maximum loss ${max_loss:,.2f} exceeds account equity ${equity:,.2f}.")
        if not is_long and is_call:
            collateral=float(d.get("collateral_usd",0))
            if collateral < spot*units:
                blockers.append(f"Naked short call: collateral ${collateral:,.2f} is below underlying notional ${spot*units:,.2f} — loss is theoretically unlimited.")
        if is_long and "bid" in d and float(d["bid"])<=0:
            blockers.append("Bid is 0 — there is no exit liquidity at any price right now.")
        if is_long and current<=0 and days>0:
            blockers.append("Current premium is 0 while time remains — position is worthless or unquoted; verify before holding.")
        # Deductions
        otm=moneyness_pct<0
        if is_long and otm and days<=2: deduct(35,"expiry_otm_critical",f"Out of the money with {days:g} day(s) to expiry — needs a {abs(moneyness_pct):.1f}% move just to reach the strike.")
        elif is_long and otm and days<=7: deduct(20,"expiry_otm_soon",f"Out of the money with {days:g} days to expiry.")
        elif is_long and otm and days<=14: deduct(10,"expiry_otm_near",f"Out of the money with {days:g} days to expiry — time decay is accelerating.")
        if is_long and required_move_pct>10: deduct(25,"breakeven_far",f"Spot must move {required_move_pct:.1f}% favourably just to break even at expiry ({breakeven:,.2f}).")
        elif is_long and required_move_pct>5: deduct(10,"breakeven_distant",f"Spot must move {required_move_pct:.1f}% favourably to break even at expiry ({breakeven:,.2f}).")
        elif is_long and required_move_pct>2: deduct(5,"breakeven_some_distance",f"Spot must move {required_move_pct:.1f}% favourably to break even at expiry.")
        if is_long and current>0 and extrinsic/current>0.8 and days<=14:
            deduct(8,"extrinsic_heavy",f"{extrinsic/current*100:.0f}% of the premium is extrinsic (time) value with {days:g} days left — it decays to zero.")
        if is_long and theta_bleed_pct>25: deduct(20,"theta_bleed_severe",f"Theta over {horizon:g}d costs about ${abs(theta_pnl):,.2f} ({theta_bleed_pct:.0f}% of position value).")
        elif is_long and theta_bleed_pct>10: deduct(8,"theta_bleed",f"Theta over {horizon:g}d costs about ${abs(theta_pnl):,.2f} ({theta_bleed_pct:.0f}% of position value).")
        elif is_long and theta_bleed_pct>5: deduct(4,"theta_bleed_mild",f"Theta over {horizon:g}d costs about ${abs(theta_pnl):,.2f} ({theta_bleed_pct:.0f}% of position value).")
        if spread_pct is not None:
            if spread_pct>20: deduct(15,"spread_wide",f"Bid/ask spread is {spread_pct:.1f}% of mid — exiting costs a large slice of value.")
            elif spread_pct>10: deduct(5,"spread_notable",f"Bid/ask spread is {spread_pct:.1f}% of mid.")
        ivp=d.get("iv_percentile")
        if ivp is not None:
            ivp=float(ivp)
            if is_long and ivp>=90: deduct(15,"iv_percentile_extreme",f"IV percentile {ivp:g} — long premium is historically expensive; an IV crush hurts even if direction is right.")
            elif is_long and ivp>=75: deduct(5,"iv_percentile_high",f"IV percentile {ivp:g} — premium is expensive versus its own history.")
            elif not is_long and ivp<=10: deduct(10,"iv_percentile_low_short",f"IV percentile {ivp:g} — short premium is historically cheap for the risk taken.")
        risk_base=max_loss if max_loss is not None else spot*units
        risk_pct=risk_base/equity*100
        if risk_pct>10: deduct(20,"position_size_large",f"Capital at risk ${risk_base:,.2f} is {risk_pct:.1f}% of equity.")
        elif risk_pct>5: deduct(10,"position_size_notable",f"Capital at risk ${risk_base:,.2f} is {risk_pct:.1f}% of equity.")
        elif risk_pct>2: deduct(5,"position_size_moderate",f"Capital at risk ${risk_base:,.2f} is {risk_pct:.1f}% of equity.")
        delta=d.get("delta")
        if delta is not None:
            ad=abs(float(delta))
            if is_long and ad<0.10: deduct(15,"delta_lottery",f"|delta| {ad:.2f} — a lottery ticket; most such options expire worthless.")
            elif is_long and ad<0.20: deduct(8,"delta_low",f"|delta| {ad:.2f} — low probability of finishing in the money.")
            if not is_long and ad>0.80: deduct(15,"delta_deep_itm_short",f"|delta| {ad:.2f} short — deep in the money, assignment/exercise risk is high.")
        if not is_long and d.get("american_style") and not otm and extrinsic < 0.02*spot:
            deduct(20,"early_assignment_risk","Short American option in the money with little extrinsic value left — early assignment is rational for the holder.")
        if horizon>=days and days>0 and expiry_pnl_at_expected<0 and is_long:
            deduct(10,"expected_move_insufficient",f"At your expected {expected_chg:+.1f}% spot move held to expiry, PnL is ${expiry_pnl_at_expected:,.2f}.")
        if d.get("event_before_expiry") and is_long and ivp is not None and float(ivp)>=75:
            deduct(5,"event_iv_crush","A known event sits before expiry with elevated IV — expect an IV crush after it.")
        # Green flags
        if moneyness_pct>0: green.append(f"In the money by {moneyness_pct:.1f}%.")
        if required_move_pct<=0: green.append(f"Spot is already past breakeven ({breakeven:,.2f}).")
        if not is_long and theta_pnl>0: green.append(f"Theta works for this short position: about +${theta_pnl:,.2f} over {horizon:g}d if spot/IV stand still.")
        if spread_pct is not None and spread_pct<=5: green.append(f"Tight bid/ask spread ({spread_pct:.1f}% of mid).")
        if days>=30: green.append(f"{days:g} days to expiry — time decay is not yet the dominant risk.")
        unknown=[k for k in OPTIONAL if k not in d]
        score=max(0,min(100,score))
        verdict="CLOSE NOW" if blockers or score<60 else ("MANAGE" if score<90 else "HOLD")
        report={
            "underlying":d["underlying"],"option_type":d["option_type"],"side":d["side"],
            "score":score,"verdict":verdict,"hard_blockers":blockers,"flags":flags,
            "green_flags":green,"unknown_facts":unknown,
            "math":{
                "moneyness_pct":round(moneyness_pct,2),"intrinsic_per_contract":round(intrinsic,4),
                "extrinsic_per_contract":round(extrinsic,4),"breakeven":round(breakeven,4),
                "required_move_to_breakeven_pct":round(required_move_pct,2),
                "current_pnl_usd":round(pnl,2),"position_value_usd":round(position_value,2),
                "max_loss_usd":(round(max_loss,2) if max_loss is not None else None),
                "max_profit_usd":(round(max_profit,2) if max_profit is not None else None),
                "theta_pnl_over_horizon_usd":round(theta_pnl,2),"theta_source":theta_source,
                "theta_bleed_pct_of_value":round(theta_bleed_pct,2),
                "expected_spot":round(expected_spot,4),
                "expiry_pnl_at_expected_spot_usd":round(expiry_pnl_at_expected,2),
                "spread_pct_of_mid":(round(spread_pct,2) if spread_pct is not None else None),
                "capital_at_risk_pct_of_equity":round(risk_pct,2),
            },
            "note":"Snapshot score only. Greeks/IV are as supplied; re-check live quotes before acting. Not financial advice.",
        }
        with open(a.output,"w",encoding="utf-8") as f: json.dump(report,f,indent=2); f.write("\n")
        print(f"{d['underlying']} {d['side']} {d['option_type']} strike {strike:g}: {score}/100 — {verdict}")
        print(f"Moneyness {moneyness_pct:+.1f}%, breakeven {breakeven:,.2f} (needs {required_move_pct:+.1f}%), PnL ${pnl:,.2f}, theta {horizon:g}d ${theta_pnl:,.2f}")
        for b in blockers: print(f"HARD BLOCKER: {b}")
        for fl in flags: print(f"-{fl['deduction']} [{fl['code']}] {fl['message']}")
        return 0
    except Exception as e:
        print(f"error: {e}",file=sys.stderr); return 1

if __name__=="__main__": sys.exit(main())
