# Description électrique de chaque bloc, écrite d'après le schéma. net : poids largeur rôle options
PLANS="GND RAIL_3V3_PRI GND_CTRL 3V3_ISO VOUT_N".split()
B={}
B["consigne"]=dict(parts="U4 C5 C6 U5 C7 R3 R4 C8",fixe="U4",nets="""
PWM_consigne 1 .25 A sort ctl
PWM_CONS_PRI 1.2 .25 A
CONS_TAMPON 1.2 .25 A
CONS_PONT 1.5 .25 V sort
V_REF25 1 .25 N sort""",reste="""
supply U4.1 C5.1 U4.4 C5.2 1.5
supply U4.8 C6.1 U4.5 C6.2 1.5
loop C7.1 U5.5 1.5
loop C7.2 U5.3 .8
loop C8.1 R4.1 .5""")
B["defaut"]=dict(parts="U21 U23 U24 U25 C25 C26 C27 C29 C30 D3 R38 R39",nets="""
PWM_PRI_OUT 1.2 .25 A sort
OCP_CYCLE 1.2 .25 N
OCP_PREC 1.2 .25 N
ARM 1 .25 N
ARM_RC 1.5 .25 V
ARM_D 1 .25 N
~{PRE_OCP} 1 .25 N sort
~{FAULT} 1 .25 N sort
FAULT 1 .25 N sort""",reste="""
supply U21.8 C25.1 U21.4 C25.2 1.5
supply U23.8 C26.1 U23.4 C26.2 1.5
supply U24.8 C27.1 U24.4 C27.2 1.5
supply U25.5 C29.1 U25.3 C29.2 1.3
loop C30.1 U25.2 .8""")
B["rail"]=dict(parts="Reg4 C75 R71 R72 D15",nets="""
VIN 1 .8 N sort
RAIL_3V3_BIAS 1 .8 N sort
Net-(Reg4-ADJ) 1.5 .25 V""",reste="""
loop C75.1 Reg4.3 1.5
loop R71.1 Reg4.1 1""")
B["elevateur"]=dict(parts="C74 C76 C77 C78 C79 C80 D11 D12 D13 D14 Q8 R66 R67 R68 R69 R70 T2 U27",nets="""
BIAS_BUF_IN 1 .25 A sort
BIAS_BUF_OUT 1 .25 A
BIAS_GATE 1.5 .3 A
RAIL_3V3_BIAS 1.3 .8 N sort
BIAS_SW_PRI 2 .6 A
BIAS_SW_SEC 2 .4 A ht
HV_BIAS_RECT 1 .4 N ht
HV_BIAS_OUT 1 .4 V sort ht
Net-(D13-A) .8 .25 N ht
Net-(R68-Pad2) .8 .25 N ht""",reste="""
supply U27.5 C74.1 U27.3 C74.2 1.5
loop C77.1 T2.1 1.5
loop C77.2 Q8.2 2
loop C76.1 T2.1 .7
loop C76.2 Q8.2 .7
loop D11.1 Q8.2 1
loop C78.2 T2.4 1.5
loop C78.1 D12.3 1
loop C79.2 T2.4 .4
loop R66.2 Q8.1 1""")
# ---- version B : tout dessus, voies isolées à cheval sur la barrière
def amc(u,cc,cp,ref,tp,sortie,entree,vcc,gnd):   # sortie/entree : (parts, nets, loops)
    B["v"+u]=dict(parts=" ".join([u,cc,cp,ref[0],ref[1],tp[0]])+" "+sortie[0]+" "+entree[0],fixe=u,oriente=1,plans=gnd,
      nets="\nVREF_ADC .8 .25 N sort ctl\n%s 1 .25 V ctl\n%s 1 .25 V sort ctl\n%s"%(ref[2],tp[1],"\n".join(sortie[1]+entree[1])),
      reste="supply %s.8 %s.1 %s.5 %s.2 1.5\nsupply %s.1 %s.1 %s.4 %s.2 1.5\nloop %s.1 %s.6 1.2\n%s"%(u,cc,u,cc,u,cp,u,cp,ref[1],u,"\n".join(sortie[2]+entree[2])))
