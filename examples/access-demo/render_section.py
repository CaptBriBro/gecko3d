import cadquery as cq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.geometry import Polygon
from shapely.ops import unary_union
from matplotlib.path import Path
from matplotlib.patches import PathPatch
from forma.cad.access import AccessKernel as K
from forma.domain.access import PortalSettings
p,_=K.portal(PortalSettings());a,b=map(K.shape,p)
slab=cq.Workplane('XY',origin=(0,0,15.99)).rect(250,250).extrude(.02).val()
fig,axs=plt.subplots(1,2,figsize=(11,4.8),dpi=150,facecolor='#182731')
fig.text(.045,.92,'Sezione orizzontale del portale',color='#eaf1f5',fontsize=23,weight='bold');fig.text(.045,.855,'Taglio CAD a Z = 16 mm · il passaggio resta libero fra le due cavità',color='#b5c9d6',fontsize=11)
for ax,delta,title in zip(axs,[15,0],['Prima dell’innesto','Innesto completo']):
    ax.set_facecolor('#182731')
    for solid,col in [(a,'#64c8b3'),(b.translate((delta,0,0)),'#9cbce3')]:
        cut=solid.intersect(slab);v,t=cut.tessellate(.03,.1);v=[q.toTuple() for q in v];polys=[]
        for tri in t:
            poly=Polygon([v[i][:2] for i in tri]);
            if poly.area>1e-8:polys.append(poly)
        union=unary_union(polys)
        for geom in (union.geoms if union.geom_type=='MultiPolygon' else [union]):
            verts=[];codes=[]
            from shapely.geometry.polygon import orient
            geom=orient(geom,sign=1)
            for ring in [geom.exterior,*geom.interiors]:
                coords=list(ring.coords);verts.extend(coords);codes.extend([Path.MOVETO]+[Path.LINETO]*(len(coords)-2)+[Path.CLOSEPOLY])
            ax.add_patch(PathPatch(Path(verts,codes),facecolor=col,edgecolor='#d9e7ee',linewidth=.75))
    ax.set_xlim(-49,60);ax.set_ylim(-28,28);ax.set_aspect('equal');ax.set_axis_off();ax.set_title(title,color='#eaf1f5',fontsize=12,pad=8)
    if delta==0:
        ax.annotate('',xy=(12,0),xytext=(-12,0),arrowprops={'arrowstyle':'<->','color':'#f1cb85','lw':1.7});ax.text(0,3,'Passaggio',color='#f1cb85',ha='center',fontsize=9)
        ax.annotate('',xy=(16,12),xytext=(16,-12),arrowprops={'arrowstyle':'<->','color':'#f1cb85','lw':1.2});ax.text(18,0,'24 mm',color='#f1cb85',fontsize=9,va='center')
fig.subplots_adjust(left=.04,right=.98,bottom=.15,top=.76,wspace=.07)
fig.text(.05,.06,'Scatola A · maschio',color='#64c8b3',weight='bold');fig.text(.34,.06,'Scatola B · femmina',color='#9cbce3',weight='bold');fig.text(.95,.06,'Sezione ottenuta dai solidi B-rep',ha='right',color='#b5c9d6',fontsize=9)
fig.savefig('examples/access-demo/portal-section.png',facecolor=fig.get_facecolor())
