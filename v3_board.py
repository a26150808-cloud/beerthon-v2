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
    mode=st.radio('V3 模擬策略',['廣度回升2R','V3','廣度2R'],format_func=lambda m:{'V3':'分市況切換','廣度2R':'廣度＋直接進場＋2R','廣度回升2R':'廣度＋回落轉強＋2R'}[m],horizontal=True)
    df=pd.DataFrame(data['records'][mode])
    now=df[df.選股日==day].copy()
    active=df[df.狀態=='持有中']
    pct=now.iloc[0].廣度
    for col,k,v in zip(st.columns(4),['盤後資料','掃描池廣度','市場','新訊號'],[day,f'{pct:.2f}%',now.iloc[0].市況,now.iloc[0].方式]):
        col.metric(k,v)
    st.caption('廣度不足 50% 暫停新增。預設等五日內回落至少 2% 再收高，次日開盤模擬進場。分市況模式在廣度達 65% 時改直接進場。原停損，依成交風險設定 2R，最長 20 個交易日。')
    now['既有部位數']=now.代號.map(active.代號.value_counts()).fillna(0).astype(int)
    now['近五次上榜']=now.代號.map(df[df.選股日.isin(sorted(df.選股日.unique())[-5:])].代號.value_counts())
    st.subheader('今日低價股 TOP10')
    st.dataframe(now[['代號','名稱','訊號價','既有部位數','近五次上榜','狀態','原停損','原目標']],hide_index=True,width='stretch')
    st.caption('每天重新上榜都保留。已持有股票的新訊號不代表自動加碼。原目標僅用來取消失效訊號。')
    tabs=st.tabs(['待開盤及觀察','持有中','績效對照','全部紀錄'])
    with tabs[0]:
        watch=df[df.狀態.isin(['待開盤','等待回落','等待回升','缺行情','行情待核'])]
        st.dataframe(watch.sort_values(['狀態','選股日'],ascending=[True,False]),hide_index=True,width='stretch')
    with tabs[1]:
        st.dataframe(active,hide_index=True,width='stretch')
        st.caption('同一代號可有多個不同日期的模擬部位，每筆獨立出場。')
    with tabs[2]:
        st.warning('歷史樣本集中在多頭獲利。預設策略 2026 年 7 月起 62 筆平均 −0.48%，9 月起 32 筆平均 −0.62%。')
        st.write('固定樣本｜2026/05/05 至 11/16，983 筆共同訊號，含到期及估計費稅')
        st.dataframe(pd.DataFrame(data['benchmark']),hide_index=True,width='stretch')
        st.write('新追蹤｜2026/12/21 後入選，僅統計已結案，兩組持有期及進場數量不同')
        st.dataframe(pd.DataFrame(data['forward'][mode]),hide_index=True,width='stretch')
        st.caption('僅模擬，未限制資金，沒有滑價或股利調整。V2 依原追蹤檔，歷史基準採日 K 重算。')
    with tabs[3]:
        code=st.text_input('搜尋股票代號')
        st.dataframe(df[df.代號.str.contains(code,regex=False)].iloc[::-1],hide_index=True,width='stretch')
    st.caption('此頁只讀聯合更新產生的資料。側欄原版手動刷新不會同步 V3。')

