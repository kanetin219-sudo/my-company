import zipfile,re,datetime as dt,sys,json,collections
import xml.etree.ElementTree as ET
A='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
def load(f,want):
    z=zipfile.ZipFile(f); nm=z.namelist()
    ss=[''.join(t.text or '' for t in s.iter(A+'t')) for s in ET.fromstring(z.read('xl/sharedStrings.xml')).findall(A+'si')] if 'xl/sharedStrings.xml' in nm else []
    rel={r.get('Id'):r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    for s in ET.fromstring(z.read('xl/workbook.xml')).find(A+'sheets'):
        if s.get('name').strip()!=want: continue
        t=rel[s.get(R)].lstrip('/'); t=t if t.startswith('xl/') else 'xl/'+t
        rows=[]
        for row in ET.fromstring(z.read(t)).iter(A+'row'):
            c={}
            for x in row:
                v=x.find(A+'v'); k=re.sub(r'\d','',x.get('r'))
                if x.get('t')=='inlineStr': c[k]=''.join(q.text or '' for q in x.iter(A+'t'))
                elif v is not None and v.text is not None: c[k]=ss[int(v.text)] if x.get('t')=='s' else v.text
            rows.append(c)
        return rows
    raise KeyError('シートが無い: '+want)
def day(v):
    if v is None: return None
    m=re.match(r'\s*(\d{4})[/-](\d{1,2})[/-](\d{1,2})',str(v))
    if m: return dt.date(*map(int,m.groups()))
    try: n=int(float(v))
    except ValueError: return None
    return dt.date(1899,12,30)+dt.timedelta(n) if 40000<n<60000 else None
def num(v):
    try: return float(str(v).replace(',','').replace('¥',''))
    except (ValueError,TypeError): return None
yen=lambda n:'取れんかった' if n is None else f'{int(round(n)):,}円'
ct=lambda n,u:'取れんかった' if n is None else f'{int(round(n)):,}{u}'
V=json.load(open(sys.argv[1],encoding='utf-8')); D=dt.date.fromisoformat(V['D']); M=D.replace(day=1)
F=V['files']; md=lambda t:f'{t.month}/{t.day}'; mon=lambda t:bool(t) and M<=t<=D
def safe(fn,name):
    try: return fn()
    except Exception as e: return [(name,'取れんかった','',type(e).__name__)]
def sum_cols(rows,dc,cols):
    d=collections.defaultdict(lambda:{c:None for c in cols})
    for r in rows:
        t=day(r.get(dc))
        if not t: continue
        for c in cols:
            n=num(r.get(c))
            if n is not None: d[t][c]=(d[t][c] or 0)+n
    return d
def msum(d,c): return sum(v[c] or 0 for t,v in d.items() if mon(t))
def elme(k):
    e=V[k]['elme']; r=next(x for x in e if x[0]==V['D']); m=[x for x in e if M.isoformat()<=x[0]<=V['D']]
    return [('LINE登録',ct(r[1],'人'),ct(sum(x[1] for x in m),'人'),''),('ブロック',ct(r[2],'人'),ct(sum(x[2] for x in m),'人'),'')]
def ad(k): return [('広告費',yen(V[k]['ad']),yen(V[k]['ad_m']),'')]
def soudan(k,qa):
    rows=load(F[k+'_form'],'管理用')[1:]; a=[day(r.get(qa)) for r in rows]
    def cnt(f):
        c=collections.Counter((r.get('N') or '').strip() for r in rows if day(r.get('M')) and f(day(r['M'])))
        o=sum(v for n,v in c.items() if n[:1]=='\u2b55'); x=sum(v for n,v in c.items() if n[:1]=='\u274c'); return o,x,sum(c.values())-o-x
    p=cnt(lambda t:t==D); m=cnt(mon); q=[ct(x,'件') for x in p] if sum(p) else ['記入なし']*3
    return [('電話相談の申込',ct(a.count(D),'件'),ct(sum(map(mon,a)),'件'),'')]+[(n,q[i],ct(m[i],'件'),'') for i,n in enumerate(('成約','未成約','保留・キャンセル他'))]
def uri(k):
    d=sum_cols(load(F[k+'_sheet'],'入力用(売上)'),'C',['G']); n=d[D]['G'] if D in d else None
    return [('売上','記入なし' if n is None else yen(n),yen(msum(d,'G')),'')]
def funnel(k,labels):
    d=sum_cols(load(F[k+'_sheet'],'入力用'),'C',list(labels)); t=max(t for t,v in d.items() if t<=D and any(v.values()))
    return [(n,ct(d[t][c] or 0,u),ct(msum(d,c),u),'' if t==D else md(t)+'分') for c,(n,u) in labels.items()]
def ryunyu(k,qa):
    c=collections.Counter(); p=collections.Counter()
    for r in load(F[k+'_form'],'管理用')[1:]:
        t=day(r.get(qa))
        if not mon(t): continue
        q=str(r.get('Q') or '').strip() or '流入元の記入なし'; c[q]+=1; p[q]+=t==D
    return [('電話相談の流入元','','','')]+[('・'+n,ct(p[n],'件'),ct(v,'件'),'') for n,v in sorted(c.items(),key=lambda z:(z[0]=='流入元の記入なし',-z[1]))]
def mendan(k):
    rows=load(F[k+'_sheet'],'入力用'); c=collections.Counter(); p=collections.Counter(); t0=max(t for t in (day(r.get('C')) for r in rows if any(num(r.get(x)) for x in 'FGH')) if t and t<=D)
    for r in rows:
        t=day(r.get('C')); n=num(r.get('H'))
        if n and mon(t): q=str(r.get('E') or '').strip() or '広告名なし'; c[q]+=n; p[q]+=n if t==t0 else 0
    w='' if t0==D else md(t0)+'分'
    return [('個別面談の広告','','',w)]+[('・'+n,ct(p[n],'件'),ct(v,'件'),'') for n,v in c.most_common()] if c else [('個別面談の広告','',ct(0,'件'),w)]
def kouza(k,qa): return safe(lambda:uri(k),'売上')+safe(lambda:soudan(k,qa),'電話相談')+safe(lambda:ryunyu(k,qa),'電話相談の流入元')+safe(lambda:elme(k),'LINE登録')+safe(lambda:ad(k),'広告費')+safe(lambda:funnel(k,{'G':('動画視聴','件'),'H':('DF閲覧','件')}),'動画視聴')
def mugi():
    d=sum_cols(load(F['mugi'],'日別'),'A',['G','J']); return [(n,ct(d[D][c] or 0,'人') if D in d else '記入なし',ct(msum(d,c),'人'),'') for c,n in (('G','LINE登録'),('J','サブスク入会'))]
def maki():
    L={'E':'実登録','G':'勉強会予約','J':'成約'}; d=sum_cols(load(F['maki'],'日別入力'),'A',['C']+list(L)); t=max(t for t,v in d.items() if t<=D and v['C'])
    return [(n,ct(d[t][c] or 0,'人'),ct(msum(d,c),'人'),'' if t==D else md(t)+'分') for c,n in L.items()]
def anella():
    a=V['anella']; r=a['row']
    if not r: return [('売上','未入力',yen(a['month_total']),'')]
    return [('売上',yen(r['total_sales']),yen(a['month_total']),''),('うち現金',yen(r['cash_sales']),yen(a['month_cash']),''),('レジ金',yen(r['register_amount']),'差異 '+yen(r['register_diff']),''),('金庫',yen(r['safe_amount']),'差異 '+yen(r['safe_diff']),'')]
def nowbie():
    r=V['riyo']; r=json.loads(r) if isinstance(r,str) else r; k=D.isoformat(); q=k[:7]; n=r['months'][q]
    y=dt.datetime.strptime(r['yonda'],'%Y-%m-%d %H:%M'); w=f'{md(y)} {y.hour}:{y.minute:02d}時点'; d=r.get('days',{}).get(k); c=r.get('ninzu',{}).get(q)
    return [('就労の利用者','－' if d is None else ct(d,'人'),f'のべ{int(n)}日',w),('今月来た人','','－' if c is None else ct(c,'名'),w)]
def riyo():
    try: return nowbie()
    except Exception as e: print('ノウビーの数が使えず通所率の表で出す:',type(e).__name__)
    rows=load(F['tsusho'],'ダッシュボード'); w=next(str(v) for x in rows for v in x.values() if '時点' in str(v))
    i=next(i for i,x in enumerate(rows) if '今月の延べ利用日数' in str(x.get('B',''))); g=rows[i+1]; n=lambda v:re.match(r'\d+',str(v)).group()
    return [('就労の利用者','－',f"のべ{n(g['B'])}日",w),('今月来た人','',n(g['D'])+'名',w)]
YT={}
def youtube():
    import urllib.request
    h=urllib.request.urlopen(urllib.request.Request('https://www.youtube.com/channel/UCgNMUlueKrGNO7250f5e3IA/about?hl=ja&gl=JP',headers={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/140 Safari/537.36','Accept-Language':'ja'}),timeout=30).read().decode()
    v=int(re.search(r'"viewCountText":"([\d,]+)',h).group(1).replace(',','')); a=re.search(r'登録者数 ([\d.,]+)(万?)人',h); s=round(float(a.group(1).replace(',',''))*(10000 if a.group(2) else 1))
    try: p=V.get('yt') or {}; p=json.loads(p) if isinstance(p,str) else p
    except ValueError: p={}
    t=(D+dt.timedelta(1)).isoformat(); b=max((k for k in p if k<t),default=None)
    YT.update({k:p[k] for k in sorted(p)[-40:]}); YT[t]=[v,s]; w='' if b in(None,D.isoformat()) else md(dt.date.fromisoformat(b))+'朝から'
    f=lambda i,n,u:'－' if b is None else f'{n-p[b][i]:+,}{u}'
    return [('再生数',f(0,v,'回'),f'{v:,}回',w),('登録者',f(1,s,'人'),f'{s:,}人',w)]
import glob,os
ADS=os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])),'ads')
def adrows(k,p):
    out={}
    for fn in sorted(glob.glob(f'{ADS}/{k}_{p}*.txt')):
        t=open(fn,encoding='utf-8').read()
        try:
            e=json.loads(t); e=e['ad_entities'] if isinstance(e,dict) else e
        except Exception:
            m=re.search(r'"ad_entities"\s*:\s*("(?:[^"\\]|\\.)*"|\[.*\])',t,re.S); e=json.loads(m.group(1))
        if isinstance(e,str): e=json.loads(e)
        for a in e:
            g=lambda x:x.get('value') if isinstance(x,dict) else x
            r=a.get('results') or {}; rv=(r.get('values') or [{}])[0].get('value') if isinstance(r,dict) else None
            out[a['id']]=dict(name=str(a.get('name','')).strip(),s=num(g(a.get('amount_spent'))) or 0,r=num(rv) or 0,pv=num(g(a.get('omni_purchase_values'))) or 0,rg=num(g(a.get('omni_complete_registration'))) or 0,cp=str(a.get('campaign_name') or ''),st=str(a.get('effective_status') or ''))
    return out
