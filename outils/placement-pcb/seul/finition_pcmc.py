import sys
P={};K={};cur=None
for l in open("bloc.txt",encoding="utf-8"):
    t=l.split()
    if t[0]=="part": cur=t[1]
    elif t[0]=="pad": K[cur+"."+t[1]]=(float(t[3]),float(t[4]))
for l in open("h0.txt",encoding="utf-8"):
    t=l.split()
    if t[0]=="part": P[t[1]]=[float(t[2]),float(t[3]),int(t[4])]
def pos(q):
    r=q.split(".")[0]; u,v=K[q]; x,y,a=P[r]; c,s=[(1,0),(0,1),(-1,0),(0,-1)][a//90]; return x+u*c+v*s,y-u*s+v*c
def dep(r,dx=0,dy=0): P[r][0]+=dx; P[r][1]+=dy
def al(q,ref,axe): dep(q.split(".")[0],**{("dx","dy")[axe]:pos(ref)[axe]-pos(q)[axe]})
# colonne analogique et grille de 0,05 : tout part de U2 et de R20
for r in P: P[r][0]=round(P[r][0]*20)/20; P[r][1]=round(P[r][1]*20)/20
al("R36.2","R20.2",0); al("C17.1","R20.2",0); al("R17.1","R20.2",0)
al("R36.2","U2.3",1); al("C11.1","U2.4",0); al("C2.1","U2.5",0)
al("U6.4","R17.2",1); al("R16.1","U6.2",0); al("C12.1","U6.5",1)
g=(pos("C2.1")[0]+pos("C2.2")[0])/2; d=g-pos("U8.2")[0]
dep("U8",d); al("C20.1","U8.5",1); dep("C20",d)
al("U13.3","U8.4",1); dep("U13",d); dep("C22",d); al("C22.1","U13.5",0)
for r in ("R16","C17","R17","U6","C12"): dep(r,0,.05)
dep("C2",0,-.16)
print("rangée du haut décalée de %.3f"%d)
open("i.txt","w",encoding="utf-8").write("\n".join("part %s %.5f %.5f %d"%(r,*v) for r,v in P.items()))
CY={l.split()[1]:[float(v) for v in l.split()[5:9]] for l in open("bloc.txt",encoding="utf-8") if l.startswith("part")}
def bt(r):
    x,y,a=P[r]; c,s=[(1,0),(0,1),(-1,0),(0,-1)][a//90]; k=CY[r]; X=[x+u*c+v*s for u,v in ((k[0],k[1]),(k[2],k[3]))]; Y=[y-u*s+v*c for u,v in ((k[0],k[1]),(k[2],k[3]))]; return min(X),min(Y),max(X),max(Y)
R=sorted(P)
def serres():
    for i,a in enumerate(R):
        for b in R[:i]:
            A,B=bt(a),bt(b); gx=max(A[0],B[0])-min(A[2],B[2]); gy=max(A[1],B[1])-min(A[3],B[3])
            if max(gx,gy)<.0499: print("trop près",a,b,"%.4f %.4f"%(gx,gy)); yield a,b
list(serres())
