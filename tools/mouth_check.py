import json,struct,sys,numpy as np
b=open(sys.argv[1],'rb').read(); n=struct.unpack('<I',b[12:16])[0]; g=json.loads(b[20:20+n]); d=b[28+n:]
for a in g['animations']:
    m=0;c=0
    for ch in a['channels']:
        if ch['target']['path']=='weights':
            c+=1; x=g['accessors'][a['samplers'][ch['sampler']]['output']]; v=g['bufferViews'][x['bufferView']]
            m=max(m,np.frombuffer(d,np.float32,x['count'],v.get('byteOffset',0)+x.get('byteOffset',0)).max())
    if c: print(a['name'],'moves',c,'meshes, strongest',round(float(m),2))