def ever(p):
    # kaimonの広告費はPintooキャンペーンを除く（2027-01-01 本人指定）。ファイルが無い・キャンペーン名が無い時は None
    if not glob.glob(f'{ADS}/kaimon_{p}*.txt'): return None
    try: e=adrows('kaimon',p)
    except Exception: return None
    if any(not x['cp'] for x in e.values()): return None
    return [x for x in e.values() if 'pintoo' not in x['cp'].lower()]
def kaimon_top():
    d,m=ever('d'),ever('m')
    if d is None or m is None:
        return [('広告からの登録',ct(V['kaimon']['reg'],'件'),ct(V['kaimon']['reg_m'],'件'),'Pintoo込み'),('広告費',yen(V['kaimon']['ad']),yen(V['kaimon']['ad_m']),'Pintoo込み')]
    f=lambda e,c:sum(x[c] for x in e)
    return [('広告からの登録',ct(f(d,'rg'),'件'),ct(f(m,'rg'),'件'),''),('広告費',yen(f(d,'s')),yen(f(m,'s')),'')]
def kaimon_sheet():
    out=funnel('kaimon',{'F':('リスト','人'),'G':('動画視聴','件'),'H':('個別面談','件')})
    return [(n,p,m,'集計表'+w[:-1]+'まで' if w.endswith('分') else w) for n,p,m,w in out]
