import sys
P={};K={};cur=None
for l in open("bloc.txt",encoding="utf-8"):
    t=l.split()
    if t[0]=="part": cur=t[1]
    elif t[0]=="pad": K[cur+"."+t[1]]=(float(t[3]),float(t[4]))
for l in open("m0.txt",encoding="utf-8"):
    t=l.split()
    if t[0]=="part": P[t[1]]=[float(t[2]),float(t[3]),int(t[4])]
def pos(q):
    r=q.split(".")[0]; u,v=K[q]; x,y,a=P[r]; c,s=[(1,0),(0,1),(-1,0),(0,-1)][a//90]; return x+u*c+v*s,y-u*s+v*c
def dep(r,dx=0,dy=0): P[r][0]+=dx; P[r][1]+=dy
def al(q,ref,axe): dep(q.split(".")[0],**{("dx","dy")[axe]:pos(ref)[axe]-pos(q)[axe]})
CY={l.split()[1]:[float(v) for v in l.split()[5:9]] for l in open("bloc.txt",encoding="utf-8") if l.startswith("part")}
def bt(r):
    x,y,a=P[r]; c,s=[(1,0),(0,1),(-1,0),(0,-1)][a//90]; k=CY[r]; X=[x+u*c+v*s for u,v in ((k[0],k[1]),(k[2],k[3]))]; Y=[y-u*s+v*c for u,v in ((k[0],k[1]),(k[2],k[3]))]; return min(X),min(Y),max(X),max(Y)
# U2 remonte : broche 4 en face de R6 ; puis rangée du bas sur une seule ligne, 0,3 mm entre contours
def lie(rs,q,ref,axe,o=0):
    d=pos(ref)[axe]-pos(q)[axe]+o
    for r in rs: dep(r,**{("dx","dy")[axe]:d})
lie(["U2","C2"],"U2.4","R6.2",1); al("C2.1","U2.5",1); al("C11.1","R6.2",0); al("R20.2","R6.2",0)
al("R36.2","U2.3",0)
for r in ("R6","C11","R20","C17","R17","U6","C12","R16"): dep(r,.2)
bas=lambda r:bt(r)[3]
dep("R20",0,bas("C11")+1.02-bt("R20")[1]); al("R36.2","R20.2",1); al("R17.1","R20.1",1)
dep("C17",0,bt("R17")[1]-.3-bas("C17")); al("C17.1","R17.1",0)
lie(["U6","C12"],"U6.4","R17.2",1); al("R16.1","U6.2",0); al("C12.1","U6.5",0)
d=max(bas("U13"),bas("C22"))+.75-bt("U8")[1]; dep("U8",0,d); al("C20.1","U8.5",1); al("C22.1","U13.5",1) if 0 else None
open("p.txt","w",encoding="utf-8").write("\n".join("part %s %.5f %.5f %d"%(r,*v) for r,v in P.items()))
R=sorted(P)
def serres():
    for i,a in enumerate(R):
        for b in R[:i]:
            A,B=bt(a),bt(b); gx=max(A[0],B[0])-min(A[2],B[2]); gy=max(A[1],B[1])-min(A[3],B[3])
            if max(gx,gy)<.249: print("trop près",a,b,"%.4f %.4f"%(gx,gy)); yield a,b
list(serres())
