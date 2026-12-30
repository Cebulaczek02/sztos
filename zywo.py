# Sprawdzenie paska szans na żywo na dawnych meczach (z folderu github):
#   python3 -I zywo.py ../index.html nba nfl nhl pilka
# Bierze funkcję szZyw prosto z aplikacji i liczy: ile typów weszło, gdy pasek pokazywał np. 65 na 100. „65→64(1200)” znaczy: średnio 65, weszło 64, 1200 przypadków.
# Dane: ../zywo (wyniki po kwartach i tercjach, przebieg 420 meczów NBA i 420 NHL), ../nhl/mecze.json, ../kursy/fd (piłka, wynik do przerwy).
# Nie pobiera niczego z sieci. ESPN blokuje na kilka minut po masowym pobieraniu, a z tego samego adresu korzysta telefon właściciela.
import os,tempfile
import json,re,subprocess,math,statistics as st,csv,glob,sys
T=os.path.dirname(os.path.abspath(__file__));R=os.path.join(os.path.dirname(T),'');D=R+'zywo/';APP=sys.argv[1]
JSC='/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc'
s=open(APP,encoding='utf-8').read()
hit=re.search(r'function hitF\(l,f\)\{.*?\n  return null\}',s,re.S)[0]
base="const num=s=>+String(s).replace(',','.');const voidL=()=>false;const M=[];const lvE=x=>x.lv;\n"+hit+'\n'+re.search(r'/\*SZN\*/.*?/\*SZNEND\*/',s,re.S)[0]
def jsrun(C):
    js=base+'const C='+json.dumps(C,ensure_ascii=False)+""";
const B={},T={};let zle=0;
for(const [grupa,t,x,p0,v,y] of C){const p=szZyw(t,x,p0,v);if(p===null){zle++;continue}const k=Math.min(9,Math.floor(p*10)),b=(B[grupa]=B[grupa]||[...Array(10)].map(()=>[0,0,0])),z=(T[grupa]=T[grupa]||[0,0,0,0,0]);b[k][0]++;b[k][1]+=p;b[k][2]+=y;z[0]++;z[1]+=(p-y)**2;z[2]+=(p0-y)**2;z[3]+=p;z[4]+=y}
print(JSON.stringify({B,T,zle}))"""
    f=os.path.join(tempfile.mkdtemp(),'t.js');open(f,'w',encoding='utf-8').write(js);r=subprocess.run([JSC,f],capture_output=True,text=True,timeout=900)
    if not r.stdout.strip(): print(r.stderr[-900:]);sys.exit(1)
    return json.loads(r.stdout.strip().split('\n')[-1])
def pokaz(o):
    print('bez wyniku:',o['zle'])
    for g,z in o['T'].items():
        print('%-34s n=%6d błąd %.4f (bez wyniku na żywo %.4f) śr. szansa %.3f weszło %.3f'%(g,z[0],z[1]/z[0],z[2]/z[0],z[3]/z[0],z[4]/z[0]));print('      ',' '.join('%.0f→%.0f(%d)'%(100*b[1]/b[0],100*b[2]/b[0],b[0]) if b[0] else '-' for b in o['B'][g]))