def adlive(k):
    try: e=adrows(k,'live')
    except Exception: return None
    return {x['name'] for x in e.values() if x['st']=='ACTIVE'} or None
def sheet7(k):
    rows=[r for r in load(F[k+'_sheet'],'入力用') if str(r.get('E') or '').strip()]
    b=max(t for t in (day(r.get('C')) for r in rows if num(r.get('D'))) if t and t<=D); a7=b-dt.timedelta(6); a=b.replace(day=1); w={}; act=set(); TS=TR=0.0
    for r in rows:
        t=day(r.get('C'))
        if not t or t>b: continue
        x=str(r['E']).strip(); s_=num(r.get('D')) or 0; q=num(r.get('F')) or 0
        if a7<=t and s_: act.add(x)
        if a<=t:
            e=w.setdefault(x,dict(name=x,s=0.0,r=0.0,pv=0)); e['s']+=s_; e['r']+=q; TS+=s_; TR+=q
    return w,act,a,b,TS,TR
def sheetm(k,w,a,b):
    mo=b.month; rows=load(F[k+'_sheet'],'下半期集計' if mo>=7 else '上半期集計'); hd=rows[1]
    col=next(c for c,v in hd.items() if str(v).strip()==f'{mo}月計'); blk=None; L={}; S={}; T={}; last=None
    dc={c:day(v) for c,v in hd.items() if day(v) and day(v).month==mo and day(v)<=b}
    for r in rows:
        vs=[str(v) for v in r.values()]
        if any(v.startswith('◆') for v in vs): blk=next(v for v in vs if v.startswith('◆')); continue
        x=str(r.get('B') or '').strip(); n=num(r.get(col))
        if blk not in('◆リスト数','◆広告費') or not x: continue
        if x=='合計':
            T[blk]=n or 0
            if blk=='◆広告費': last=max((t for c,t in dc.items() if num(r.get(c))),default=None)
        elif n and '合計' not in x: (L if blk=='◆リスト数' else S)[x]=n
    w2={x:dict(name=x,s=S.get(x,0.0),r=L.get(x,0.0),pv=0) for x in set(L)|set(S)}
    return w2,a,last or b,T.get('◆広告費',0.0),T.get('◆リスト数',0.0)
