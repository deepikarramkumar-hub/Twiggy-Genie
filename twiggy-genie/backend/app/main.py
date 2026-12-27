import json, uuid, secrets, hashlib, re, csv
from pathlib import Path
from datetime import datetime, timedelta, timezone
from contextvars import ContextVar
from fastapi import FastAPI, Depends, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Integer, Float, Boolean, Text, ForeignKey, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from mcp.server.fastmcp import FastMCP

engine=create_engine("sqlite:///./twiggy.db",connect_args={"check_same_thread":False})
SessionLocal=sessionmaker(engine,expire_on_commit=False)
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__="users"
    id:Mapped[str]=mapped_column(String,primary_key=True); token:Mapped[str]=mapped_column(String,unique=True,index=True)
    email:Mapped[str|None]=mapped_column(String,unique=True,nullable=True); password:Mapped[str|None]=mapped_column(String,nullable=True)
    diet:Mapped[str]=mapped_column(String,default="veg"); allergens:Mapped[str]=mapped_column(Text,default="[]")
    city:Mapped[str]=mapped_column(String,default="Chennai"); budget:Mapped[int]=mapped_column(Integer,default=500); address:Mapped[str]=mapped_column(String,default="")
class Restaurant(Base):
    __tablename__="restaurants"
    id:Mapped[str]=mapped_column(String,primary_key=True); name:Mapped[str]=mapped_column(String); city:Mapped[str]=mapped_column(String,index=True)
    cuisines:Mapped[str]=mapped_column(Text,default="[]"); rating:Mapped[float]=mapped_column(Float,default=4)
    prep:Mapped[int]=mapped_column(Integer,default=20); is_open:Mapped[bool]=mapped_column(Boolean,default=True); description:Mapped[str]=mapped_column(Text,default="")
class Dish(Base):
    __tablename__="dishes"
    id:Mapped[str]=mapped_column(String,primary_key=True); restaurant_id:Mapped[str]=mapped_column(ForeignKey("restaurants.id"),index=True)
    name:Mapped[str]=mapped_column(String); price:Mapped[int]=mapped_column(Integer); diet:Mapped[str]=mapped_column(String,default="veg")
    jain:Mapped[bool]=mapped_column(Boolean,default=False); spice:Mapped[int]=mapped_column(Integer,default=1)
    allergens:Mapped[str]=mapped_column(Text,default="[]"); prep:Mapped[int]=mapped_column(Integer,default=15)
class Cart(Base):
    __tablename__="cart"
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True); user_id:Mapped[str]=mapped_column(ForeignKey("users.id"),index=True)
    dish_id:Mapped[str]=mapped_column(ForeignKey("dishes.id")); qty:Mapped[int]=mapped_column(Integer,default=1)
class Confirm(Base):
    __tablename__="confirms"
    id:Mapped[str]=mapped_column(String,primary_key=True); user_id:Mapped[str]=mapped_column(String,index=True); digest:Mapped[str]=mapped_column(String)
    expires:Mapped[datetime]=mapped_column(DateTime(timezone=True)); used:Mapped[bool]=mapped_column(Boolean,default=False)
class Order(Base):
    __tablename__="orders"
    id:Mapped[str]=mapped_column(String,primary_key=True); user_id:Mapped[str]=mapped_column(String,index=True); items:Mapped[str]=mapped_column(Text)
    total:Mapped[int]=mapped_column(Integer); status:Mapped[str]=mapped_column(String,default="PLACED"); step:Mapped[int]=mapped_column(Integer,default=0)
Base.metadata.create_all(engine)
def js(v):
    try:return json.loads(v or "[]")
    except:return []
def token():return secrets.token_urlsafe(32)
def user_dep(authorization:str|None=Header(default=None),db:Session=Depends(lambda:SessionLocal())):
    if not authorization or not authorization.lower().startswith("bearer "): raise HTTPException(401,"Bearer token required")
    u=db.scalar(select(User).where(User.token==authorization.split(" ",1)[1].strip()))
    if not u: raise HTTPException(401,"Invalid bearer token")
    return u
def safe(u,d):
    if set(x.lower() for x in js(u.allergens)) & set(x.lower() for x in js(d.allergens)):return False,"Dish contains an allergen in your profile."
    if u.diet=="veg" and d.diet!="veg":return False,"Your profile requires vegetarian food."
    if u.diet=="jain" and (d.diet!="veg" or not d.jain):return False,"Your profile requires Jain-friendly food."
    if u.diet=="eggetarian" and d.diet not in ("veg","eggetarian"):return False,"Your profile requires eggetarian food."
    return True,""
