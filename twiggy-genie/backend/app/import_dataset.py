"""Basic JSON/CSV loader. Put official restaurants/dishes files in ../data and adjust aliases if needed."""
import json,csv,re,uuid
from pathlib import Path
from sqlalchemy import select
from app.main import SessionLocal,Restaurant,Dish
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/"data"
def norm(x):return re.sub(r"[^a-z0-9]","",str(x).lower())
def pick(o,*keys,default=None):
    m={norm(k):v for k,v in o.items()}
    return next((m[norm(k)] for k in keys if norm(k) in m and m[norm(k)] not in ("",None)),default)
def rows(p):
    if p.suffix==".json":
        x=json.loads(p.read_text(encoding="utf-8-sig"))
        if isinstance(x,dict):
            for k in ("restaurants","dishes","data","items"):
                if isinstance(x.get(k),list):return x[k]
        return x if isinstance(x,list) else []
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def arr(x):
    if isinstance(x,list):return x
    try:return json.loads(x)
    except:return [v.strip() for v in str(x or "").split(",") if v.strip()]
def main():
    fs=list(DATA.glob("*.json"))+list(DATA.glob("*.csv")); rr=[];dd=[]
    for f in fs:
        x=rows(f)
        if "restaurant" in f.name.lower():rr+=x
        elif "dish" in f.name.lower() or "menu" in f.name.lower():dd+=x
    with SessionLocal() as db:
        for x in rr:
            i=str(pick(x,"id","restaurant_id","restaurantId",default=uuid.uuid4().hex))
            db.merge(Restaurant(id=i,name=str(pick(x,"name","restaurant_name",default="Restaurant")),city=str(pick(x,"city",default="Chennai")),cuisines=json.dumps(arr(pick(x,"cuisines","cuisine",default=[]))),rating=float(pick(x,"rating",default=4)),prep=int(float(pick(x,"prep_time","delivery_time",default=20))),is_open=str(pick(x,"is_open","open",default="true")).lower() not in ("false","0","closed"),description=str(pick(x,"description",default=""))))
        db.flush()
        for x in dd:
            rid=str(pick(x,"restaurant_id","restaurantId",default=""))
            if not db.get(Restaurant,rid):continue
            did=str(pick(x,"id","dish_id",default=uuid.uuid4().hex));diet=str(pick(x,"diet","food_type","type",default="veg")).lower()
            if diet in ("vegetarian","veggie"):diet="veg"
            if diet not in ("veg","nonveg","eggetarian"):diet="nonveg" if "non" in diet else "veg"
            db.merge(Dish(id=did,restaurant_id=rid,name=str(pick(x,"name","dish_name",default="Dish")),price=int(float(pick(x,"price",default=0))),diet=diet,jain=str(pick(x,"jain_friendly","jain",default="false")).lower() in ("true","1","yes"),spice=int(float(pick(x,"spice_level","spice",default=1))),allergens=json.dumps(arr(pick(x,"allergens",default=[]))),prep=int(float(pick(x,"prep_time",default=15)))))
        db.commit()
    print("Imported",len(rr),"restaurants and",len(dd),"dish rows; check /api/health.")
if __name__=="__main__":main()