def ads_all(k,unit,sheet):
    if sheet=='sheet':
        w,actset,a,b,TS,TR=sheet7(k); src='集計表'
        try: w,a,b,TS,TR=sheetm(k,w,a,b)
        except Exception: src='集計表の入力用'
        sd=collections.defaultdict(float); ms=collections.defaultdict(float)
        for r in load(F[k+'_sheet'],'入力用(売上)'):
            n=num(r.get('G'))
            if n and mon(day(r.get('C'))): sd[str(r.get('D') or '').strip()]+=n
        mm=collections.defaultdict(float)
        for r in load(F[k+'_sheet'],'入力用'):
            x=str(r.get('E') or '').strip()
            if not x or not mon(day(r.get('C'))): continue
            n=num(r.get('D')); h=num(r.get('H'))
            if n: ms[x]+=n
            if h: mm[x]+=h
        names={x:x for x in set(w)|set(ms)}
        lv=adlive(k)
        if lv: actset=set(lv)
        em=ever('m') if k=='kaimon' else None
        if em is not None:
            sp=collections.defaultdict(float)
            for x in em: sp[x['name']]+=x['s']
            old=b<M
            if old: w,TS,TR={},0.0,0.0
            if not lv: actset=set(sp)
            for n in actset:
                if n in sp or n in w: w.setdefault(n,dict(name=n,s=0.0,r=0.0,pv=0)); names[n]=n
    else:
        actset=None; mm={}; lv=None; em=None; w=adrows(k,'7d'); m=adrows(k,'m'); a,b=dt.date.fromordinal(D.toordinal()-6),D; src='Meta'
        ms={i:x['s'] for i,x in m.items()}; sd={i:x['pv'] for i,x in m.items()} if sheet=='meta' else None
        al={**m,**w}; cnt=collections.Counter(x['name'] for x in al.values())
        names={i:al[i]['name']+(f'（{sum(1 for j in sorted(al) if j<=i and al[j]["name"]==al[i]["name"])}本目）' if cnt[al[i]['name']]>1 else '') for i in al}
    if not w: raise ValueError('広告ごとの数が無い')
    act={i:x for i,x in w.items() if (i in actset if actset is not None else x['s']>0)}; other=sum(v for i,v in (sd or {}).items() if i not in act)
    nodata=sorted(n for n in (lv or ()) if n not in w)
    mcol=(bool(mm) or em is not None) and k=='kaimon'; other_m=sum(v for i,v in (mm or {}).items() if i not in act) if mcol else 0
    S_=sum(x['s'] for x in act.values()); Q=sum(x['r'] for x in act.values()); A=S_/Q if Q else None
    if actset is not None: Q=TR; A=TS/TR if TR else None
    ro=lambda i:'－' if sd is None or not ms.get(i) else f'{(sd.get(i) or 0)/ms[i]*100:,.0f}%'
    rows=[]
    for i,x in act.items():
        c=x['s']/x['r'] if x['r'] else None
        if em is not None and not x['s'] and not x['r']: t=''
        elif c is not None and A and x['r']>=2 and c<=0.5*A: t='めっちゃいい'
        elif c is not None and A and x['r']>=2 and c<=0.7*A: t='いい'
        elif c is None and (A is None or x['s']>=A): t='0件・見直し'
        elif c is not None and A and c>=1.5*A: t='高い・見直し'
        else: t=''
        rows.append(((0,c) if c is not None else (1,-x['s']),dict(name=names[i],s=f'{(x["s"] if em is None else sp.get(i,0.0)):,.0f}円',r='－' if em is not None and old else f'{int(x["r"])}',c='－' if c is None else f'{c:,.0f}円',t=t,ro=ro(i),m='－' if em is not None and old else f'{int(mm.get(i,0))}件' if mcol else '')))
    tsuki=actset is not None
    win=f'{md(a)}〜{md(b)}・{src}' if em is None else f'広告費は{md(D)}まで・リストは{D.month}月分の記入待ち' if old else f'広告費は{md(D)}まで・リストと単価は{md(b)}まで'
    return dict(win=win,A=A,Q=int(Q),n=len(act),colh='今月の広告費' if tsuki else '7日の広告費',alab=(f'今月全体 1件{A:,.0f}円（止めた広告も入れて{int(Q)}' if tsuki else f'平均 1件{A:,.0f}円（{len(act)}本で{int(Q)}') if A else '',rows=[r for _,r in sorted(rows,key=lambda z:z[0])],other=other,roas=sd is not None,mcol=mcol,other_m=other_m,nodata=nodata,live=bool(lv))
