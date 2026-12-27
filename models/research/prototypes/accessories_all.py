# Every accessory on every model of bodies.toml, only the checks. From models/: python3 research/prototypes/accessories_all.py
import subprocess,tomllib,sys,concurrent.futures as cf
T=tomllib.load(open('accessories.toml','rb')); B=tomllib.load(open('bodies.toml','rb')); worn=[n for n in T if 'on' in T.get(n,{})]; held=[n for n in T if 'parts' in T.get(n,{})]
def layer(n): return {(r['limb']) for r in T[n]['on']}
sets=[]      # pieces for the same place are never worn together
for n in worn:
    clash=lambda s:any({n,m} <= g for m in s for g in({'boots','shoes'},{'tunic','vest'},{'tunic','robe'},{'vest','robe'},{'apron','robe'},{'boots','robe'},{'bracers','robe'},{'gloves','robe'},{'helmet','hood'},{'helmet','short_hair'},{'helmet','long_hair'},{'short_hair','long_hair'},{'short_hair','hood'},{'long_hair','hood'},{'hood','beard'},{'pauldrons','hood'}))
    s=next((s for s in sets if not clash(s)),None); s.append(n) if s is not None else sets.append([n])
sets[0]+=held
def run(j):
    b,s=j; r=subprocess.run(['blender','-b','--factory-startup','--python','research/prototypes/accessories.py','--',b,','.join(s),'check'],capture_output=True,text=True,timeout=90); o=r.stdout+r.stderr
    return b,s,r.returncode==0 and '| 0 failures' in o,[l for l in o.splitlines() if l.startswith('BROKEN') or 'Error' in l]
with cf.ThreadPoolExecutor(3) as ex: out=list(ex.map(run,[(b,s) for b in B for s in sets]))
for b,s,ok,bad in out: print('ok    ' if ok else 'FAILED',b,'|',' '.join(s)); [print('      ',l) for l in bad]
sys.exit(not all(o[2] for o in out))
