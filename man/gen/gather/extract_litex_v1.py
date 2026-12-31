"""extract_litex_v1.py: takes the boards out of clones of litex-hub/litex-boards, enjoy-digital/litex and m-labs/migen in /tmp/cards -> /tmp/cards/litex.json. It RUNS their files: only in a throw-away place."""
import sys,os,glob,importlib,json,traceback,inspect
sys.path[:0]=['/tmp/cards/litex','/tmp/cards/migen','/tmp/cards/litex-boards']
from litex.build import generic_platform as gp
bad={};out={}
def prog(p):
    try: q=p.create_programmer()
    except BaseException as e: return None
    return dict(cls=type(q).__name__,cmd=[str(x) for x in getattr(q,'cmd',[])]) if type(q).__name__=='OpenFPGALoader' else dict(cls=type(q).__name__)

for f in sorted(glob.glob('/tmp/cards/litex-boards/litex_boards/platforms/*.py')):
    n=os.path.basename(f)[:-3]
    if n.startswith('__'): continue
    try:
        m=importlib.import_module('litex_boards.platforms.'+n); P=getattr(m,'Platform',None)
        if P is None: bad[n]='no Platform'; continue
        p=P(); cm=p.constraint_manager
        nets=[]
        for r in cm.available:
            name,num=r[0],r[1]; items=r[2:]
            top=[x for x in items if not isinstance(x,gp.Subsignal)]; subs=[x for x in items if isinstance(x,gp.Subsignal)]
            def lev(L): return next((x.name for x in L if isinstance(x,gp.IOStandard)),None)
            def add(nn,L,d):
                pins=next((x for x in L if isinstance(x,gp.Pins)),None)
                if pins is None: return
                ids=cm.connector_manager.resolve_identifiers(pins.identifiers); 
                for i,q in enumerate(ids): nets.append((nn+('[%d]'%i if len(ids)>1 else ''),q,d,[getattr(x,'misc',None) for x in L if isinstance(x,gp.Misc)]))
            base=name+('#%d'%num)
            if subs:
                for s in subs: add(base+'.'+s.name,s.constraints,lev(s.constraints) or lev(top))
            else: add(base,top,lev(top))
        conn={}
        for c in cm.connector_manager.connector_table.items(): conn[c[0]]=c[1] if isinstance(c[1],dict) else list(c[1])
        out[n]=dict(device=p.device,clk=getattr(p,'default_clk_name',None),period=getattr(p,'default_clk_period',None),nets=nets,conn=conn,cls=[c.__name__ for c in type(p).__mro__][1:3],prog=prog(p),copyright=[l.strip('# \n') for l in open(f) if 'Copyright' in l])
    except Exception as e: bad[n]=repr(e)[:200]
json.dump(out,open('/tmp/cards/litex.json','w'),default=str); print(len(out),len(bad)); print(bad)
