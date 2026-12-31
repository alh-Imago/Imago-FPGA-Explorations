"""extract_amaranth_v1.py: the same for amaranth-lang/amaranth-boards in /tmp/cards (pip install amaranth) -> amaranth.json, run in /tmp/cards."""
import sys,os,glob,importlib,json,inspect
sys.path[:0]=['/tmp/cards/amaranth-boards']
from amaranth.build import *; from amaranth.build.dsl import *; from amaranth.build.plat import Platform
out={};bad={}
for f in sorted(glob.glob('amaranth-boards/amaranth_boards/*.py')):
    n=os.path.basename(f)[:-3]
    if n.startswith('__'): continue
    try:
        m=importlib.import_module('amaranth_boards.'+n)
        for cn,P in inspect.getmembers(m,inspect.isclass):
            if P.__module__!=m.__name__ or not issubclass(P,Platform): continue
            try: p=P()
            except Exception as e: bad[cn]=repr(e)[:120]; continue
            nets=[];clocks=[];con={}
            for c in P.connectors: con['%s_%s'%(c.name,c.number)]={str(k):v for k,v in c.mapping.items()}
            def res(q): 
                while ':' in q: a,b=q.rsplit(':',1); q=con[a][b]
                return q
            def walk(r,base,attrs):
                a=dict(attrs); a.update({k:v for k,v in r.attrs.items() if not callable(v)})
                if r.clock is not None: hz=float(r.clock.frequency) if hasattr(r.clock,'frequency') else 1/float(r.clock.period.seconds if hasattr(r.clock.period,'seconds') else r.clock.period)
                else: hz=None
                for io in r.ios:
                    if isinstance(io,Subsignal): walk(io,base+'.'+io.name,a)
                    elif isinstance(io,DiffPairs):
                        for s,x in (('p',io.p),('n',io.n)):
                            for i,q in enumerate(x.names): nets.append((base+'.'+s+('[%d]'%i if len(x.names)>1 else ''),res(q),a.get('IOSTANDARD') or a.get('IO_TYPE') or a.get('io_standard') or a.get('IO_STANDARD'),io.dir,io.invert,hz))
                    elif isinstance(io,Pins):
                        for i,q in enumerate(io.names): nets.append((base+('[%d]'%i if len(io.names)>1 else ''),res(q),a.get('IOSTANDARD') or a.get('IO_TYPE') or a.get('io_standard') or a.get('IO_STANDARD'),io.dir,io.invert,hz))
            for r in p.resources.values(): walk(r,'%s#%d'%(r.name,r.number),{})
            out[n+'/'+cn]=dict(device=str(getattr(p,"device",None) or getattr(p,"part","")),package=str(getattr(p,'package','')),speed=str(getattr(p,'speed','')),clk=p.default_clk,nets=nets,conn=con,base=[c.__name__ for c in P.__mro__][1:4],copyright='Amaranth HDL contributors')
    except Exception as e: bad[n]=repr(e)[:200]
json.dump(out,open('amaranth.json','w'),default=str); print(len(out),bad)
