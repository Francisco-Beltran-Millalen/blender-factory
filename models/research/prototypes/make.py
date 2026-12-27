# The whole loop in one command, from models/: python3 research/prototypes/make.py [race for the close pictures] [ids]
# builds, then checks and draws at the same time; compares with the last accepted model (--accept keeps the present one); exit code 1 if anything fails.
import subprocess,sys,os,shutil,json,time,concurrent.futures as cf
P='research/prototypes/'; W='work/proto/'; args=[a for a in sys.argv[1:] if a!='--accept']; t0=time.time(); env={**os.environ,'FIT_ONLY':'none'}
def run(name,cmd,e=None):
    try:
        for go in(1,2):
            r=subprocess.run(cmd,capture_output=True,text=True,timeout=90,env=e or os.environ); out=r.stdout+r.stderr
            if r.returncode>=0 and 'Segmentation' not in out: break
            print('crashed, not a model fault:',name,'(try',str(go)+')')
    except subprocess.TimeoutExpired: return name,False,'took over 90 seconds'
    return name,r.returncode==0 and 'Traceback' not in out and 'Error:' not in out,out
bl=lambda s,*a:['blender','-b','--factory-startup','--python',P+s,'--',*a]
if not shutil.which('blender'): sys.exit('blender is not in the PATH')
n,ok,out=run('build',bl('fit_low_poly.py'),env); print('\n'.join(l[2:] for l in out.splitlines() if l.startswith(('T surface','T triangles'))))
if not ok: print(out[-1500:]); sys.exit('the build failed')
jobs=[('humanoid rules',['python3',P+'humanoid_rules.py']),('face rules',['python3',P+'face_rules.py']),('mesh and faces',bl('fit_save.py')),('close pictures',bl('face_sheet.py',*args)),('silhouettes',bl('silhouettes.py'))]
bad=False
with cf.ThreadPoolExecutor(3) as ex:
    for n,ok,out in ex.map(lambda j:run(*j),jobs):
        lines=[l for l in out.splitlines() if l.startswith(('BROKEN','OUTSIDE','ALIKE','OFF'))]
        if n=='mesh and faces':
            lines+=[l for l in out.splitlines() if ('folded whichever' in l or 'welded by' in l) and not l.endswith('[]')]+[l for l in out.splitlines() if 'non manifold' in l and not (' non manifold 0 ' in l and l.endswith(' 0'))]; ok=ok and not lines
        if n=='humanoid rules' and not ok: lines+=out.splitlines()[:5]
        print(('ok      ' if ok else 'FAILED  ')+n); print(*('        '+l for l in lines),sep='\n',end='\n' if lines else ''); bad|=not ok
        if not ok and not lines: print(out[-800:])
def im(*a):
    n,ok,out=run('picture '+a[-1],['magick',*a])
    if not ok: sys.exit(n+' failed: '+out[-300:])
im(W+'faces_f.png',W+'faces_q.png',W+'faces_s.png','-append',W+'faces.png')
for p,t in(('ear',(-90,-35,-150)),('mouth',(0,-45,-90)),('nose',(0,-45,-90)),('eye',(0,-45,-90)),('jaw',(0,-45,-90)),('face',(0,-40,-90))): im(*[W+f'part_{p}_{a}.png' for a in t],'-append',W+f'sheet_{p}.png')
if os.path.exists(W+'accepted.png'): im(W+'accepted.png',W+'faces.png','+append','-resize','50%',W+'before_after.png')
if '--accept' in sys.argv:
    if bad: sys.exit('not accepted: something failed')
    shutil.copy(W+'faces.png',W+'accepted.png'); shutil.copy(W+'fit.json',W+'accepted.json'); print('accepted')
print('look at',W+'before_after.png, faces.png, silhouettes.png, sheet_*.png |',round(time.time()-t0),'s'); sys.exit(bad)
