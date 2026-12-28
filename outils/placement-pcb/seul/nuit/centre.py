"""Bouts de piste mal raccordés : largeur de cuivre commune entre le bout et la pastille, le via, la piste ou la zone du même net."""
import pcbnew,sys,math
b=pcbnew.LoadBoard(sys.argv[1]); mm=lambda v:(round(v.x/1e6,3),round(v.y/1e6,3)); T=list(b.GetTracks()); Z=[z for z in b.Zones() if not z.GetIsRuleArea()]; PA=list(b.GetPads()); E=pcbnew.ERROR_INSIDE
def poly(o,l):
    P=pcbnew.SHAPE_POLY_SET(); o.TransformShapeToPolygon(P,l,0,2000,E); return P
n=0; O=[]
for t in T:
    if t.GetClass()=="PCB_VIA": continue
    l,w,c=t.GetLayer(),t.GetWidth(),t.GetNetCode()
    for e in (t.GetStart(),t.GetEnd()):
        n+=1; d=pcbnew.SHAPE_POLY_SET(); d.NewOutline(); [d.Append(int(e.x+w/2*math.cos(k*math.pi/24)),int(e.y+w/2*math.sin(k*math.pi/24))) for k in range(48)]; tot=d.Area(); best=0; q0=""
        for o in T:
            if o.m_Uuid.AsString()!=t.m_Uuid.AsString() and o.GetNetCode()==c and o.IsOnLayer(l) and o.HitTest(e): best=1
        if best<1:
            for q in PA:
                if q.GetNetCode()==c and q.IsOnLayer(l) and q.GetBoundingBox().GetInflated(int(w)).Contains(e):
                    I=pcbnew.SHAPE_POLY_SET(d); I.BooleanIntersection(poly(q,l)); a=I.Area()/tot
                    if a>best: best,q0=a,q.GetParentFootprint().GetReference()+"."+q.GetNumber()
            for z in Z:
                if z.GetNetCode()==c and z.IsOnLayer(l):
                    I=pcbnew.SHAPE_POLY_SET(d); I.BooleanIntersection(z.GetFilledPolysList(l)); a=I.Area()/tot
                    if a>best: best,q0=a,"zone"
        if best<.9: O.append((best,t.GetNetname(),b.GetLayerName(l),mm(e),w/1e6,q0))
print(n,"bouts,",len(O),"mal couverts (< 90 %)")
for o in sorted(O): print(f"  {100*o[0]:3.0f} %",*o[1:])