def adsafe(k,unit,sheet):
    try: return ads_all(k,unit,sheet)
    except Exception as e: return dict(err=type(e).__name__)
def adlines(x,unit):
    if 'err' in x: return [f'広告ごとの数：取れんかった（{x["err"]}）']
    L=[f'{"回っちょる広告" if x.get("live") else "広告ごと"}（{x["win"]}）'+('' if x['A'] is None else f' {x["alab"]}{unit}）')]
    L+=[f'・{r["name"]} 広告費{r["s"]} {unit}{r["r"]} 1件{r["c"]}'+(f' 個別面談{r["m"]}' if x.get('mcol') else '')+(f' 今月ROAS{r["ro"]}' if x['roas'] else '')+(f'［{r["t"]}］' if r['t'] else '') for r in x['rows']]
    if x['other']: L.append(f'今の広告以外の売上（止めた広告・公式HPなど） {x["other"]:,.0f}円')
    if x.get('other_m'): L.append(f'今の広告以外からの個別面談 {int(x["other_m"])}件')
    if x.get('nodata'): L.append('集計表にまだ数字が無い広告：'+'・'.join(x['nodata']))
    return L

S=[('着物リメイク','#8c3b4a',kouza('kimono','B')),('うちの子再現','#b8662b',kouza('uchinoko','C')),
('むぎ','#8a6d1f',safe(mugi,'LINE登録')+safe(lambda:ad('mugi')+[('単発の購入',ct(V['mugi']['buy'],'件'),ct(V['mugi']['buy_m'],'件'),'')],'広告費')),
('kaimon','#2f5d8a',safe(kaimon_top,'広告費')+safe(kaimon_sheet,'リスト')),
('まき','#5a4a86',safe(maki,'実登録')+safe(lambda:ad('maki'),'広告費')),('アネラ大分','#2f6f55',safe(anella,'レジ締め')+safe(riyo,'就労の利用者')),('かねちんYouTube','#b3261e',safe(youtube,'再生数'))]
T=f"{md(D)}({'月火水木金土日'[D.weekday()]})"; O=sys.argv[2]
AD={n:(u,adsafe(k,u,sh)) for n,k,u,sh in (('着物リメイク','kimono','リスト','sheet'),('うちの子再現','uchinoko','リスト','sheet'),('kaimon','kaimon','リスト','sheet'),('むぎ','mugi','購入','meta'),('まき','maki','登録',None))}
def draw():
    from PIL import Image,ImageDraw,ImageFont
    def ft(z,w):
        f=ImageFont.truetype(sys.argv[3],z); f.set_variation_by_axes([w]); return f
    a,b,h,s=ft(42,500),ft(44,700),ft(34,600),ft(27,500); X1,X2=690,1045
    n2,g2,nb=ft(30,700),ft(25,600),ft(30,600); tc={'めっちゃいい':'#1f7a3a','いい':'#1f7a3a','高い・見直し':'#b3261e','0件・見直し':'#b3261e','7日は配信なし':'#888'}
    for i,(n,c,rs) in enumerate(S):
        u,x=AD.get(n,(None,None)); top=96+70*len(rs)+14
        H=top+(0 if x is None else 70+(60 if 'err' in x else 48+84*len(x['rows'])+(44 if x['A'] else 0)+(44 if x['other'] else 0)+(44 if x.get('other_m') else 0)+(44 if x.get('nodata') else 0))+10)
        im=Image.new('RGB',(1080,H),'#ffffff'); d=ImageDraw.Draw(im); d.rectangle((0,0,1080,88),fill=c)
        d.text((35,44),n,font=ft(46,800),fill='#fff',anchor='lm'); d.text((X1,46),T,font=h,fill='#fff',anchor='rm'); d.text((X2,46),'これまで全部' if 'YouTube' in n else f'{D.month}月の合計',font=h,fill='#fff',anchor='rm')
        for j,(l,p,m,k) in enumerate(rs):
            y=96+70*j; big=l in('売上','成約','就労の利用者','再生数')
            if j%2: d.rectangle((0,y,1080,y+70),fill='#f3f3f1')
            d.text((35,y+35),l,font=b if big else a,fill='#222',anchor='lm')
            if k: d.text((35+d.textlength(l,font=b if big else a)+14,y+38),k,font=s,fill='#8a4b00',anchor='lm')
            g='#999' if p in('記入なし','－','未入力','取れんかった') else '#111'
            d.text((X1,y+35),p,font=a if g=='#999' else b,fill=g,anchor='rm'); d.text((X2,y+35),m,font=a,fill='#333',anchor='rm')
        if x is not None:
            y=top; d.rectangle((0,y,1080,y+62),fill=c); d.text((35,y+31),'回っちょる広告' if x.get('live') else '広告ごと',font=ft(34,800),fill='#fff',anchor='lm'); d.text((1045,y+31),x.get('win',''),font=s,fill='#fff',anchor='rm'); y+=70
            if 'err' in x: d.text((35,y+28),f'取れんかった（{x["err"]}）',font=a,fill='#999',anchor='lm')
            else:
                mc=x.get('mcol'); cpx=760 if mc else 800
                cols=((400,x['colh']),(540,u),(760,'1件いくら'),(890,'個別面談'),(1045,'今月ROAS' if x['roas'] else '')) if mc else ((420,x['colh']),(570,u),(800,'1件いくら'),(1045,'今月ROAS' if x['roas'] else ''))
                for cx,cl in cols: d.text((cx,y+22),cl,font=g2,fill='#666',anchor='rm')
                y+=48
                for j,r in enumerate(x['rows']):
                    if j%2==0: d.rectangle((0,y,1080,y+84),fill='#f3f3f1')
                    tw=d.textlength(r['t'],font=g2)+30 if r['t'] else 0; t=r['name']
                    while d.textlength(t,font=n2)>1010-tw: t=t[:-2]+'…'
                    d.text((35,y+24),t,font=n2,fill='#222',anchor='lm')
                    if r['t']: d.text((1045,y+24),r['t'],font=g2,fill=tc[r['t']],anchor='rm')
                    vals=(r['s'],r['r'],r['c'],r['m'],r['ro'] if x['roas'] else '') if mc else (r['s'],r['r'],r['c'],r['ro'] if x['roas'] else '')
                    for (cx,_),v in zip(cols,vals):
                        f=ft(32,700) if cx==cpx else nb; col='#999' if v in('－','0%','0件') else tc.get(r['t'],'#111') if cx==cpx and r['t'] else '#2f5d8a' if cx==1045 else '#111'
                        d.text((cx,y+62),v,font=f,fill=col,anchor='rm')
                    y+=84
                if x['A']: d.text((1045,y+22),f'{x["alab"]}{u}）',font=g2,fill='#555',anchor='rm'); y+=44
                if x['other']: d.text((1045,y+22),f'今の広告以外の売上（止めた広告・公式HPなど） {x["other"]:,.0f}円',font=g2,fill='#555',anchor='rm'); y+=44
                if x.get('other_m'): d.text((1045,y+22),f'今の広告以外からの個別面談 {int(x["other_m"])}件',font=g2,fill='#555',anchor='rm'); y+=44
                if x.get('nodata'): d.text((1045,y+22),'集計表にまだ数字が無い広告：'+'・'.join(x['nodata']),font=g2,fill='#555',anchor='rm')
        im.save(f'{O}/{i}.png')
    return len(S)