N=lambda x:.5*(1+math.erf(x/math.sqrt(2)));pl=lambda x:('%.1f'%x).replace('.',',')
C=[]
dm=lambda o:(100/(o+100) if o>0 else -o/(-o+100))
if 'nba' in sys.argv:
    O={g[0]:g for g in json.load(open(D+'nba_odds.json'))};K=json.load(open(D+'kw_nba.json'));P=json.load(open(D+'pbp_nba.json'))
    def nogi(T0,D0):
        X=[];x={'h':'Gosp','a':'Gość','lv':'basketball/nba','ph':100*N(D0/13.8)}
        for d in(-12,-6,0,6,12):
            L=round(T0)+.5+d;X.append(('Powyżej %s pkt w meczu'%pl(L),x,N((T0-L)/17.9),lambda f,L=L:sum(f)>L));X.append(('Poniżej %s pkt w meczu'%pl(L),x,1-N((T0-L)/17.9),lambda f,L=L:sum(f)<L))
        X.append(('Wygrana Gosp',x,N(D0/13.8),lambda f:f[0]>f[1]));X.append(('Wygrana Gość',x,1-N(D0/13.8),lambda f:f[1]>f[0]))
        for d in(-6,0,6):
            L=round(D0)+.5+d
            if L>0: X.append(('Gosp wygra różnicą ponad %s pkt'%pl(L),x,N((D0-L)/13.8),lambda f,L=L:f[0]-f[1]>L));X.append(('Gość przegra najwyżej %d pkt albo wygra'%int(L),x,1-N((D0-L)/13.8),lambda f,L=L:f[0]-f[1]<L))
        return X
    for i,k in K.items():
        g=O.get(i)
        if not g or len(k[0])<4: continue
        ou=[o['ou'] for o in g[8] if o.get('ou')];sp=[o['sp'] for o in g[8] if o.get('sp') is not None]
        if not ou or not sp: continue
        T0=st.median(ou);D0=-st.median(sp)
        for t,x,p,f in nogi(T0,D0):
            y=int(f(k[2]));w='suma' if 'pkt w meczu' in t else 'zwycięzca/handicap'
            for q in(1,2,3): C.append(('NBA po %d kw. %s'%(q,w),t,x,p,{'st':'in','P':q+1,'c':720,'f':{'s':[sum(k[0][:q]),sum(k[1][:q])]}},y))
            if i in P:
                for rem in(420,300,180,120,60,30,10):
                    c=[0,0]
                    for q,tt,h,a in P[i]:
                        r=(4-q)*720+tt if q<=4 else -1
                        if r<rem: break
                        c=[h,a]
                    C.append(('NBA ost. %s min %s'%('7-3' if rem>=180 else '2-0',w),t,x,p,{'st':'in','P':4,'c':rem,'f':{'s':c}},y))
if 'nfl' in sys.argv:
    for d,h,a,sp,tl,H,A,fin in json.load(open(D+'kw_nfl.json')):
        if len(H)<4 or len(A)<4: continue
        x={'h':'Gosp','a':'Gość','lv':'football/nfl','ph':100*N(sp/12.6)};X=[]
        for e in(-7,0,7):
            L=round(tl)+.5+e;X.append(('Powyżej %s pkt w meczu'%pl(L),N((tl-L)/12.9),sum(fin)>L));X.append(('Poniżej %s pkt w meczu'%pl(L),1-N((tl-L)/12.9),sum(fin)<L))
        if fin[0]!=fin[1]: X.append(('Wygrana Gosp',N(sp/12.6),fin[0]>fin[1]));X.append(('Wygrana Gość',1-N(sp/12.6),fin[1]>fin[0]))
        for t,p,y in X:
            for q in(1,2,3): C.append(('NFL po %d kw. %s'%(q,'suma' if 'pkt' in t else 'zwycięzca'),t,x,p,{'st':'in','P':q+1,'c':900,'f':{'s':[sum(H[:q]),sum(A[:q])]}},int(y)))
if 'nhl' in sys.argv:
    Q=json.load(open(D+'kw_nhl.json'));P=json.load(open(D+'pbp_nhl.json'));G=[g for g in json.load(open(R+'nhl/mecze.json')) if g[0] in Q]
    linia=lambda g:st.median([o[3] for o in g[11] if o[3]]) if any(o[3] for o in g[11]) else None
    F={}
    for g in G:
        L=linia(g)
        if L: F.setdefault(5.5 if L<=5.75 else 6 if L<6.4 else 6.5,[]).append(sum(Q[g[0]][2]))
    PO={(k,z):sum(n>z for n in v)/len(v) for k,v in F.items() for z in(4.5,5.5,6.5,7.5)};print({k:len(v) for k,v in F.items()},{k:round(v,3) for k,v in PO.items()})
    for g in G:
        k=Q[g[0]];L=linia(g);ml=[(dm(o[1]),dm(o[2])) for o in g[11] if o[1] and o[2] and abs(o[1])>=100 and abs(o[2])>=100]
        if len(k[0])<3 or not ml or not L: continue
        ph=st.median([a/(a+b) for a,b in ml]);lin=5.5 if L<=5.75 else 6 if L<6.4 else 6.5;f=k[2];x={'h':g[3],'a':g[4],'lv':'hockey/nhl'}
        X=[('Wygrana %s (z dogrywką)'%g[3],ph,f[0]>f[1]),('Wygrana %s (z dogrywką)'%g[4],1-ph,f[1]>f[0])]
        for z in(4.5,5.5,6.5,7.5): X+=[('Powyżej %s gola'%pl(z),PO[(lin,z)],sum(f)>z),('Poniżej %s gola'%pl(z),1-PO[(lin,z)],sum(f)<z)]
        for t,p,y in X:
            w='suma goli' if 'gola' in t else 'zwycięzca'
            for q in(1,2): C.append(('NHL po %d terc. %s'%(q,w),t,x,p,{'st':'in','P':q+1,'c':1200,'f':{'s':[sum(k[0][:q]),sum(k[1][:q])]}},int(y)))
            if g[0] in P:
                p_=P[g[0]];asc=p_[1][1]>p_[0][1]
                for rem in(600,300,180,120,60):
                    c=[0,0]
                    for q,tt,h,a in p_:
                        r=(3-q)*1200+(1200-tt if asc else tt) if q<=3 else -1
                        if r<rem: break
                        c=[h,a]
                    C.append(('NHL ost. 10-1 min %s'%w,t,x,p,{'st':'in','P':3,'c':rem,'f':{'s':c}},int(y)))
