def test_safety_logic_smoke():
    # Run the full service smoke suite with eval_runner after starting the API.
    from app.main import safe,User,Dish
    u=User(id="u",token="t",diet="veg",allergens='["peanuts"]',city="Chennai",budget=500)
    ok=Dish(id="d",restaurant_id="r",name="bad",price=100,diet="nonveg",allergens='["peanuts"]')
    assert safe(u,ok)[0] is False