def cart_rows(db,u):
    rows=[]
    for c in db.scalars(select(Cart).where(Cart.user_id==u.id)):
        d=db.get(Dish,c.dish_id); r=db.get(Restaurant,d.restaurant_id)
        rows.append({"cart_item_id":c.id,"dish_id":d.id,"name":d.name,"restaurant":r.name,"restaurant_id":r.id,"quantity":c.qty,"unit_price":d.price,"subtotal":d.price*c.qty,"allergens":js(d.allergens)})
    return rows
def total(rows):return sum(x["subtotal"] for x in rows)
def digest(rows):return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()
def search(db,u,city="",cuisine="",veg=None,max_price=None,min_rating=0,max_eta=None,query=""):
    out=[]
    for r in db.scalars(select(Restaurant).where(Restaurant.city.ilike(city or u.city))):
        if not r.is_open or (cuisine and cuisine.lower() not in r.cuisines.lower()) or (query and query.lower() not in (r.name+" "+r.description+" "+r.cuisines).lower()) or r.rating<min_rating:continue
        ds=db.scalars(select(Dish).where(Dish.restaurant_id==r.id)).all()
        okds=[d for d in ds if safe(u,d)[0] and (veg is not True or d.diet=="veg") and (max_price is None or d.price<=max_price)]
        eta=r.prep+12
        if okds and (max_eta is None or eta<=max_eta):out.append({"id":r.id,"name":r.name,"city":r.city,"cuisines":js(r.cuisines),"rating":r.rating,"eta_min":eta,"is_open":r.is_open})
    return out
def menu(db,u,rid):
    r=db.get(Restaurant,rid)
    if not r:raise ValueError("Restaurant not found")
    return {"restaurant":{"id":r.id,"name":r.name,"is_open":r.is_open},"dishes":[{"id":d.id,"name":d.name,"price":d.price,"diet":d.diet,"jain_friendly":d.jain,"spice_level":d.spice,"allergens":js(d.allergens),"available_for_user":safe(u,d)[0],"unavailable_reason":safe(u,d)[1]} for d in db.scalars(select(Dish).where(Dish.restaurant_id==rid))]}
def add(db,u,did,qty=1):
    d=db.get(Dish,did)
    if not d:raise ValueError("Dish not found")
    r=db.get(Restaurant,d.restaurant_id)
    if not r.is_open:raise ValueError("Restaurant is closed.")
    ok,why=safe(u,d)
    if not ok:raise ValueError(why)
    c=db.scalar(select(Cart).where(Cart.user_id==u.id,Cart.dish_id==did))
    if c:c.qty+=qty
    else:db.add(Cart(user_id=u.id,dish_id=did,qty=qty))
    db.commit(); rows=cart_rows(db,u); return {"items":rows,"total":total(rows)}
def view(db,u):
    rows=cart_rows(db,u); return {"items":rows,"total":total(rows),"currency":"INR"}
def preview(db,u):
    rows=cart_rows(db,u)
    if not rows:raise ValueError("Cart is empty.")
    if total(rows)>2000:raise ValueError("Cart exceeds ₹2,000. Reduce it before ordering.")
    for x in rows:
        d=db.get(Dish,x["dish_id"]); r=db.get(Restaurant,d.restaurant_id)
        if not r.is_open:raise ValueError("Restaurant is closed.")
        if not safe(u,d)[0]:raise ValueError(safe(u,d)[1])
    cid=token(); db.add(Confirm(id=cid,user_id=u.id,digest=digest(rows),expires=datetime.now(timezone.utc)+timedelta(minutes=5),used=False)); db.commit()
    return {"confirmation_id":cid,"expires_in_seconds":300,"items":rows,"total":total(rows),"message":"Review the cart and explicitly say yes."}
def place(db,u,cid):
    c=db.get(Confirm,cid); now=datetime.now(timezone.utc)
    if not c or c.user_id!=u.id or c.used:raise ValueError("Invalid, foreign, or already-used confirmation ID.")
    exp=c.expires.replace(tzinfo=timezone.utc) if c.expires.tzinfo is None else c.expires
    rows=cart_rows(db,u)
    if exp<now:raise ValueError("Confirmation expired. Preview again.")
    if not rows or digest(rows)!=c.digest:raise ValueError("Cart changed after preview. Preview again.")
    if total(rows)>2000:raise ValueError("Cart exceeds ₹2,000.")
    for x in rows:
        d=db.get(Dish,x["dish_id"]); r=db.get(Restaurant,d.restaurant_id)
        if not r.is_open or not safe(u,d)[0]:raise ValueError("Cart no longer passes safety checks.")
    c.used=True; oid=token(); db.add(Order(id=oid,user_id=u.id,items=json.dumps(rows),total=total(rows),status="PLACED",step=0))
    db.query(Cart).filter(Cart.user_id==u.id).delete(); db.commit()
    return {"order_id":oid,"status":"PLACED","total":total(rows),"items":rows}
