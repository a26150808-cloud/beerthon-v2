"""One scan, two strategies. Run after 14:00 Taipei time."""
import sys,os,datetime as dt,subprocess,json,tempfile,shutil
from pathlib import Path
from v3_daily import build,ROOT,B

V2=['analysis_result.json','top10_history.json','low_price_top10_history.json','trade_tracking.json','analysis_log.json']
FILES=V2+['v3_report.json']
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT).decode('utf8').strip()
def check():
    if git('branch','--show-current')!='main' or git('status','--porcelain','--untracked-files=no'):
        raise RuntimeError('需要 main 且已追蹤檔案無未提交修改。')
    if git('rev-parse','HEAD')!=git('rev-parse','origin/main'):
        raise RuntimeError('本機與遠端不一致，停止。')
def now():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)
def main():
    os.chdir(ROOT)
    start=now()
    if start.hour<14 or start.weekday()>4:raise RuntimeError('請在台灣交易日 14:00 後執行。')
    if git('branch','--show-current')!='main' or git('status','--porcelain','--untracked-files=no'):
        raise RuntimeError('非 main 或存在未提交修改，停止。')
    git('pull','--ff-only','origin','main')
    check()
    head=git('rev-parse','HEAD')
    last=json.loads((ROOT/'v3_report.json').read_text(encoding='utf8'))['date']
    if last>=str(start.date()):
        print('今天已更新，不重複掃描或上傳。');return
    with tempfile.TemporaryDirectory(prefix='beerthon-dual-') as tmp:
        work=Path(tmp)
        for name in V2+['app2.py','local_scanner.py']:
            shutil.copyfile(ROOT/name,work/name)
        subprocess.run([sys.executable,'-B','local_scanner.py'],cwd=work,check=True)
        for f in V2:
            data=json.loads((work/f).read_text(encoding='utf-8-sig'))
            if not data:raise ValueError('空資料 '+f)
            if f==V2[0]:
                stamp=dt.datetime.strptime(data['analysis_time'],'%Y-%m-%d %H:%M:%S')
                if stamp.date()!=start.date() or stamp<start-dt.timedelta(seconds=1) or len(data['strategies'])<2 or not all(data['strategies'].values()):
                    raise ValueError('本次 V2 掃描不完整。')
        check()
        if git('rev-parse','HEAD')!=head:raise RuntimeError('掃描時版本改變')
        build(work,work/FILES[-1])
        for name in FILES:
            shutil.copyfile(work/name,ROOT/name)
    git('add','--',*FILES)
    git('commit','--only','-m','Update V2 comparison and V3 signals','--',*FILES)
    git('push','origin','HEAD:refs/heads/main')
    print('V2 + V3 GitHub 更新完成',stamp)
    from v3_line import after_upload
    after_upload()
if __name__=='__main__':main()

