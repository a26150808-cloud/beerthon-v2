"""Build V3 from the local, separately installed Beerthon_V3 bundle."""
import sys,json,csv,datetime,os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
B=ROOT/'Beerthon_V3'
sys.path.insert(0,str(B))
import forward as fw
from rules import Bar,pnl

def build(root,output,refresh=True):
    picks=fw.snapshot(root)
    day=picks[0]['time'][:10]
    days,bars,sigs=fw.history()
    if day<days[-1]:raise ValueError('V3 日期比掃描結果新')
    pending=None
    if day>days[-1]:
        if not refresh:raise ValueError('日期錯誤')
        import yfinance as yf
        def quotes(sym):
            a=yf.Ticker(sym).history(start=days[-1],end=str(datetime.date.fromisoformat(day)+datetime.timedelta(days=1)),auto_adjust=False,actions=False)
            out={}
            for dt,y in a.iterrows():
                b=Bar(*(round(float(y[k]),4) for k in ['Open','High','Low','Close','Volume']))
                if str(dt.date())>days[-1] and b.valid():out[str(dt.date())]=[b.o,b.h,b.l,b.c,b.v]
            return out
        sessions=sorted(quotes('2330.TW'))
        if not sessions or sessions[-1]!=day or sessions!=sorted(quotes('0050.TW')):raise ValueError('行情未到齊或休市，停止')
        active=set()
        for m in ['廣度回升2R','V3','廣度2R']:
            active.update(x['代號'] for x in fw.paper(days,bars,sigs,days[-1],m) if x['狀態'] in ('等待回升','等待回落','待開盤','持有中'))
        values={d:{} for d in sessions}
        for code in sorted(active|{x['code'] for x in picks}):
            try:q=quotes(code+'.TW')
            except Exception:q={}
            if not q:q=quotes(code+'.TWO')
            if day not in q or (code in active and not set(sessions)<=q.keys()):raise ValueError(code+' 行情不完整，停止')
            for d in sessions:
                if d in q:
                    values[d][code]=q[d]
                    bars[d,code]=Bar(*q[d])
        pending={d:dict(bars=values[d],signals=picks if d==day else []) for d in sessions}
        days.extend(sessions);sigs.extend(picks)
    elif [x for x in sigs if x['time'][:10]==day][0]['time']!=picks[0]['time']:
        raise ValueError('同日已記錄其他批次，請勿重複掃描')
    if len(picks)!=10 or any(abs(bars[day,x['code']].c-x['entry'])>.0001 for x in picks):raise ValueError('TOP10 價格不符')
    old=json.loads((root/'trade_tracking.json').read_text(encoding='utf-8-sig'))['records']
    old=[x for x in old if x['analysis_date']>'2026-12-21' and x['source']=='低價股TOP10' and x['max_tracking_days']==20]
    def stat(label,vals):
        return dict(策略=label,結案=len(vals),勝率百分比=round(100*sum(v>0 for v in vals)/len(vals),2) if vals else None,平均淨報酬百分比=round(sum(vals)/len(vals),3) if vals else None)
    benchmark=[]
    with open(B/'results/summary.csv',encoding='utf-8-sig') as f:
        for x in csv.DictReader(f):
            if x['區間']=='全期' and x['版本'] in ['V2','廣度回升2R','V3','廣度2R','廣度原價位']:
                benchmark.append(dict(策略=x['版本'],成交=int(x['成交']),勝率百分比=float(x['費後勝率']),平均淨報酬百分比=float(x['平均淨報酬']),每訊號百分比=float(x['每原訊號淨報酬'])))
    report=dict(date=day,stamp=picks[0]['time'],records={},benchmark=benchmark,forward={})
    for m in ['廣度回升2R','V3','廣度2R']:
        rows=fw.paper(days,bars,sigs,day,m)
        rows=[x for x in rows if x['選股日']>='2026-11-17']
        report['records'][m]=rows
        forward=[x for x in rows if x['選股日']>'2026-12-21']
        keys={(x['選股日'],x['代號']) for x in forward}
        v2=[pnl(x['entry_price'],x['exit_price']) for x in old if (x['analysis_date'],x['股票代號']) in keys and x.get('exit_price')]
        held={};unique=[]
        for x in sorted(forward,key=lambda r:(r['進場日'] or '9999',r['選股日'])):
            if x['進場日'] and held.get(x['代號'],'')<x['進場日']:
                held[x['代號']]=x['出場日'] or '9999'
                if x['淨報酬'] is not None:unique.append(x['淨報酬'])
        report['forward'][m]=[stat('V2',v2),stat(m,[x['淨報酬'] for x in forward if x['淨報酬'] is not None]),stat('同股不重複持有',unique)]
    output.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n',encoding='utf8')
    if pending:
        fw.F.mkdir(exist_ok=True)
        for d,data in pending.items():
            with (fw.F/(d+'.json')).open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False)

if __name__=='__main__':
    build(ROOT,ROOT/'v3_report.json')

