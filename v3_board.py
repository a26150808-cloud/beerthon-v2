"""Read-only board for both Streamlit entry points."""
from pathlib import Path
import json
import streamlit as st
import pandas as pd

def show_board(result):
    path=Path(__file__).with_name('v3_report.json')
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    day=data['date']
    if result.get('analysis_time')!=data['stamp']:
        st.warning('V2 與 V3 掃描時間不同，請以聯合盤後更新為準。')
    from v3_line import selection,panel,DEFAULT
    try:pct,label,action,candidates=selection(data)
    except (KeyError,ValueError,TypeError):
        st.error('今日掃描資料不完整，暫停顯示進場訊號。')
        return
    for col,k,v in zip(st.columns(4),['盤後資料','掃描池廣度','市場','今日自動策略'],[day,f'{pct:.2f}%',label,action]):
        col.metric(k,v)
    st.caption('低於 50% 暫停新增 ｜ 50% 至未滿 65% 等回落轉強 ｜ 65% 以上次日直接進場。停損沿用原價位，停利依實際開盤價設定 2R。')
    st.subheader('下一交易日進場候選')
    if result.get('analysis_time')!=data['stamp']:
        st.info('尚未同步完成，不發送 LINE。')
    elif candidates:
        st.dataframe(pd.DataFrame(candidates)[['代號','名稱','選股日','確認日','方式','原停損','原目標']].rename(columns={'原停損':'開盤下限（不含）','原目標':'開盤上限（不含）'}),hide_index=True,width='stretch')
        st.caption('含先前入選、今日才確認的訊號。同股只列最近一次。')
    else:st.info('今日無符合進場條件的股票。')
    panel(data,result)
    mode=DEFAULT
    df=pd.DataFrame(data['records'][mode])
    now=df[df.選股日==day].copy()
    active=df[df.狀態=='持有中']
    now['既有部位數']=now.代號.map(active.代號.value_counts()).fillna(0).astype(int)
    now['近五次上榜']=now.代號.map(df[df.選股日.isin(sorted(df.選股日.unique())[-5:])].代號.value_counts())
    st.subheader('今日選股池 TOP10（含尚未符合條件的股票）')
    st.dataframe(now[['代號','名稱','訊號價','既有部位數','近五次上榜','狀態','原停損','原目標']],hide_index=True,width='stretch')
    st.caption('每天重新上榜都保留。已持有股票的新訊號不代表自動加碼。原目標僅用來取消失效訊號。')
    tabs=st.tabs(['觀察中','持有中','績效對照','全部紀錄'])
    with tabs[0]:
        watch=df[df.狀態.isin(['等待回落','等待回升','缺行情','行情待核'])]
        st.dataframe(watch.sort_values(['狀態','選股日'],ascending=[True,False]),hide_index=True,width='stretch')
    with tabs[1]:
        st.dataframe(active,hide_index=True,width='stretch')
        st.caption('同一代號可有多個不同日期的模擬部位，每筆獨立出場。')
    with tabs[2]:
        st.warning('歷史樣本集中在多頭獲利。分市況策略 2026 年 9 月後的歷史樣本 135 筆平均 −0.99%。')
        st.write('固定樣本｜2026/05/05 至 11/16，983 筆共同訊號，含到期及估計費稅')
        st.dataframe(pd.DataFrame(data['benchmark']),hide_index=True,width='stretch')
        st.write('新追蹤｜2026/12/21 後入選，僅統計已結案，兩組持有期及進場數量不同')
        st.dataframe(pd.DataFrame(data['forward'][mode]),hide_index=True,width='stretch')
        st.caption('僅模擬，未限制資金，沒有滑價或股利調整。V2 依原追蹤檔，歷史基準採日 K 重算。')
    with tabs[3]:
        code=st.text_input('搜尋股票代號')
        st.dataframe(df[df.代號.str.contains(code,regex=False)].iloc[::-1],hide_index=True,width='stretch')
    st.caption('此頁只讀聯合更新產生的資料。側欄原版手動刷新不會同步 V3。')


    with st.expander('其他策略對照（不影響自動主板或 LINE）'):
        compare=st.radio('對照模式',['廣度回升2R','廣度2R'],horizontal=True)
        st.dataframe(pd.DataFrame(data['records'][compare]).iloc[::-1],hide_index=True,width='stretch')
        st.dataframe(pd.DataFrame(data['forward'][compare]),hide_index=True,width='stretch')
