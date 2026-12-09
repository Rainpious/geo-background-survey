"""Draw the supplied point(s), line or boundary on a local metric map. No synthetic flight lines."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from fonts import cjk_font
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from datetime import datetime, timezone
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np
import rasterio
from pyproj import CRS, Transformer
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from shapely.geometry import shape
from shapely.ops import transform
from render_raster_maps import terrain

ROOT=Path(__file__).resolve().parents[1]
def read(p): return json.loads(p.read_text(encoding="utf-8-sig"))
def save(p,data): p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
def spatial(p):
    target=shape(read(p/"gis/target.geojson")["geometry"])
    window=shape(read(p/"gis/search_area.geojson")["geometry"])
    lon,lat=target.centroid.coords[0]
    crs=CRS.from_proj4(f"+proj=aeqd +lon_0={lon} +lat_0={lat} +datum=WGS84 +units=m")
    fw=Transformer.from_crs(4326,crs,always_xy=True).transform
    x0,y0,x1,y1=transform(fw,window).bounds
    half=max(x1-x0,y1-y0)/2*1.12
    return target,crs,fw,half,((x0+x1)/2,(y0+y1)/2)

def download_roads(project,bbox):
    west,south,east,north=bbox
    if east-west>2 or north-south>2: raise ValueError("Split this regional OSM query or use a regional extract")
    area=f"({south:.6f},{west:.6f},{north:.6f},{east:.6f})"
    q=('[out:json][timeout:50];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|service|track)$"]'+area+
       ';node["place"~"^(city|town|village|hamlet)$"]'+area+';);out tags geom;')
    folder=project/"originals"; path=folder/"osm_roads_places.json"
    if path.exists(): raise ValueError("OSM file exists; reuse via --roads or choose a separate project")
    errors=[]
    for base in ["https://overpass-api.de/api/interpreter","https://overpass.private.coffee/api/interpreter"]:
        url=base+"?"+urlencode({"data":q})
        try:
            with urlopen(Request(url,headers={"User-Agent":"GeoBackgroundKit/1.0"}),timeout=70) as rep:
                raw=rep.read()
            data=json.loads(raw)
            if data.get("remark") or not isinstance(data.get("elements"),list):raise ValueError("Incomplete Overpass response")
            save(folder/"osm_query.json",{"endpoint":base,"query":q,"bbox":bbox,"utc":datetime.now(timezone.utc).isoformat(),"sha256":hashlib.sha256(raw).hexdigest(),"attribution":"© OpenStreetMap contributors, ODbL"})
            path.write_bytes(raw);return path
        except Exception as exc:errors.append(str(exc))
    # The OSM map endpoint returns full nodes and ways for small rectangles.
    # Preserve its XML as the original, then convert only the needed features.
    if (east-west)*(north-south)<=0.05:
        import xml.etree.ElementTree as ET
        url="https://api.openstreetmap.org/api/0.6/map?"+urlencode({"bbox":",".join(f"{v:.7f}" for v in bbox)})
        try:
            with urlopen(Request(url,headers={"User-Agent":"GeoBackgroundKit/1.0 (local geological map preparation)"}),timeout=45) as rep:
                xml=rep.read()
            root=ET.fromstring(xml)
            if root.tag!="osm":raise ValueError("Not an OSM XML dataset")
            nodes={};items=[]
            for node in root.findall("node"):
                pos={"lon":float(node.get("lon")),"lat":float(node.get("lat"))}
                nodes[node.get("id")]=pos
                tags={v.get("k"):v.get("v") for v in node.findall("tag")}
                if tags.get("place") and tags.get("name"):items.append(dict(type="node",id=node.get("id"),tags=tags,**pos))
            for way in root.findall("way"):
                tags={v.get("k"):v.get("v") for v in way.findall("tag")}
                if tags.get("highway"):
                    pts=[nodes[n.get("ref")] for n in way.findall("nd")]
                    items.append(dict(type="way",id=way.get("id"),tags=tags,geometry=pts))
            (folder/"osm_map.xml").write_bytes(xml)
            save(path,{"elements":items})
            save(folder/"osm_query.json",{"endpoint":url,"bbox":bbox,"utc":datetime.now(timezone.utc).isoformat(),"sha256_original_xml":hashlib.sha256(xml).hexdigest(),"derived_json":path.name,"earlier_attempts":errors,"attribution":"© OpenStreetMap contributors, ODbL"})
            return path
        except Exception as exc:errors.append(str(exc))
    raise RuntimeError("OSM unavailable: "+" / ".join(errors))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project",type=Path,required=True)
    ap.add_argument("--dem",type=Path,nargs="+")
    ap.add_argument("--roads",type=Path)
    ap.add_argument("--fetch-roads",action="store_true")
    ap.add_argument("--list-bounds",action="store_true")
    ap.add_argument("--name",default="目标区")
    ap.add_argument("--out",default="location.png")
    a=ap.parse_args();p=a.project.resolve()
    target,crs,fw,half,(cx,cy)=spatial(p)
    inverse=Transformer.from_crs(crs,4326,always_xy=True)
    def extent(h):return (cx-h,cy-h,cx+h,cy+h)
    bbox=inverse.transform_bounds(*extent(half*3),densify_pts=41)
    if bbox[0]>=bbox[2]:raise ValueError("Split the geographic extent at the dateline")
    if a.list_bounds:
        print(" ".join(f"{v:.7f}" for v in bbox));return
    roads=download_roads(p,bbox) if a.fetch_roads else a.roads
    elements=read(roads)["elements"] if roads else []
    font=cjk_font();font_manager.fontManager.addfont(str(font))
    plt.rcParams["font.family"]=font_manager.FontProperties(fname=str(font)).get_name()
    palette=read(ROOT/"styles/dehua-traffic-bluegray-profile-v1.0.json")["roles"]
    ink=lambda k:palette[k]["hex"]
    fig,axes=plt.subplots(1,2,figsize=(12,6))
    audit={"target":target.geom_type,"display_crs":crs.to_string(),"geographic_bounds":bbox,"dem":[x.name for x in a.dem or []],"roads":roads.name if roads else None,"panels":[]}
    if a.dem:
        for f in a.dem:
            with rasterio.open(f) as ds:
                if ds.crs is None:raise ValueError("DEM missing CRS: "+str(f))
    tgt=transform(fw,target)
    for ax,h,label in zip(axes,[half*3,half],["区域位置","近区位置"]):
        l,b,rr,t=extent(h);row={"name":label}; ax.set(xlim=(l,rr),ylim=(b,t),aspect="equal",title=label)
        if a.dem:
            size=580;aff=from_bounds(l,b,rr,t,size,size)
            z=np.full((size,size),np.nan,np.float32)
            for f in a.dem:
                one=np.full_like(z,np.nan)
                with rasterio.open(f) as ds:
                    reproject(rasterio.band(ds,1),one,src_nodata=ds.nodata,dst_transform=aff,dst_crs=crs,dst_nodata=np.nan,resampling=Resampling.bilinear)
                    one=one*ds.scales[0]+ds.offsets[0]
                valid=np.isfinite(one)&~np.isfinite(z);z[valid]=one[valid]
            rgba,mapper,meta=terrain(z,ROOT/"styles/defaults.json",2*h/size,2*h/size)
            ax.imshow(rgba,extent=(l,rr,b,t),origin="upper")
            cb=fig.colorbar(mapper,ax=ax,orientation="horizontal",fraction=.045,pad=.03);cb.set_label("地表高程 (m)")
            row.update(elevation_m=meta["range_m"],valid_display_fraction=float(np.isfinite(z).mean()),display_pixel_m=2*h/size)
        places=[];drawn=0
        for obj in elements:
            tags=obj.get("tags",{})
            if "highway" in tags and obj.get("geometry"):
                pts=[(v["lon"],v["lat"]) for v in obj["geometry"] if v]
                if len(pts)<2:continue
                xs,ys=fw(*zip(*pts))
                if max(xs)<l or min(xs)>rr or max(ys)<b or min(ys)>t:continue
                major=tags["highway"] in ["motorway","trunk","primary","secondary"]
                ax.plot(xs,ys,color=ink("main_road" if major else "other_road"),lw=1.2 if major else .5);drawn+=1
            elif obj.get("type")=="node" and tags.get("place") and tags.get("name"):
                x,y=fw(obj["lon"],obj["lat"])
                if l<x<rr and b<y<t:places.append((tags["place"],tags["name"],x,y))
        used=[]
        for _,name,x,y in sorted(places,key=lambda v:({"city":0,"town":1,"village":2}.get(v[0],3),v[1])):
            if any(math.hypot(x-u,y-v)<.29*h for u,v in used):continue
            ax.plot(x,y,'o',ms=2,color=ink("label"));ax.annotate(name,(x,y),xytext=(2,3),textcoords="offset points",fontsize=7,clip_on=True);used.append((x,y))
            if len(used)>=8:break
        for g in getattr(tgt,"geoms",[tgt]):
            if g.geom_type=="Point":ax.scatter(g.x,g.y,s=42,c=ink("survey_edge"),edgecolors="white",zorder=7)
            else:
                xx,yy=(g.exterior if g.geom_type=="Polygon" else g).xy;ax.plot(xx,yy,color=ink("survey_edge"),lw=2,zorder=7)
        length=10**math.floor(math.log10(h*.45));length=max(k*length for k in [1,2,5] if k*length<=h*.45)
        ax.plot([l+h*.10,l+h*.10+length],[b+h*.11]*2,color="black",lw=2)
        ax.text(l+h*.1,b+h*.14,f"{length/1000:g} km",fontsize=8)
        ax.text(.95,.96,"N\n↑",transform=ax.transAxes,ha="center",va="top")
        ax.set_xticks([]);ax.set_yticks([]);row.update(roads=drawn,labelled_places=len(used));audit["panels"].append(row)
    frame=Rectangle((cx-half,cy-half),2*half,2*half,fill=False,linestyle="--",edgecolor=ink("inset_extent"),linewidth=1)
    axes[0].add_patch(frame)
    actual_roads=any(x["roads"] for x in audit["panels"])
    fig.suptitle(a.name+" · "+("交通位置" if actual_roads else "位置与地形" if a.dem else "坐标位置"))
    dots=target.geom_type in ("Point","MultiPoint")
    key=[Line2D([],[],color=ink("survey_edge"),marker="o" if dots else None,linestyle="None" if dots else "-",label="给定点" if dots else "给定线路" if target.geom_type=="LineString" else "给定范围"),
         Line2D([],[],color=ink("inset_extent"),linestyle="--",label="近区图框")]
    if actual_roads:
        key.extend([Line2D([],[],color=ink("main_road"),label="主要道路"),Line2D([],[],color=ink("other_road"),label="其他道路")])
    fig.legend(handles=key,loc="lower center",bbox_to_anchor=(.5,.064),ncol=len(key),frameon=False)
    fig.text(.05,.033,("道路与地名：© OpenStreetMap contributors   " if roads else "")+("地形：输入数值 DEM，见来源台账" if a.dem else ""),fontsize=8)
    fig.subplots_adjust(left=.03,right=.97,bottom=.19,top=.89,wspace=.08)
    dest=p/"figures"/a.out
    fig.savefig(dest,dpi=175);plt.close(fig);save(dest.with_suffix(".json"),audit)
    print(dest)

if __name__=="__main__":main()

