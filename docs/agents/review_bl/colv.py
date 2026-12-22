exec(open('/tmp/claude-0/wt/rain/_tmp/col.py').read().split("if __name__")[0])
for dt in(20.,5.):
    o=run(dry=True,scheme='bryan',dt=dt)[0];print('validation dt',dt,{k:round(float(x),2) for k,x in o.items()})
