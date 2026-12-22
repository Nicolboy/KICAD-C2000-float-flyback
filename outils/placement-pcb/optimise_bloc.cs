// Recuit simulé pour placer un bloc fonctionnel. Appelé par optimise_bloc.py, qui écrit le fichier d'entrée :
//   F réf x y angle  courtoisie(x0 y0 x1 y1)    composant ; P numéro net x y demi-largeur demi-hauteur    ses pastilles (angle 0)
//   D ci.pad cond.pad ci.masse cond.masse        découplage (- si pas de masse)
//   S réf.pad réf.pad ...                        signal interne ; V réf.pad   pastille qui reçoit un via
//   E réf.pad ...                                liaison vers un autre bloc : une de ces pastilles doit être au bord
//   K réf réf ...                                sous-bloc que l'on déplace ou tourne ensemble
// Sortie : un fichier par essai retenu (F, V, S). Coût = longueur + chevauchement + conflits + vias + aire
// + place des références + distance des sorties au bord + coudes + allongement.
// Usage : optimise_bloc.exe entree.txt prefixe essais iterations fils poids_aire
using System; using System.Collections.Generic; using System.Globalization; using System.IO; using System.Linq; using System.Threading; using System.Threading.Tasks;
class Pad{public int f; public string num,net; public int n; public double x,y,hx,hy;}
class Fp{public string r; public double x,y; public int a; public double[] cy; public List<int> pads=new List<int>();}
struct Seg{public double ax,ay,bx,by; public int n; public double w;}
class Opt{
 static List<Fp> F=new List<Fp>(); static List<Pad> P=new List<Pad>(); static List<string> N=new List<string>();
 static List<int[]> sig=new List<int[]>(),rail=new List<int[]>(),exits=new List<int[]>(),clusters=new List<int[]>(); static List<int> viaPads=new List<int>();
 static double WA=.2,WL=1.2,WE=.25,WB=.35;
 static double D(string s){return double.Parse(s,CultureInfo.InvariantCulture);}
 class St{public double[] x,y; public int[] a; public St C(){return new St{x=(double[])x.Clone(),y=(double[])y.Clone(),a=(int[])a.Clone()};}}
 class W{ // tampon par fil
  public double[] px,py,hx,hy; public double[] c0,c1,c2,c3; public Seg[] s=new Seg[600]; public int ns;
  public double[] vx=new double[120],vy=new double[120]; public int[] vn=new int[120]; public int nv; public double[] lx=new double[60],ly=new double[60],lw=new double[60]; 
  public double len,ov,conf,via,area,lab,edge,bend,W0,H0; }
 static double SegSeg(ref Seg a,ref Seg b){ if(Cross(ref a,ref b))return 0;
  return Math.Min(Math.Min(PS(a.ax,a.ay,ref b),PS(a.bx,a.by,ref b)),Math.Min(PS(b.ax,b.ay,ref a),PS(b.bx,b.by,ref a)));}
 static double O(double ax,double ay,double bx,double by,double cx,double cy){return (bx-ax)*(cy-ay)-(by-ay)*(cx-ax);}
 static bool Cross(ref Seg a,ref Seg b){double d1=O(a.ax,a.ay,a.bx,a.by,b.ax,b.ay),d2=O(a.ax,a.ay,a.bx,a.by,b.bx,b.by),d3=O(b.ax,b.ay,b.bx,b.by,a.ax,a.ay),d4=O(b.ax,b.ay,b.bx,b.by,a.bx,a.by);return d1*d2<0&&d3*d4<0;}
 static double PS(double x,double y,ref Seg s){double dx=s.bx-s.ax,dy=s.by-s.ay,l=dx*dx+dy*dy,t=l<1e-12?0:((x-s.ax)*dx+(y-s.ay)*dy)/l;t=t<0?0:t>1?1:t;dx=s.ax+t*dx-x;dy=s.ay+t*dy-y;return Math.Sqrt(dx*dx+dy*dy);}
 static bool SegRect(ref Seg s,double cx,double cy,double hx,double hy){ // segment contre rectangle
  double t0=0,t1=1,dx=s.bx-s.ax,dy=s.by-s.ay; 
  if(Math.Abs(dx)<1e-9){if(Math.Abs(s.ax-cx)>=hx)return false;}else{double a=(cx-hx-s.ax)/dx,b=(cx+hx-s.ax)/dx;if(a>b){var q=a;a=b;b=q;}if(a>t0)t0=a;if(b<t1)t1=b;}
  if(Math.Abs(dy)<1e-9){if(Math.Abs(s.ay-cy)>=hy)return false;}else{double a=(cy-hy-s.ay)/dy,b=(cy+hy-s.ay)/dy;if(a>b){var q=a;a=b;b=q;}if(a>t0)t0=a;if(b<t1)t1=b;}
  return t0<t1-1e-9;}
 static double Oct(double dx,double dy){dx=Math.Abs(dx);dy=Math.Abs(dy);return dx>dy?dx+.4142*dy:dy+.4142*dx;}
 static double ConfSeg(W w,ref Seg s,double hw){double c=0;for(int i=0;i<P.Count;i++)if(P[i].n!=s.n&&SegRect(ref s,w.px[i],w.py[i],w.hx[i]+.2+hw,w.hy[i]+.2+hw))c+=1;
  for(int i=0;i<w.ns;i++)if(w.s[i].n!=s.n){double d=SegSeg(ref s,ref w.s[i]);if(d<=0)c+=2;else if(d<.2+hw+w.s[i].w)c+=1;}return c;}
 static void Lien(W w,int a,int b,double hw){ // meilleure des formes octilinéaires
  double ax=w.px[a],ay=w.py[a],bx=w.px[b],by=w.py[b],dx=bx-ax,dy=by-ay,m=Math.Min(Math.Abs(dx),Math.Abs(dy)),sx=Math.Sign(dx),sy=Math.Sign(dy);int n=P[a].n;
  w.len+=Oct(dx,dy);
  if(m<.02||Math.Abs(Math.Abs(dx)-Math.Abs(dy))<.02){var s=new Seg{ax=ax,ay=ay,bx=bx,by=by,n=n,w=hw};w.conf+=ConfSeg(w,ref s,hw);w.s[w.ns++]=s;if(m>=.02)w.bend+=.3;return;}
  double best=1e9;Seg b1=new Seg(),b2=b1,b3=b1; double rx=dx-sx*m,ry=dy-sy*m;
  for(int k=0;k<3;k++){double f=k==0?0:k==1?1:.5; // position de la diagonale
   double p1x=ax+rx*f,p1y=ay+ry*f,p2x=p1x+sx*m,p2y=p1y+sy*m;
   var s1=new Seg{ax=ax,ay=ay,bx=p1x,by=p1y,n=n,w=hw};var s2=new Seg{ax=p1x,ay=p1y,bx=p2x,by=p2y,n=n,w=hw};var s3=new Seg{ax=p2x,ay=p2y,bx=bx,by=by,n=n,w=hw};
   double c=ConfSeg(w,ref s1,hw)+ConfSeg(w,ref s2,hw)+ConfSeg(w,ref s3,hw)+(k==2?.05:0);if(c<best){best=c;b1=s1;b2=s2;b3=s3;}}
  w.conf+=Math.Floor(best);w.bend+=1;w.s[w.ns++]=b1;w.s[w.ns++]=b2;w.s[w.ns++]=b3;}
 static double Cost(St s,W w,bool fin=false){
  int nf=F.Count;w.ns=0;w.nv=0;w.len=w.ov=w.conf=w.via=w.lab=w.edge=w.bend=0;double X0=1e9,Y0=1e9,X1=-1e9,Y1=-1e9;
  for(int i=0;i<nf;i++){int a=s.a[i];double c=a==0?1:a==180?-1:0,sn=a==90?1:a==270?-1:0;var cy=F[i].cy;
   double x0=cy[0]*c+cy[1]*sn,x1=cy[2]*c+cy[3]*sn,y0=-cy[0]*sn+cy[1]*c,y1=-cy[2]*sn+cy[3]*c;
   w.c0[i]=s.x[i]+Math.Min(x0,x1);w.c2[i]=s.x[i]+Math.Max(x0,x1);w.c1[i]=s.y[i]+Math.Min(y0,y1);w.c3[i]=s.y[i]+Math.Max(y0,y1);
   X0=Math.Min(X0,w.c0[i]);X1=Math.Max(X1,w.c2[i]);Y0=Math.Min(Y0,w.c1[i]);Y1=Math.Max(Y1,w.c3[i]);
   foreach(int p in F[i].pads){var q=P[p];w.px[p]=s.x[i]+q.x*c+q.y*sn;w.py[p]=s.y[i]-q.x*sn+q.y*c;if(c!=0){w.hx[p]=q.hx;w.hy[p]=q.hy;}else{w.hx[p]=q.hy;w.hy[p]=q.hx;}}}
  for(int i=0;i<nf;i++)for(int j=0;j<i;j++){double ox=Math.Min(w.c2[i],w.c2[j])-Math.Max(w.c0[i],w.c0[j])+.06,oy=Math.Min(w.c3[i],w.c3[j])-Math.Max(w.c1[i],w.c1[j])+.06;if(ox>0&&oy>0)w.ov+=Math.Min(ox,oy)+.3*ox*oy;}
  // alim : chaque CI avec son découplage
  foreach(var r in rail){double l0=w.len;Lien(w,r[0],r[1],.175);double l=w.len-l0;w.len+=.6*l+.4*Math.Max(0,l-3);if(r[2]>=0&&r[3]>=0)w.len+=.25*Math.Max(0,Oct(w.px[r[2]]-w.px[r[3]],w.py[r[2]]-w.py[r[3]])-2);}
  foreach(var t in sig){ // arbre minimal (Prim)
   int m=t.Length;if(m==2){Lien(w,t[0],t[1],.125);continue;}
   uint inn=1;for(int c=1;c<m;c++){double b=1e9;int bi=0,bj=0;for(int i=0;i<m;i++)if((inn>>i&1)!=0)for(int j=0;j<m;j++)if((inn>>j&1)==0){double d=Oct(w.px[t[i]]-w.px[t[j]],w.py[t[i]]-w.py[t[j]]);if(d<b){b=d;bi=i;bj=j;}}inn|=1u<<bj;Lien(w,t[bi],t[bj],.125);}}
  // vias
  foreach(int p in viaPads){double best=1e9,bx=0,by=0;int n=P[p].n;
   for(int d=0;d<8;d++){double ux=d==0||d==4||d==5?1:d==1||d==6||d==7?-1:0,uy=d==2||d==4||d==6?1:d==3||d==5||d==7?-1:0;
    double vx=w.px[p]+ux*(w.hx[p]+(d<4?.45:.3)),vy=w.py[p]+uy*(w.hy[p]+(d<4?.45:.3));double c=Oct(vx-w.px[p],vy-w.py[p])*.6+(d>=4?.3:0);int fo=P[p].f;if(F[fo].pads.Count==2&&vx>w.c0[fo]&&vx<w.c2[fo]&&vy>w.c1[fo]&&vy<w.c3[fo]&&(vx-w.px[p])*(s.x[fo]-w.px[p])+(vy-w.py[p])*(s.y[fo]-w.py[p])>0)c+=6;for(int i=0;i<F.Count;i++)if(i!=fo&&F[i].pads.Count==2&&vx>w.c0[i]&&vx<w.c2[i]&&vy>w.c1[i]&&vy<w.c3[i])c+=3;
    for(int i=0;i<P.Count;i++){double qx=Math.Max(0,Math.Abs(vx-w.px[i])-w.hx[i]),qy=Math.Max(0,Math.Abs(vy-w.py[i])-w.hy[i]);double r=Math.Sqrt(qx*qx+qy*qy);if(P[i].n!=n){if(r<.52)c+=4;}else if(i!=p&&r<.32)c+=1.5;}
    for(int i=0;i<w.nv;i++){double r=Math.Sqrt((vx-w.vx[i])*(vx-w.vx[i])+(vy-w.vy[i])*(vy-w.vy[i]));if(w.vn[i]!=n?r<.82:r<.7)c+=4;}
    if(c<best+2)for(int i=0;i<w.ns;i++)if(w.s[i].n!=n&&PS(vx,vy,ref w.s[i])<.3+.2+w.s[i].w+.02)c+=4;
    if(c<best){best=c;bx=vx;by=vy;}}
   w.via+=best;w.vx[w.nv]=bx;w.vy[w.nv]=by;w.vn[w.nv++]=n;}
  foreach(var e in exits){double m=1e9;foreach(int p in e)m=Math.Min(m,Math.Min(Math.Min(w.px[p]-X0,X1-w.px[p]),Math.Min(w.py[p]-Y0,Y1-w.py[p])));w.edge+=m;}
  // références : une place libre à côté de chaque composant
  int nl=0;for(int f=0;f<nf;f++){double hw=F[f].r.Length==2?.9:1.2,hh=.62,cx=(w.c0[f]+w.c2[f])/2,cy=(w.c1[f]+w.c3[f])/2;double best=1e9,bx=0,by=0;
   for(int d=0;d<12&&best>0;d++){int g=d&3,o=d>>2;double x=cx,y=cy,sl=o==0?0:o==1?.6:-.6;if(g==0){x=w.c2[f]+hw+.05;y+=sl;}else if(g==1){x=w.c0[f]-hw-.05;y+=sl;}else if(g==2){y=w.c1[f]-hh-.05;x+=sl;}else{y=w.c3[f]+hh+.05;x+=sl;}
    double c=0;for(int i=0;i<P.Count;i++)if(Math.Abs(x-w.px[i])<hw+w.hx[i]&&Math.Abs(y-w.py[i])<hh+w.hy[i])c+=1;
    for(int i=0;i<w.nv;i++)if(Math.Abs(x-w.vx[i])<hw+.25&&Math.Abs(y-w.vy[i])<hh+.25)c+=.6;
    for(int i=0;i<nl;i++)if(Math.Abs(x-w.lx[i])<hw+w.lw[i]&&Math.Abs(y-w.ly[i])<1.24)c+=1;
    if(c<best){best=c;bx=x;by=y;}}
   w.lab+=Math.Min(best,2);w.lx[nl]=bx;w.ly[nl]=by;w.lw[nl++]=hw;}
  w.W0=X1-X0;w.H0=Y1-Y0;w.area=w.W0*w.H0;double asp=Math.Max(w.W0/w.H0,w.H0/w.W0);
  return w.len+30*w.ov+5*w.conf+w.via+WA*w.area+WL*w.lab+WE*w.edge+WB*w.bend+4*Math.Max(0,asp-1.2);}
 static W NW(){int n=P.Count,m=F.Count;return new W{px=new double[n],py=new double[n],hx=new double[n],hy=new double[n],c0=new double[m],c1=new double[m],c2=new double[m],c3=new double[m]};}
 static int IP(string r,string n){return F.First(f=>f.r==r).pads.First(p=>P[p].num==n);}
 static int IP2(string q){if(q=="-")return -1;int k=q.LastIndexOf('.');return IP(q.Substring(0,k),q.Substring(k+1));}
 static void Main(string[] A){
  Thread.CurrentThread.CurrentCulture=CultureInfo.InvariantCulture;CultureInfo.DefaultThreadCurrentCulture=CultureInfo.InvariantCulture;
  foreach(var l in File.ReadAllLines(A[0])){var t=l.Split(' ');var q=t.Skip(1).ToArray();
   if(t[0]=="F")F.Add(new Fp{r=t[1],x=D(t[2]),y=D(t[3]),a=int.Parse(t[4]),cy=new[]{D(t[5]),D(t[6]),D(t[7]),D(t[8])}});
   else if(t[0]=="P"){if(!N.Contains(t[2]))N.Add(t[2]);F.Last().pads.Add(P.Count);P.Add(new Pad{f=F.Count-1,num=t[1],net=t[2],n=N.IndexOf(t[2]),x=D(t[3]),y=D(t[4]),hx=D(t[5]),hy=D(t[6])});}
   else if(t[0]=="D")rail.Add(q.Select(IP2).ToArray());else if(t[0]=="S")sig.Add(q.Select(IP2).ToArray());else if(t[0]=="E")exits.Add(q.Select(IP2).ToArray());
   else if(t[0]=="V")viaPads.Add(IP2(t[1]));else if(t[0]=="K")clusters.Add(q.Select(r=>F.FindIndex(f=>f.r==r)).ToArray());}
  string sor=A[1];int essais=int.Parse(A[2]),IT=int.Parse(A[3]),nth=int.Parse(A[4]);WA=D(A[5]);
  var s0=new St{x=F.Select(f=>f.x).ToArray(),y=F.Select(f=>f.y).ToArray(),a=F.Select(f=>f.a).ToArray()};
  var w0=NW();Action<string,St> imp=(nom,s)=>{double c=Cost(s,w0);Console.WriteLine("{0,-22} cout {1,6:F1} | liaisons {2,5:F1} mm, conflits {3}, chevauchement {4:F2}, aire {5:F0} mm2 ({6:F1} x {7:F1}), references {8:F1}",nom,c,w0.len,w0.conf,w0.ov,w0.area,w0.W0,w0.H0,w0.lab);};
  imp("depart",s0);double X=(w0.c0.Min()+w0.c2.Max())/2,Y=(w0.c1.Min()+w0.c3.Max())/2,E0=Math.Max(6,.6*Math.Sqrt(w0.area));
  var res=new Tuple<double,St,string>[essais];var t0=DateTime.Now; // germe = numéro d'essai : résultat reproductible
  Parallel.For(0,essais,new ParallelOptions{MaxDegreeOfParallelism=nth},id=>{var w=NW();var R=new Random((id+1)*7919+13);var s=s0.C();bool alea=id%4!=0;int nf=F.Count;
    if(alea)for(int i=0;i<nf;i++){s.x[i]=X+(R.NextDouble()*2-1)*E0;s.y[i]=Y+(R.NextDouble()*2-1)*E0;s.a[i]=90*R.Next(4);}
    double c=Cost(s,w),bc=c;var bs=s.C();double T0=alea?25:6;
    for(int it=0;it<IT;it++){double fr=(double)it/IT,T=T0*Math.Pow(.04/T0,fr),am=Math.Max(.1,6*Math.Pow(1-fr,2));var o=s.C();double u=R.NextDouble();
     if(u<.55){int i=R.Next(nf);double g=fr>.6?.05:.25;s.x[i]+=Math.Round((R.NextDouble()*2-1)*am/g)*g;s.y[i]+=Math.Round((R.NextDouble()*2-1)*am/g)*g;}
     else if(u<.68){int i=R.Next(nf);s.a[i]=(s.a[i]+90*(1+R.Next(3)))%360;}
     else if(u<.78){int i=R.Next(nf),j=R.Next(nf);double t=s.x[i];s.x[i]=s.x[j];s.x[j]=t;t=s.y[i];s.y[i]=s.y[j];s.y[j]=t;if(R.Next(2)==0){int q=s.a[i];s.a[i]=s.a[j];s.a[j]=q;}}
     else if(u<.86){ // aligner une pastille sur une autre du même net
      if(sig.Count>0){var t=sig[R.Next(sig.Count)];int p=t[R.Next(t.Length)],q=t[R.Next(t.Length)];if(P[p].f!=P[q].f){Cost(s,w);if(R.Next(2)==0)s.x[P[p].f]+=w.px[q]-w.px[p];else s.y[P[p].f]+=w.py[q]-w.py[p];}}}
     else if(clusters.Count>0){var cl=clusters[R.Next(clusters.Count)];if(R.Next(3)>0){double dx=Math.Round((R.NextDouble()*2-1)*am/.05)*.05,dy=Math.Round((R.NextDouble()*2-1)*am/.05)*.05;foreach(int i in cl){s.x[i]+=dx;s.y[i]+=dy;}}
      else{double mx=cl.Average(i=>s.x[i]),my=cl.Average(i=>s.y[i]);foreach(int i in cl){double dx=s.x[i]-mx,dy=s.y[i]-my;s.x[i]=mx+dy;s.y[i]=my-dx;s.a[i]=(s.a[i]+90)%360;}}}
     double n=Cost(s,w);if(n<=c||R.NextDouble()<Math.Exp((c-n)/T)){c=n;if(c<bc){bc=c;bs=s.C();}}else s=o;}
    res[id]=Tuple.Create(bc,bs,(alea?"hasard":"actuel")+" "+(id+1));});
  Console.WriteLine("{0} essais de {1} iterations en {2:F0} s",essais,IT,(DateTime.Now-t0).TotalSeconds);
  var tri=res.OrderBy(r=>r.Item1).ToList();for(int k=0;k<tri.Count;k++){imp(k+" (depart "+tri[k].Item3+")",tri[k].Item2);var s=tri[k].Item2;
   double dx=Math.Round((X-(w0.c0.Min()+w0.c2.Max())/2)/.05)*.05,dy=Math.Round((Y-(w0.c1.Min()+w0.c3.Max())/2)/.05)*.05; // même centre que le bloc d'origine
   using(var o=new StreamWriter(sor+k+".txt")){
    for(int i=0;i<F.Count;i++)o.WriteLine("F {0} {1:F4} {2:F4} {3}",F[i].r,s.x[i]+dx,s.y[i]+dy,s.a[i]);
    for(int i=0;i<w0.nv;i++)o.WriteLine("V {0}.{1} {2:F4} {3:F4}",F[P[viaPads[i]].f].r,P[viaPads[i]].num,w0.vx[i]+dx,w0.vy[i]+dy);}}
 }}
