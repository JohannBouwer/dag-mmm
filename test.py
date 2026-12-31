import warnings;warnings.filterwarnings("ignore")
import numpy as np,pandas as pd
from export import *
S="sales"
part={"meta":"channel","tv":"channel","brand":"mediator","season":"control",S:"sales"}
E1=[("meta","brand"),("brand",S),("meta",S),("tv",S),("season",S),("season","meta")]
E2=[e for e in E1 if e!=("meta",S)]
for nm,n,e in (("channel->channel",{**part,"brand":"channel"},E1),("no sales arrow",part,[x for x in E1 if x!=("brand",S)]),("mediator->channel",part,E1+[("brand","tv")]),("loop",part,E1+[("brand","meta")])): print(nm,"=>",check(n,e))
def data(direct,seed=3,n=130):
    r=np.random.default_rng(seed);t=np.arange(n);s=np.sin(2*np.pi*t/52);df=pd.DataFrame({"date":pd.date_range("2024-01-01",periods=n,freq="W-MON"),"meta":np.clip(r.gamma(8,5,n)*(1+.3*s),1,None),"tv":r.gamma(8,6,n),"season":s})
    m=df.meta/df.meta.max();df["brand"]=1000*(.3+.8*m+r.normal(0,.05,n));df[S]=200+direct*np.tanh(1.5*m)+.09*df.brand+50*np.tanh(1.5*df.tv/df.tv.max())+15*s+r.normal(0,5,n);return df,direct*np.tanh(1.5*m).mean(),(72*m).mean()
for nm,e,d in (("partial",E1,60.),("full mediation",E2,0.)):
    df,td,tm=data(d);code=export(part,e);ns={"df":df}
    if nm=="full mediation": print(code)
    exec(code,ns);m=ns["mmm"];m.fit(df.drop(columns=[S,"brand"]),df[S],draws=500,tune=1000,chains=2,cores=2,target_accept=.95,random_seed=1,progressbar=False)
    p=m.incrementality.decompose_incremental_contribution(frequency="all_time").mean(["chain","draw"])/len(df)
    print(nm,"meta direct %.1f (true %.1f) via brand %.1f (true %.1f)"%(float(p["direct"].sel(channel="meta").squeeze()),td,float(p["mediated"].sel(channel="meta").squeeze()),tm),"controls",m.control_columns,"div",int(m.idata["sample_stats"]["diverging"].sum()),flush=True)
