"""Beerthon V3: daily market summary with optional confirmed signals."""
from pathlib import Path
import datetime as dt
import json,os,uuid,math
import requests
ROOT=Path(__file__).resolve().parent
DEFAULT='V3'
LABEL={DEFAULT:'回落轉強＋2R','V3':'分市況＋2R','廣度2R':'廣度直進＋2R'}
def config():
    return Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Beerthon'/'v3_notify.json'

def market_label(pct):
    if not math.isfinite(pct) or not 0<=pct<=100:
        raise ValueError("市場廣度無效")
    return '熊市' if pct<50 else '盤整' if pct<65 else '牛市'

def selection(data):
    day=data['date']
    rows=data['records'][DEFAULT]
    current={float(r['廣度']) for r in rows if r['選股日']==day}
    if len(current)!=1:raise ValueError('今日掃描廣度缺漏或不一致')
    pct=current.pop()
    label=market_label(pct)
    action={'熊市':'暫停新進場','盤整':'回落轉強＋2R','牛市':'直接進場＋2R'}[label]
    picks={}
    if pct>=50:
        for row in sorted(rows,key=lambda x:x['選股日']):
            if row['狀態']!='待開盤' or row.get('確認日')!=day or row.get('進場日') or row.get('出場日'):continue
            if row['選股日']>day or row['廣度']<50:continue
            if row['方式']=='直接' and (row['選股日']!=day or pct<65):continue
            if row['方式'] not in ('直接','回升'):continue
            lo,hi=float(row['原停損']),float(row['原目標'])
            if 0<lo<hi and math.isfinite(hi):picks[str(row['代號'])]=row
    return pct,label,action,[picks[k] for k in sorted(picks)]

def message(data,stamp,mode=DEFAULT,today=None):
    now=dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    day=data['date']
    if day!=(today or str(now.date())) or not stamp or data['stamp']!=stamp or stamp[:10]!=day or stamp[11:13]<'14':
        return ''
    try:pct,label,action,picks=selection(data)
    except (KeyError,ValueError,TypeError):return ''
    lines=[f"Beerthon V3｜{day}",f"市場廣度 {pct:.2f}%｜{label}｜{action}"]
    if not picks:lines.append("今日無符合進場條件的股票。")
    else:
        lines.extend([f"下一交易日進場候選 {len(picks)} 檔","開盤價須在區間內，不含上下限"])
        for r in picks:
            lines.append(f"{r['代號']} {r['名稱']}（{r['原停損']:.2f}～{r['原目標']:.2f}）")
    return chr(10).join(lines)

def dispatch(msg,day,mode,token,target='',broadcast=False):
    if not msg:return '無有效報表，未發送。'
    if not token or not (target or broadcast):return '缺少 LINE 權杖或指定對象，未發送。'
    if len(msg.encode('utf-16-le'))>10000:return '內容超長，未發送。'
    endpoint='push' if target else 'broadcast'
    body={'messages':[{'type':'text','text':msg}]}
    if target:body['to']=target
    key=str(uuid.uuid5(uuid.NAMESPACE_URL,f'beerthon-v3:{day}:{mode}:{target or endpoint}'))
    try:
        res=requests.post('https://api.line.me/v2/bot/message/'+endpoint,
            headers={'Authorization':'Bearer '+token,'X-Line-Retry-Key':key},json=body,timeout=20,allow_redirects=False)
    except requests.RequestException:
        return 'LINE 連線異常，接受狀態未知，請用相同模式重試。'
    if res.status_code==200:return 'LINE 已接受通知。'
    if res.status_code==409 and res.headers.get('x-line-accepted-request-id'):return '同日同模式已接受，不重複發送。'
    return 'LINE 未接受，HTTP '+str(res.status_code)

def local():
    if not config().exists():return '自動通知未設定。'
    cfg=json.loads(config().read_text(encoding='utf8'))
    if cfg['delivery']=='off':return '自動通知已關閉。'
    mode=DEFAULT
    data=json.loads((ROOT/'v3_report.json').read_text(encoding='utf-8-sig'))
    stamp=json.loads((ROOT/'analysis_result.json').read_text(encoding='utf-8-sig'))['analysis_time']
    msg=message(data,stamp,mode)
    if not msg:return '今日報表未同步或缺少廣度，未發送。'
    try:import tomllib
    except ImportError:import tomli as tomllib
    f=ROOT/'.streamlit'/'secrets.toml'
    secrets=tomllib.loads(f.read_text(encoding='utf-8-sig')) if f.exists() else {}
    token=secrets.get('LINE_CHANNEL_ACCESS_TOKEN') or os.getenv('LINE_CHANNEL_ACCESS_TOKEN')
    target=cfg.get('target') or secrets.get('LINE_TARGET_ID') or secrets.get('LINE_GROUP_ID')
    broad=cfg['delivery']=='broadcast'
    return dispatch(msg,data['date'],mode,token,'' if broad else target,broad)

def after_upload():
    try:print('V3 LINE ｜'+local())
    except Exception as e:print('LINE 設定或報表異常，請檢查。',type(e).__name__)

def panel(data,result):
    mode=DEFAULT
    import streamlit as st
    if st.session_state.get('admin_ok')!=True:return
    msg=message(data,result.get('analysis_time'),mode)
    with st.expander('LINE ｜每日市況與進場候選'):
        if not msg:
            st.caption('今日報表未同步或缺少廣度，不發送。')
            return
        st.text(msg)
        try:
            token=st.secrets.get('LINE_CHANNEL_ACCESS_TOKEN')
            target=st.secrets.get('LINE_TARGET_ID') or st.secrets.get('LINE_GROUP_ID')
        except Exception:
            st.warning('尚未設定 LINE Secrets。');return
        if not token:st.warning('尚未設定 LINE 權杖。');return
        if not target and not st.checkbox('確認廣播給此官方帳號全部好友',key='bcast_'+mode+data['date']):return
        if st.button('傳送至指定對象' if target else '廣播給全部好友',key='v3send_'+mode):
            st.info(dispatch(msg,data['date'],mode,token,target,not target))
if __name__=='__main__':after_upload()