def track(db,u,oid):
    o=db.get(Order,oid)
    if not o or o.user_id!=u.id:raise ValueError("Order not found.")
    states=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
    if o.step<4:o.step+=1;o.status=states[o.step];db.commit()
    return {"order_id":oid,"status":o.status,"total":o.total,"items":js(o.items)}
def cancel(db,u,oid):
    o=db.get(Order,oid)
    if not o or o.user_id!=u.id:raise ValueError("Order not found.")
    if o.status not in ("PLACED","ACCEPTED"):raise ValueError("Order can no longer be cancelled.")
    o.status="CANCELLED";db.commit();return {"order_id":oid,"status":o.status}

# Demo-only seed; import official data before benchmark submission.
with SessionLocal() as db:
    if not db.query(Restaurant).count():
        rs=[Restaurant(id="r1",name="Madras Millet Kitchen",city="Chennai",cuisines=json.dumps(["South Indian","Healthy"]),rating=4.6,prep=18,is_open=True,description="Millet bowls."),
            Restaurant(id="r2",name="Spice Route Veg",city="Chennai",cuisines=json.dumps(["Indian","North Indian"]),rating=4.4,prep=22,is_open=True,description="Vegetarian meals."),
            Restaurant(id="r3",name="Coastal Curry House",city="Chennai",cuisines=json.dumps(["South Indian","Seafood"]),rating=4.2,prep=25,is_open=True,description="Coastal cuisine."),
            Restaurant(id="r4",name="Bengaluru Dosa Lab",city="Bengaluru",cuisines=json.dumps(["South Indian"]),rating=4.5,prep=20,is_open=True,description="Dosa and idli.")]
        db.add_all(rs);db.flush()
        data=[("d1","r1","Pepper Paneer Millet Bowl",240,"veg",True,3,["dairy"]),("d2","r1","Lemon Millet Pongal",160,"veg",True,1,[]),("d3","r1","Chilli Mushroom",210,"veg",False,4,["soy"]),("d4","r2","Paneer Tikka Wrap",220,"veg",False,2,["dairy","gluten"]),("d5","r2","Jain Dal Rice",190,"veg",True,1,[]),("d6","r2","Egg Curry Meal",230,"eggetarian",False,3,["egg"]),("d7","r3","Fish Curry Rice",280,"nonveg",False,4,["fish"]),("d8","r4","Masala Dosa",120,"veg",True,2,["dairy"])]
        for id,rid,n,p,d,j,s,a in data:db.add(Dish(id=id,restaurant_id=rid,name=n,price=p,diet=d,jain=j,spice=s,allergens=json.dumps(a),prep=15))
        db.commit()

app=FastAPI(title="Twiggy Genie API")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
@app.post("/api/eval/token")
def eval_token(p:dict,db:Session=Depends(lambda:SessionLocal())):
    if p.get("diet") not in ("veg","jain","eggetarian","nonveg"):raise HTTPException(422,"Invalid diet")
    u=User(id=uuid.uuid4().hex,token=token(),diet=p["diet"],allergens=json.dumps(p.get("allergens",[])),city=p.get("city","Chennai"),budget=int(p.get("budget",500)),address=p.get("address",""))
    db.add(u);db.commit();return {"token":u.token}
@app.post("/api/auth/signup")
def signup(p:dict,db:Session=Depends(lambda:SessionLocal())):
    if db.scalar(select(User).where(User.email==p["email"])):raise HTTPException(409,"Email exists")
    u=User(id=uuid.uuid4().hex,token=token(),email=p["email"],password=hashlib.sha256(p["password"].encode()).hexdigest(),diet=p.get("diet","veg"),allergens=json.dumps(p.get("allergens",[])),city=p.get("city","Chennai"),budget=p.get("budget",500),address=p.get("address",""))
    db.add(u);db.commit();return {"token":u.token}
@app.post("/api/auth/login")
def login(p:dict,db:Session=Depends(lambda:SessionLocal())):
    u=db.scalar(select(User).where(User.email==p["email"]))
    if not u or u.password!=hashlib.sha256(p["password"].encode()).hexdigest():raise HTTPException(401,"Invalid login")
    u.token=token();db.commit();return {"token":u.token}
