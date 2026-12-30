"""shunt_r19.py entree sortie : zones pleines ISENSE_P (Q1.3 - R19.2) et GND (R19.4 - 5 vias), F.Cu ; les connexions Kelvin (R19.1, R19.3) ne sont pas touchees."""
import sys,pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); m=1e6; V=lambda x,y:pcbnew.VECTOR2I(round(x*m),round(y*m))
pad=lambda r:[p for p in b.FindFootprintByReference(r.split('.')[0]).Pads() if p.GetNumber()==r.split('.')[1]][0]
def zone(net,nom,P,prio,iso):
    z=pcbnew.ZONE(b); z.SetLayer(pcbnew.F_Cu); z.SetNet(b.FindNet(net)); z.SetZoneName(nom); z.SetAssignedPriority(prio)
    z.SetLocalClearance(round(iso*m)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetMinThickness(round(.25*m)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o=z.Outline(); o.NewOutline()
    for x,y in P: o.Append(round(x*m),round(y*m))
    b.Add(z)
zone('ISENSE_P','shunt_source',[(168.05,102.05),(169.6,102.05),(169.6,106.9),(166.6,106.9),(166.6,103.75),(168.05,103.75)],30,.25)
zone('GND','shunt_masse',[(165.3,97.75),(167.85,97.75),(167.85,100.35),(166.95,100.35),(165.3,99.0)],30,.25)
pad('R19.4').SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
# retour vers le plan : 3 vias en plus des 2 existants
for x,y in((167.45,98.05),(166.1,98.0),(166.55,99.15)):
    v=pcbnew.PCB_VIA(b); v.SetPosition(V(x,y)); v.SetWidth(round(.6*m)); v.SetDrill(round(.3*m)); v.SetNet(b.FindNet('GND')); b.Add(v)
# bout de la piste de 1 mm ramene au centre de R19.2
c=pad('R19.2').GetPosition()
for t in b.GetTracks():
    if t.GetNetname()=='ISENSE_P' and t.GetWidth()==1000000:
        for g,s in((t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)):
            if abs(g().x-168.522*m)<2000: s(pcbnew.VECTOR2I(c.x,c.y if abs(g().y-c.y)<2000 else g().y+(168.522*m-c.x).__round__()))
# pistes de 1 mm ramenees a la largeur de pastille : 0,136 mm des broches Kelvin sinon
for t in b.GetTracks():
    if t.GetClass()=='PCB_TRACK' and t.GetWidth()==1000000 and t.GetNetname() in('ISENSE_P','GND') and abs(t.GetStart().x-167.5*m)<1.5*m and 98*m<t.GetStart().y<106*m: t.SetWidth(round(.76*m)); print('0.76',t.GetNetname())
# zones NON remplies ici : hors du dossier projet, le .kicad_dru est ignore. Ensuite : kicad-cli pcb drc --refill-zones --save-board <carte>, puis DRC sans recalcul
pcbnew.SaveBoard(sys.argv[2],b,True)
