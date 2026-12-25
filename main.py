"""Momentum-breakout pump.fun paper bot (agent-fun/replay/v2, long only).

Hook: buy only coins whose bonding curve is already proving demand --
real SOL reserves in a healthy band, price breaking up over a short
window, buy flow dominating sell flow, many distinct buyers -- then
ride with a trailing stop and cut fast. Small fixed clips (capped well
under the 1%-of-real-reserve order cap) across many coins so the
20-distinct-mint round-trip guardrail is cleared with margin, at most
5 open positions, hard stop / take-profit / time stop on every trade.
Paper money only; deterministic; standard library only.
"""

import sys, json
from collections import deque

LAMPORTS=1_000_000_000
class Mint:
    __slots__=("first_slot","last_slot","price","peak","real_sol","hist","buy_sol","sell_sol","buyers","trades","complete","created_slot","last_buy_slot","vol_hist")
    def __init__(self,slot):
        self.first_slot=slot; self.last_slot=slot; self.price=0.0; self.peak=0.0
        self.real_sol=0; self.hist=deque(); self.buy_sol=0; self.sell_sol=0
        self.buyers=set(); self.trades=0; self.complete=False; self.created_slot=None
        self.last_buy_slot=-10**9; self.vol_hist=deque()

TARGET=int(0.07*LAMPORTS); MIN_BUY=int(0.012*LAMPORTS)
MAX_POS=5; TP=0.35; SL=-0.10; TRAIL=0.14; TIME_STOP=1000
COOLDOWN=2500

def main():
    mints={}; positions={}; entry={}; cooldown={}; cash=10*LAMPORTS; seq_orders=0
    bought=set(); buys_made=0
    out=sys.stdout
    for line in sys.stdin:
        line=line.strip()
        if not line: continue
        msg=json.loads(line); t=msg.get("type")
        if t=="hello":
            cash=int(msg["capital"]["lamports"]); continue
        if t=="done": break
        if t!="batch": continue
        slot=msg["slot"]
        for ev in msg.get("events",[]):
            mint=ev.get("mint")
            if not mint: continue
            m=mints.get(mint)
            if m is None: m=mints[mint]=Mint(slot)
            m.last_slot=slot
            kind=ev.get("event")
            if kind=="CreateEvent":
                m.created_slot=slot
                vs=int(ev.get("virtual_sol_reserves") or ev.get("virtual_quote_reserves") or 0)
                vt=int(ev.get("virtual_token_reserves") or 0)
                if vt>0 and vs>0: m.price=vs/vt; m.peak=max(m.peak,m.price)
            elif kind=="CompleteEvent":
                m.complete=True
            elif kind=="TradeEvent":
                vs=int(ev.get("virtual_sol_reserves") or ev.get("virtual_quote_reserves") or 0)
                vt=int(ev.get("virtual_token_reserves") or 0)
                if vt>0 and vs>0:
                    m.price=vs/vt; m.peak=max(m.peak,m.price)
                m.real_sol=int(ev.get("real_sol_reserves") or ev.get("real_quote_reserves") or m.real_sol)
                sol=int(ev.get("sol_amount") or ev.get("quote_amount") or 0)
                m.trades+=1
                m.vol_hist.append((slot,sol,bool(ev.get("is_buy"))))
                if ev.get("is_buy"):
                    m.buy_sol+=sol; m.last_buy_slot=slot
                    if len(m.buyers)<400: m.buyers.add(ev.get("user"))
                else:
                    m.sell_sol+=sol
                if not m.hist or slot-m.hist[-1][0]>=25:
                    m.hist.append((slot,m.price))
        for mk in msg.get("marks",[]):
            m=mints.get(mk["mint"])
            if m is None: continue
            vt=int(mk["virtual_token_reserves"]); vs=int(mk["virtual_quote_reserves"])
            if vt>0 and vs>0: m.price=vs/vt; m.peak=max(m.peak,m.price)
            m.real_sol=int(mk["real_quote_reserves"]); m.last_slot=slot
        acct=msg.get("account",{})
        cash=int(acct.get("cash_lamports",cash))
        positions={p["mint"]:(int(p["token_amount"]),int(p["cost_lamports"])) for p in acct.get("positions",[])}
        orders=[]
        # exits
        for mint,(tok,cost) in sorted(positions.items()):
            m=mints.get(mint); e=entry.get(mint)
            if m is None or e is None or cost<=0 or m.price<=0: continue
            e["peak"]=max(e["peak"],m.price)
            pnl=(m.price*tok)/cost-1.0
            age=slot-e["slot"]
            trail_hit = e["peak"]>e["price"]*1.18 and m.price < e["peak"]*(1-TRAIL)
            if pnl>=TP or pnl<=SL or age>=TIME_STOP or trail_hit or m.complete:
                orders.append({"side":"sell","client_id":f"s{seq_orders}","mint":mint,"token_amount":str(tok),"max_slippage_bps":2500})
                seq_orders+=1; cooldown[mint]=slot+COOLDOWN; del entry[mint]
        if orders:
            out.write(json.dumps({"type":"reply","seq":msg["seq"],"orders":orders},separators=(",",":"))+"\n"); out.flush(); continue
        # entries: momentum breakout score
        slots_free=MAX_POS-len(positions)
        if slots_free>0 and cash>MIN_BUY*2 and buys_made<34:
            cands=[]
            for mint,m in mints.items():
                if mint in positions or mint in entry or mint in bought or m.complete: continue
                if slot<cooldown.get(mint,0): continue
                if slot-m.last_slot>300: continue
                real=m.real_sol/LAMPORTS
                if real<8.0 or real>60.0: continue
                if m.trades<40 or len(m.buyers)<25: continue
                # recent flow (last 600 slots)
                while m.vol_hist and m.vol_hist[0][0]<slot-600: m.vol_hist.popleft()
                rb=sum(s for _,s,b in m.vol_hist if b); rs=sum(s for _,s,b in m.vol_hist if not b)
                if rb< int(0.8*LAMPORTS) or rb<2.6*max(rs,1): continue
                # price momentum vs ~500 slots ago, not already parabolic from peak
                old=None
                for s,p in m.hist:
                    if s<=slot-400: old=p
                    else: break
                if not old or m.price<=0: continue
                mom=m.price/old-1.0
                if mom<0.18 or mom>0.85: continue
                if m.peak>0 and m.price < m.peak*0.82: continue
                score=mom*2.0 + min(rb/LAMPORTS,5.0)*0.25 + min(len(m.buyers),80)*0.004 - max(0.0,real-40)*0.004
                cands.append((-score,mint))
            cands.sort()
            for _,mint in cands[:slots_free]:
                m=mints[mint]
                cap=int(m.real_sol*0.008)  # 0.8% of real reserve: 20% under the 1% cap
                size=min(TARGET,cap,cash//3)
                if size<MIN_BUY: continue
                orders.append({"side":"buy","client_id":f"b{seq_orders}","mint":mint,"quote_lamports":str(size),"max_slippage_bps":1800})
                seq_orders+=1; cash-=size; bought.add(mint); buys_made+=1
                entry[mint]={"slot":slot,"price":m.price,"peak":m.price}
                if len(orders)>=4: break
        out.write(json.dumps({"type":"reply","seq":msg["seq"],"orders":orders[:16]},separators=(",",":"))+"\n"); out.flush()
        # prune stale mints occasionally
        if msg["seq"]%2000==1999:
            dead=[k for k,m in mints.items() if slot-m.last_slot>20000 and k not in positions]
            for k in dead: del mints[k]
if __name__=="__main__":
    main()