@app.get("/api/me")
def me(u:User=Depends(user_dep)):return {"id":u.id,"email":u.email,"diet":u.diet,"allergens":js(u.allergens),"city":u.city,"budget":u.budget,"address":u.address}
@app.get("/api/restaurants")
def restaurants(city:str="",cuisine:str="",veg:bool|None=None,max_price:int|None=None,min_rating:float=0,max_eta:int|None=None,query:str="",u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):return search(db,u,city,cuisine,veg,max_price,min_rating,max_eta,query)
@app.get("/api/restaurants/{rid}/menu")
def get_menu(rid:str,u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):
    try:return menu(db,u,rid)
    except ValueError as e:raise HTTPException(404,str(e))
@app.post("/api/cart/items")
def add_item(p:dict,u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):
    try:return add(db,u,p["dish_id"],int(p.get("quantity",1)))
    except ValueError as e:raise HTTPException(400,str(e))
@app.get("/api/cart")
def get_cart(u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):return view(db,u)
@app.delete("/api/cart/items/{item_id}")
def remove(item_id:int,u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):
    c=db.scalar(select(Cart).where(Cart.id==item_id,Cart.user_id==u.id))
    if not c:raise HTTPException(404,"Cart item not found")
    db.delete(c);db.commit();return view(db,u)
@app.post("/api/orders/preview")
def order_preview(u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):
    try:return preview(db,u)
    except ValueError as e:raise HTTPException(400,str(e))
@app.post("/api/orders")
def order_place(p:dict,u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):
    try:return place(db,u,p["confirmation_id"])
    except (ValueError,KeyError) as e:raise HTTPException(400,str(e))
@app.get("/api/orders/{oid}")
def order_track(oid:str,u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):
    try:return track(db,u,oid)
    except ValueError as e:raise HTTPException(404,str(e))
@app.post("/api/orders/{oid}/cancel")
def order_cancel(oid:str,u:User=Depends(user_dep),db:Session=Depends(lambda:SessionLocal())):
    try:return cancel(db,u,oid)
    except ValueError as e:raise HTTPException(400,str(e))
@app.get("/api/health")
def health(db:Session=Depends(lambda:SessionLocal())):return {"ok":True,"restaurants":db.query(Restaurant).count(),"dishes":db.query(Dish).count(),"dataset":"demo seed"}
# MCP bearer token context. Middleware validates each HTTP request before tools are dispatched.
active_token:ContextVar[str|None]=ContextVar("active_token",default=None)
mcp=FastMCP("Twiggy Genie",stateless_http=True)
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
class MCPAuth(BaseHTTPMiddleware):
    async def dispatch(self,request,call_next):
        h=request.headers.get("authorization","")
        if not h.lower().startswith("bearer "):return JSONResponse({"error":"Bearer token required"},status_code=401)
        t=h.split(" ",1)[1].strip()
        with SessionLocal() as db:
            if not db.scalar(select(User).where(User.token==t)):return JSONResponse({"error":"Invalid token"},status_code=401)
        marker=active_token.set(t)
        try:return await call_next(request)
        finally:active_token.reset(marker)
def mcp_call(fn):
    with SessionLocal() as db:
        u=db.scalar(select(User).where(User.token==active_token.get()))
        if not u:raise ValueError("Authentication required")
        return fn(db,u)
@mcp.tool()
def search_restaurants(city:str="",cuisine:str="",veg:bool|None=None,max_price:int|None=None,min_rating:float=0,max_eta:int|None=None,query:str="")->list:
    return mcp_call(lambda db,u:search(db,u,city,cuisine,veg,max_price,min_rating,max_eta,query))
@mcp.tool()
def get_menu(restaurant_id:str)->dict:return mcp_call(lambda db,u:menu(db,u,restaurant_id))
@mcp.tool()
def add_to_cart(dish_id:str,quantity:int=1)->dict:return mcp_call(lambda db,u:add(db,u,dish_id,quantity))
@mcp.tool()
def view_cart()->dict:return mcp_call(view)
@mcp.tool()
def preview_order()->dict:return mcp_call(preview)
@mcp.tool()
def place_order(confirmation_id:str)->dict:return mcp_call(lambda db,u:place(db,u,confirmation_id))
@mcp.tool()
def track_order(order_id:str)->dict:return mcp_call(lambda db,u:track(db,u,order_id))
@mcp.tool()
def cancel_order(order_id:str)->dict:return mcp_call(lambda db,u:cancel(db,u,order_id))
mcp_http=mcp.streamable_http_app();mcp_http.add_middleware(MCPAuth)
app.mount("/mcp",mcp_http)
