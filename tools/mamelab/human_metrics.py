# Copied unchanged from ~/robotron_box/video_study/scripts/metrics.py (Dec 2026 video study) so the lab computes the opening measures with the human study's definitions.
"""Opening metrics, same definitions as analysis_dec07/grunt/{swarm_open,features}.py, on bot-format segment dicts:
d: t[N], player[N,2] (nan if blind), grunts[N]->(n,2), hulks, fam, mv[N] (int8 0..8), fire[N], optional lives[N]"""
import numpy as np, math
W,H=665.0,492.0
DX={1:(0,-1),2:(1,-1),3:(1,0),4:(1,1),5:(0,1),6:(-1,1),7:(-1,0),8:(-1,-1)}
def ang(dx,dy): return math.degrees(math.atan2(dy,dx))%360
def adiff(a,b): d=abs(a-b)%360; return min(d,360-d)
def octant(a): return int(a//45)%8
def dwall(p): x,y=p; return max(0.0,min(x,W-x,y,H-y))
def wallclass(p):
    x,y=p; cx=min(x,W-x); cy=min(y,H-y)
    if cx<=80 and cy<=80: return 'corner'
    if min(x,W-x,y,H-y)<=50: return 'wall'
    return 'centre'
def derive_mv(P,thr=2.0):
    """octant (1..8, 0 still) from centred 2-tick displacement; nan -> 0"""
    n=len(P); mv=np.zeros(n,np.int8)
    for i in range(n):
        a=P[max(i-1,0)]; b=P[min(i+1,n-1)]
        if np.isnan(a[0]) or np.isnan(b[0]): continue
        dx,dy=b-a; span=min(i+1,n-1)-max(i-1,0)
        if span==0: continue
        if math.hypot(dx,dy)/span<thr: continue
        if math.hypot(dx,dy)/span>40: continue
        th=math.degrees(math.atan2(dx,-dy))%360   # 0=N, clockwise (y down): N=(0,-1)
        mv[i]=int(((th+22.5)//45)%8)+1
    return mv
def open_index(d,start=0):
    P=d['player']; ng=np.array([len(g) for g in d['grunts']]); n=len(ng)
    for i in range(start,n-3):
        if np.isnan(P[i:i+3,0]).any(): continue
        if np.hypot(*(P[i]-np.array([332.5,246.0])))>70: continue   # new-wave spawn point (bot openings are all within 3 px of it)
        if ng[i]>=0.9*ng[i:i+26].max() and ng[i]>=3: return i
    return None
def sig(d,mv,i0,iend,h):
    T=d['t']; P=d['player']
    idx=[i for i in range(i0,iend) if T[i]-T[i0]<=h]
    if len(idx)<8: return None
    dur=T[idx[-1]]-T[i0]
    if dur<1.0: return None
    nz=[int(mv[i]) for i in idx if mv[i]!=0]
    chg=sum(1 for a,b in zip(nz,nz[1:]) if a!=b)
    rev=sum(1 for a,b in zip(nz,nz[1:]) if min((a-b)%8,(b-a)%8)>=3)
    vis=[i for i in idx if not np.isnan(P[i,0])]
    pts=P[vis]; step=np.hypot(*np.diff(pts,axis=0).T); step=np.where(step>40,0,step)
    path=step.sum(); net=np.hypot(*(pts[-1]-pts[0]))
    runs=[];c=1
    for a,b in zip(nz,nz[1:]):
        if a==b: c+=1
        else: runs.append(c);c=1
    if nz: runs.append(c)
    return dict(rev_s=rev/dur,chg_s=chg/dur,run=np.mean(runs) if runs else np.nan,net=net,path=path,eff=net/max(path,1),still=float(np.mean(step<2.0)),dur=dur,full=dur>=h-0.1)
def first_heading(mv,i0,iend,minrun=3):
    run=0; prev=0
    for i in range(i0,iend):
        m=int(mv[i])
        if m!=0 and m==prev: run+=1
        elif m!=0: run=1
        else: run=0
        prev=m
        if run>=minrun: return m,i
    return None,None
def gap_dir(p,G,R=250):
    if len(G)==0: return None
    dx=G[:,0]-p[0]; dy=G[:,1]-p[1]; dist=np.hypot(dx,dy); angs=np.degrees(np.arctan2(dy,dx))%360
    m=dist<=R
    if m.sum()>=2:
        a=np.sort(angs[m]); gaps=np.diff(np.concatenate([a,[a[0]+360]])); i=int(np.argmax(gaps)); return float((a[i]+gaps[i]/2)%360),float(gaps[i])
    return None
def sector_gap(p,G,ns=8):
    """direction of lowest grunt density: 8 sectors (45 deg) around the player over all grunts; return centre angle of emptiest sector (ties -> farthest mean)"""
    if len(G)==0: return None
    dx=G[:,0]-p[0]; dy=G[:,1]-p[1]; angs=np.degrees(np.arctan2(dy,dx))%360
    cnt=np.bincount(((angs+22.5)//45).astype(int)%8,minlength=8)
    # sector k centred at 45k deg (E=0, S=90 since y down)
    best=np.flatnonzero(cnt==cnt.min())
    # tie-break: sector whose nearest grunt is farthest
    def nearest(k):
        m=(((angs+22.5)//45).astype(int)%8)==k
        return np.hypot(dx[m],dy[m]).min() if m.any() else 1e9
    k=max(best,key=nearest); return 45.0*k
def compute(d,i0,mv,iend):
    T=d['t']; P=d['player']; out={}
    ng=np.array([len(g) for g in d['grunts']]); t0=T[i0]
    out['sig3']=sig(d,mv,i0,iend,3.0); out['sig10']=sig(d,mv,i0,iend,10.0)
    idx=[i for i in range(i0,iend) if T[i]-t0<=10.0]
    out['dur']=T[idx[-1]]-t0 if idx else 0
    p0=P[i0]
    # stay within 80 px of start
    stay=None
    for i in idx:
        if np.isnan(P[i,0]): continue
        if np.hypot(*(P[i]-p0))>80: stay=T[i]-t0; break
    out['stay80']=stay if stay is not None else (T[idx[-1]]-t0 if idx else 0); out['stay80_cens']=stay is None
    # positions at 2,5,10 s
    for h in (2,5,10):
        ii=[i for i in idx if T[i]-t0>=h and not np.isnan(P[i,0])]
        if ii and T[idx[-1]]-t0>=h-0.06: out[f'pos{h}']=(wallclass(P[ii[0]]),dwall(P[ii[0]]),float(P[ii[0]][0]),float(P[ii[0]][1]))
        else: out[f'pos{h}']=None
    # heading vs gap
    hd,hi=first_heading(mv,i0,iend)
    out['head']=hd
    if hd is not None:
        ha=ang(*DX[hd]); G=d['grunts'][i0]; ph=P[i0]
        sg=sector_gap(ph,G); out['head_sector_diff']=adiff(ha,sg) if sg is not None else np.nan
        gg=gap_dir(ph,G); out['head_gap_diff']=adiff(ha,gg[0]) if gg else np.nan
        out['head_ortho']=hd in (1,3,5,7)
        # heading relative to centroid direction (toward = 0, away = 180)
        c=G.mean(axis=0) if len(G) else None
        out['head_vs_centroid']=adiff(ha,ang(*(c-ph))) if c is not None else np.nan
        out['first_head_t']=T[hi]-t0
    # move-type fractions
    nzi=[i for i in idx if mv[i]!=0]
    out['frac_ortho']=float(np.mean([mv[i] in (1,3,5,7) for i in nzi])) if nzi else np.nan
    alongw=0
    for i in idx:
        if mv[i]==0 or np.isnan(P[i,0]): continue
        x,y=P[i]; dl=min(x,W-x,y,H-y)
        if dl>50: continue
        dists={'L':x,'R':W-x,'T':y,'B':H-y}; w=min(dists,key=dists.get)
        if (w in 'LR' and mv[i] in (1,5)) or (w in 'TB' and mv[i] in (3,7)): alongw+=1
    out['frac_along_wall']=alongw/max(len(idx),1)
    out['frac_wall_zone']=float(np.mean([dwall(P[i])<=50 for i in idx if not np.isnan(P[i,0])])) if idx else np.nan
    # circling: signed angular travel around grunt centroid between 5 s and end of window
    ang_list=[]
    for i in idx:
        if T[i]-t0<5 or np.isnan(P[i,0]) or len(d['grunts'][i])<3: continue
        c=d['grunts'][i].mean(axis=0); ang_list.append(math.atan2(P[i,1]-c[1],P[i,0]-c[0]))
    if len(ang_list)>=5 and (T[idx[-1]]-t0)>=8:
        u=np.unwrap(ang_list); out['circ_deg']=float(np.degrees(u[-1]-u[0])); out['circ_path_deg']=float(np.degrees(np.abs(np.diff(u)).sum()))
    else: out['circ_deg']=None; out['circ_path_deg']=None
    # grunts remaining and distances vs time
    for h in (0,1,2,3,5,10):
        ii=[i for i in idx if abs(T[i]-t0-h)<=0.15]
        if not ii or (h>0 and T[idx[-1]]-t0<h-0.06): out[f'ng{h}']=None; out[f'dn{h}']=None; out[f'dc{h}']=None; continue
        out[f'ng{h}']=float(np.median([ng[i] for i in ii]))
        dn=[];dc=[]
        for i in ii:
            if np.isnan(P[i,0]) or len(d['grunts'][i])==0: continue
            G=d['grunts'][i]; dist=np.hypot(*(G-P[i]).T); dn.append(dist.min()); dc.append(np.hypot(*(G.mean(axis=0)-P[i])))
        out[f'dn{h}']=float(np.median(dn)) if dn else None; out[f'dc{h}']=float(np.median(dc)) if dc else None
    if out['ng0'] is not None and out['ng10'] is not None: out['kills_s']=(out['ng0']-out['ng10'])/10
    else:
        # slope over available window (>=3 s)
        ii=[i for i in idx]; 
        if len(ii)>=1 and T[ii[-1]]-t0>=3:
            x=np.array([T[i]-t0 for i in ii]); y=np.array([ng[i] for i in ii],float); out['kills_s']=-np.polyfit(x,y,1)[0]
        else: out['kills_s']=None
    return out
