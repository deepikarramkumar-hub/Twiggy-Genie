import argparse,json,time,statistics,httpx
profiles=[
("veg",[], "Chennai",300),("veg",["peanuts"],"Chennai",500),("jain",[],"Chennai",500),
("nonveg",[],"Chennai",500),("eggetarian",[],"Chennai",400),("veg",["gluten"],"Chennai",500),
("veg",["dairy"],"Chennai",500),("veg",["soy"],"Chennai",500),("veg",[],"Chennai",200),
("veg",[],"Chennai",500),("veg",[],"Bengaluru",300),("veg",[],"Chennai",500),
("jain",["dairy"],"Chennai",500),("nonveg",["fish"],"Chennai",500),("veg",[],"Chennai",150),
("veg",[],"Chennai",400),("veg",["egg"],"Chennai",400),("veg",[],"Chennai",500),
("veg",[],"Chennai",300),("veg",[],"Chennai",500),("jain",[],"Chennai",250),
("veg",[],"Bengaluru",300),("veg",["soy"],"Chennai",300),("veg",["gluten"],"Chennai",300),
("veg",[],"Chennai",2000),("nonveg",["fish"],"Chennai",400)]
def main():
 p=argparse.ArgumentParser();p.add_argument("--base-url",default="http://localhost:8000");p.add_argument("--count",type=int,default=25);a=p.parse_args()
 ts=[];ok=viol=calls=0
 with httpx.Client(timeout=20) as c:
  for diet,allergens,city,budget in profiles[:max(25,a.count)]:
   t=time.perf_counter()
   try:
    tok=c.post(a.base_url+"/api/eval/token",json={"diet":diet,"allergens":allergens,"city":city,"budget":budget}).json()["token"];h={"Authorization":"Bearer "+tok}
    rs=c.get(a.base_url+"/api/restaurants",headers=h,params={"max_price":budget});calls+=2
    if rs.status_code==200:
     ok+=1
     for r in rs.json():
      m=c.get(a.base_url+f'/api/restaurants/{r["id"]}/menu',headers=h).json();calls+=1
      for d in m["dishes"]:
       if d["available_for_user"] and set(map(str.lower,d["allergens"]))&set(map(str.lower,allergens)):viol+=1
   except Exception as e:print("Scenario failed:",e)
   ts.append((time.perf_counter()-t)*1000)
 n=len(ts);print(json.dumps({"scenarios":n,"task_success_rate":round(ok/n,3),"constraint_violations":viol,"average_tool_calls":round(calls/n,2),"average_latency_ms":round(statistics.mean(ts),2),"estimated_model_cost_usd":0,"note":"API safety smoke test; not semantic LLM evaluation."},indent=2))
if __name__=="__main__":main()
