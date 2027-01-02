"""X1C motion on the 12 check storms: python x1c_motion.py (uses lf2_motion.py for BASE-9b and BASE-9c)"""
import subprocess,sys
s=open('/tmp/claude-0/disp/docs/diag/lf2_motion.py').read()
L="('burevi','ditwah','thane','khai-muk','phethai','montha','nilam','madi','ward','helen','hamoon','titli')"
i=s.index("ST=[('cgh'");j=s.index("\n",i)
s=s.replace("p=='cgh' else 'x1')","p=='cgh' else {'b9b':'x1','b9c':'b9c'}[p])")
i=s.index("ST=[('cgh'");j=s.index("\n",i)
for p,lb in(('b9b','x1lb'),('b9c','b9clb')):
    t=s[:i]+f"ST=[('{p}','{lb}',x) for x in{L}]"+s[j:]
    r=subprocess.run([sys.executable,'-W','ignore','-c',t],capture_output=True,text=True);print(p);print('\n'.join(x for x in r.stdout.splitlines() if 'mean |heading' in x));print(r.stderr[-400:])