E={'username':'毎朝の数字','allowed_mentions':{'parse':[]}}
try:
    n=draw(); E.update(content=T+'の数字',embeds=[{'color':int(S[i][1][1:],16),'image':{'url':f'attachment://{i}.png'}} for i in range(n)])
except Exception as e:
    n=0; print('画像にできず文字で送る:',type(e).__name__,e)
    E['content']=T+'の数字\n'+'\n'.join(f'\n■ {a}\n'+'\n'.join(f'{l} {p}／{m}'+(f'（{k}）' if k else '') for l,p,m,k in r)+(''.join('\n'+z for z in adlines(AD[a][1],AD[a][0])) if a in AD else '') for a,_,r in S)
for a,_,r in S: print('■',a); [print('  ',*x) for x in r]
for a,(u,x) in AD.items(): print('■ 広告',a); [print('  ',z) for z in adlines(x,u)]
if YT: print('YT='+json.dumps(YT,separators=(',',':')))
if len(sys.argv)>4:
    import urllib.request
    B='asaBoundary7'; q=lambda h,b:f'--{B}\r\nContent-Disposition: form-data; {h}\r\n\r\n'.encode()+b+b'\r\n'
    data=q('name="payload_json"',json.dumps(E).encode())+b''.join(q(f'name="files[{i}]"; filename="{i}.png"',open(f'{O}/{i}.png','rb').read()) for i in range(n))+f'--{B}--\r\n'.encode()
    r=urllib.request.urlopen(urllib.request.Request(sys.argv[4]+'?wait=true',data,{'Content-Type':'multipart/form-data; boundary='+B,'User-Agent':'asa-report/1.0'})); print('送信',r.status)