amc("U7","C28","C18",("R44","C36","REF_U7"),("TP15","Vht"),("R15 C24",["VOUT_FBACK_RAW 1 .25 V ctl"],["loop C24.1 R15.2 .8"]),("R13 R14 C23",["VOUT_SENSE 2 .25 V","VOUT_P 1 .3 V sort ht","RAIL_3V3_SEC 1 .4 N sort"],["loop C23.1 U7.2 1.2"]),"RAIL_3V3_SEC","VOUT_N")
amc("U22","C49","C37",("R45","C46","REF_U22"),("TP16","I_Out_ht"),("R26 C60",["Net-(U22-OUT) 1 .25 V ctl"],["loop C60.1 R26.2 .8"]),("R40 R41 C63 C64 C65 TP22",["Net-(U22-INP) 2 .25 V","Net-(U22-INN) 2 .25 V","ISNS_P 1.3 .25 V sort","RAIL_3V3_SEC 1 .4 N sort"],["loop C63.1 U22.2 1.5","loop C63.2 U22.3 1.5","loop C64.1 C63.1 .7","loop C65.1 C63.2 .7"]),"RAIL_3V3_SEC","VOUT_N")
amc("U9","C32","C31",("R46","C58","REF_U9"),("TP17","I_Shunt_ht"),("R18 C33",["Net-(U9-OUT) 1 .25 V ctl"],["loop C33.1 R18.2 .8"]),("R42 R43 C66 C67 C68",["Net-(U9-INP) 2 .25 V","Net-(U9-INN) 2 .25 V","ISNS_KP 1.3 .25 V sort","ISNS_KN 1.3 .25 V sort"],["loop C67.1 U9.2 1.5","loop C67.2 U9.3 1.5","loop C68.1 C67.1 .7","loop C66.1 C67.2 .7"]),"RAIL_3V3_PRI","GND")
amc("U11","C39","C38",("R47","C59","REF_U11"),("TP19","V_bias"),("R24 C41",["Net-(U11-OUT) 1 .25 V ctl"],["loop C41.1 R24.1 .8"]),("R22 R23 C40",["BIAS_SENSE 2 .25 V","HV_BIAS_OUT 1 .3 V sort ht"],["loop C40.1 U11.2 1.2"]),"RAIL_3V3_PRI","GND")
def iso(u,cc,cp,autres,nets,bc,bp): B["v"+u]=dict(parts="%s %s %s %s"%(u,cc,cp,autres),fixe=u,oriente=1,nets="\n"+"\n".join(nets),reste="supply %s.%s %s.1 %s.%s %s.2 1.5\nsupply %s.%s %s.1 %s.%s %s.2 1.5"%(u,bc[0],cc,u,bc[1],cc,u,bp[0],cp,u,bp[1],cp))
iso("U10","C34","C35","TP13",["PWM_bias 1 .25 A sort ctl","BIAS_BUF_IN 1 .25 A sort"],"14","85")
iso("U19","C56","C57","TP18",["I_Shunt_ht_comp 1 .25 N sort ctl","~{FAULT} 1 .25 N sort"],"85","14")
iso("U3","C15","C16","R5 TP11",["PWM_ht 1 .25 A sort ctl","PWM_PRI_OUT 1.5 .25 A sort"],"14","85")
B["vU20"]=dict(parts="U20 Q4 R21 R35 TP14",fixe="U20",oriente=1,nets="""
Vht_EN 1 .25 N sort ctl
Q5_LED_K 1 .3 N ctl
Net-(U20-A) 1 .3 N ctl
V_HT_OUT 1 .3 N sort ht
U15_OUTP 1 .3 V sort ht""",reste="""
loop R35.2 U20.1 .6""")
B["preamp"]=dict(parts="U14 D5 R27 R28 R29 C47 C48",nets="""
ISNS_KP 1.5 .25 V sort
ISNS_KN 1.5 .25 V sort
ISNS_AMP_P 2 .25 V
ISNS_AMP_FB 2.5 .25 V
ISNS_AMP 1.2 .25 A sort""",reste="""
supply U14.5 C48.1 U14.2 C48.2 1.5
loop C47.1 U14.3 1.3
loop R28.1 U14.4 1""")
B["seuil"]=dict(parts="U15 R30 R31 R32 C55 C50 U16 C54",nets="""
V_REF25 1 .25 V sort
V_TH 2 .25 V
ISNS_AMP 1.5 .25 V sort
COMP 1.5 .25 A sort""",reste="""
supply U16.5 C54.1 U16.2 C54.2 1.5
loop C50.1 U16.4 1.3
loop C55.1 R30.1 1""")
B["bascule"]=dict(parts="U17 C51 R33 C52 U18 C53",nets="""
PWM_PRI_OUT 1.3 .25 A sort
PWM_LEB 1.5 .25 V sort
COMP 1.5 .25 A sort
~{PRE_OCP} 1 .25 N sort
~{PRE} 1 .25 N sort
Q_TRIP 1.5 .25 A sort""",reste="""
supply U17.5 C51.1 U17.3 C51.2 1.5
supply U18.8 C53.1 U18.4 C53.2 1.5
loop C52.1 U17.1 1""")
B["alims"]=dict(parts="Reg1 R1 R2 C13 C10 D2 TP1 Reg2 C14 D7 TP2",nets="""
VIN 1 .8 N sort
RAIL_8V25 1.2 .8 N sort
Net-(Reg1-ADJ) 1.5 .25 V""",reste="""
loop C13.1 Reg2.3 1.5
loop C13.2 Reg2.1 .8
loop C14.1 Reg2.2 1.5
loop C14.2 Reg2.1 .8
loop C10.1 Reg1.2 1
loop R2.1 Reg1.1 .8""")
B["pilote"]=dict(parts="U1 C19 C21 R11",nets="""
RAIL_8V25 1.2 .5 N sort
PWM_PRI_OUT 1.3 .25 A sort
Q_TRIP 1.3 .25 A sort
Net-(U1-OUT) 2 .5 A
GATE_Q1 2 .5 A sort""",reste="""
supply U1.1 C19.1 U1.2 C19.2 1.5
loop C21.1 C19.1 .7""")
B["synchro"]=dict(parts="U12 C42 C43 R12",plans="VOUT_N",nets="""
SW_SEC 1.3 .3 V sort
REG_SR 1 .4 N
VOUT_P 1 .4 N sort
Net-(U12-VG) 2 .5 A
GATE_Q2 2 .5 A sort""",reste="""
supply U12.3 C42.2 U12.2 C42.1 1.5
supply U12.4 C43.2 U12.2 C43.1 1.3""")
B["reg3s"]=dict(parts="Reg3 C44 C45 TP3",plans="VOUT_N",nets="""
VOUT_P 1 .5 N sort
RAIL_3V3_SEC 1 .5 N sort""",reste="""
loop C44.1 Reg3.3 1.5
loop C44.2 Reg3.1 .8
loop C45.1 Reg3.2 1.5
loop C45.2 Reg3.1 .8""")