if 'pilka' in sys.argv:
    from functools import lru_cache
    pois=lambda l,n:math.exp(-l)*l**n/math.factorial(n)
    def siatka(l,m): return [[pois(l,i)*pois(m,j) for j in range(10)] for i in range(10)]
    @lru_cache(None)
    def dop(d,o):  # suma goli z kursu na powyżej 2,5, podział z różnicy szans
        a,b=.5,7
        for _ in range(40):
            T=(a+b)/2;a,b=(T,b) if 1-math.exp(-T)*(1+T+T*T/2)<o else (a,T)
        T=(a+b)/2;a,b=.05,.95
        for _ in range(40):
            u=(a+b)/2;G=siatka(T*u,T*(1-u));r=sum(G[i][j]*((i>j)-(i<j)) for i in range(10) for j in range(10));a,b=(u,b) if r<d else (a,u)
        return T*a,T*(1-a)
    n=0
    for fn in sorted(glob.glob(R+'kursy/fd/mmz4281_*.csv')):
        for r in csv.DictReader(open(fn,encoding='utf-8-sig',errors='replace')):
            try: H=[int(r['HTHG']),int(r['HTAG'])];F=[int(r['FTHG']),int(r['FTAG'])];o=[float(r.get('AvgC'+k) or r['Avg'+k]) for k in 'HDA'];u=[float(r.get('AvgC'+k) or r['Avg'+k]) for k in('>2.5','<2.5')]
            except Exception: continue
            s_=sum(1/z for z in o);p=[1/z/s_ for z in o];ov=(1/u[0])/(1/u[0]+1/u[1]);l,m=dop(round(p[0]-p[2],2),round(ov,2));S=siatka(l,m)
            x={'h':'Gosp','a':'Gość','d':'d%d'%n,'lv':'soccer/x','ph':100*p[0],'pd':100*p[1],'pa':100*p[2],'lic':{'g':[0,100*ov]}};n+=1
            su=lambda f:sum(S[i][j] for i in range(10) for j in range(10) if f(i,j))
            X=[('Wygrana Gosp',p[0],lambda a,b:a>b),('Wygrana Gość',p[2],lambda a,b:b>a),('Gosp nie przegra (1X)',p[0]+p[1],lambda a,b:a>=b),('Gość nie przegra (X2)',p[1]+p[2],lambda a,b:b>=a),('Ktoś wygra (12)',p[0]+p[2],lambda a,b:a!=b)]
            for z in(1.5,2.5,3.5,4.5): q=ov if z==2.5 else su(lambda i,j:i+j>z);X+=[('Powyżej %s gola'%pl(z),q,lambda a,b,z=z:a+b>z),('Poniżej %s gola'%pl(z),1-q,lambda a,b,z=z:a+b<z)]
            X+=[('Obie drużyny strzelą',su(lambda i,j:i>0 and j>0),lambda a,b:a>0 and b>0),('Gosp strzeli gola',su(lambda i,j:i>0),lambda a,b:a>0),('Gość strzeli gola',su(lambda i,j:j>0),lambda a,b:b>0),('Gość strzeli najwyżej 1 gola',su(lambda i,j:j<2),lambda a,b:b<2),('Gosp strzeli 2+ gole',su(lambda i,j:i>1),lambda a,b:a>1)]
            for t,q,f in X:
                w='wynik' if re.search('Wygrana|przegra|wygra',t) else 'gole'
                C.append(('PIŁKA w przerwie: '+w,t,x,q,{'st':'in','P':1,'ht':True,'min':45,'f':{'s':H}},int(f(*F))))
    print('mecze piłki',n)
pokaz(jsrun(C))
