"""Tests on the real All Recipes data, in a temporary folder: your own database is never touched.

Run with:  python test_api.py
"""

import os
import tempfile

os.environ["RECSYS_DATA_DIR"] = tempfile.mkdtemp()
os.environ.pop("CWS_DB", None)

import app as server
import cleaning
import cooking
import db
import food_rules
import seed_data as seed

client = server.app.test_client()


class User:
    """A new account with short helpers for the requests the interface sends."""

    def __init__(self, name, **state):
        account = client.post("/api/register", json={"username": name, "password": "secret123"}).get_json()
        self.id, self.headers = account["user_id"], {"X-Session": account["token"]}
        self.url = f"/api/users/{self.id}"
        if state:
            assert self.save(**state).status_code == 200

    def save(self, **state):
        return client.put(self.url + "/state", headers=self.headers, json=state)

    def get(self, path):
        return client.get(self.url + path, headers=self.headers).get_json()

    def post(self, path, **data):
        return client.post(self.url + path, headers=self.headers, json=data).get_json()


def all_dishes(result):
    return [dish for group in result["groups"].values() for dish in group]


def flags(name):
    return dict(food_rules.flags_for(name))


def test_accounts():
    def register(username, password):
        return client.post("/api/register", json={"username": username, "password": password}).status_code

    assert [register("ab", "secret123"), register("anna", "short"), register("anna", "secret123")] == [400, 400, 201]
    assert register("anna", "secret123") == 409
    assert client.post("/api/login", json={"username": "anna", "password": "wrong-pass"}).status_code == 401
    assert client.post("/api/login", json={"username": "ANNA", "password": "secret123"}).get_json()["token"]


def test_only_the_owner_sees_the_data():
    bert, carla = User("bert"), User("carla")
    assert client.get(bert.url + "/state").status_code == 401
    assert client.get(bert.url + "/state", headers=carla.headers).status_code == 401


def test_state():
    user = User("tester", ing=["Rice", "spaghetti", "asdfgh"], likes=[1, 10**9], plan=[2], mode="hybrid", time=30)
    state = user.get("/state")
    assert state["ing"] == ["rice", "pasta"]  # synonym resolved, unknown word not saved
    assert state["likes"] == [1] and state["plan"] == [2] and state["mode"] == "hybrid"
    assert user.save(mode="magic").status_code == 400


def test_recommendation_groups():
    user = User("dora", ing=["potatoes", "eggs", "onions"], time=30)
    out = user.post("/recommend")
    assert out["groups"]["ready"] and all(not d["missing"] for d in out["groups"]["ready"])
    assert all(1 <= len(d["missing"]) <= 2 for d in out["groups"]["few"])
    assert all(d["time"] and d["time"] <= 30 for d in all_dishes(out)) and out["hidden"]["no_time"] > 0
    n_used = [len(d["have"]) + len(d["missing"]) for d in out["groups"]["ready"]]
    assert n_used == sorted(n_used, key=lambda n: n < 2)  # single ingredients come last
    assert user.get("/summary")["counts"]["recommendation_lists"] == 1


def test_collaborative_filtering():
    def dish(name):
        return int(catalogue.recipe_ids[catalogue.names.index(name)])

    catalogue = server.catalogue()
    butter_chicken = catalogue.row_of[dish("Chicken Makhani (Indian Butter Chicken)")]
    neighbours = {catalogue.names[i] for i in catalogue.neighbours[[butter_chicken]].indices}
    assert {"Naan", "Chicken Tikka Masala"} <= neighbours
    user = User("hanna", ing=["flour", "yogurt", "yeast", "milk", "eggs", "sugar", "butter"], time=600, mode="hybrid")
    before = [d["id"] for d in all_dishes(user.post("/recommend"))]
    user.save(likes=[dish("Chicken Makhani (Indian Butter Chicken)")])
    after = all_dishes(user.post("/recommend"))
    assert [d["id"] for d in after] != before
    assert any("Cooks who liked Chicken Makhani" in d["why"]["short"] for d in after)


def test_what_if():
    user = User("ida", ing=["potatoes", "eggs", "onions"], time=600)
    dish = user.post("/recommend")["groups"]["ready"][0]
    (sentence,) = user.get(f"/recipes/{dish['id']}/what-if")
    removed = sentence.removeprefix("Without ").split(",")[0]
    user.save(ing=[i for i in ["potatoes", "eggs", "onions"] if i != removed])
    now = {d["id"]: d["place"] for d in all_dishes(user.post("/recommend"))}
    assert dish["id"] not in now or now[dish["id"]][1:] in sentence  # the sentence says what really happens
    assert client.get(user.url + "/recipes/1/what-if").status_code == 401


def test_constraint_relaxation():
    user = User("jonas", ing=["tofu"], time=15, maxMiss="0")
    out = user.post("/recommend")
    assert out["total"] == 0 and len(out["relax"]) == 2
    for option in out["relax"]:
        user.save(time=option.get("time", 15), maxMiss=option.get("maxMiss", "0"))
        assert user.post("/recommend")["total"] == option["dishes"]
    user.save(ing=["eggs"], diet="vegan")
    assert user.post("/recommend")["relax"] == []  # never offers to give up the diet


def test_spelling_help():
    def check(name):
        return client.get("/api/ingredients/check", query_string={"name": name}).get_json()

    assert check("chiken") == {"name": None, "suggestions": check("chiken")["suggestions"]}
    assert "chicken" in check("chiken")["suggestions"]
    assert check("curd")["name"] == "yogurt" and check("breadcrumbs")["name"] == "bread crumb"
    everyday = {"lady finger": "okra", "strawberries": "strawberry", "curry leaves": "curry leaf", "palak": "spinach"}
    assert {word: check(word)["name"] for word in everyday} == everyday
    found = client.get("/api/ingredients/search?q=auber").get_json()[0]
    assert (found["name"], found["also"]) == ("eggplant", "aubergine")


def test_recipe_and_shopping_list():
    user = User("emil", ing=["potatoes", "onions"], time=600)
    dish = user.post("/recommend")["groups"]["few"][0]
    user.save(plan=[dish["id"]])
    recipe = user.get(f"/recipes/{dish['id']}")
    assert {i["name"] for i in recipe["ingredients"] if i["status"] == "missing"} == set(dish["missing"])
    item = user.get("/shopping")["aisles"][0]["items"][0]
    shop = user.post("/shopping", action="qty", id=item["id"], qty=200, unit="g")
    assert shop["aisles"][0]["items"][0]["unit"] == "g"
    assert user.post("/shopping", action="toggle", id=item["id"])["bought"] == 1
    user.post("/shopping", action="done")
    assert item["name"] in user.get("/state")["ing"]


def test_allergies_and_avoid():
    user = User("fatma", ing=["eggs", "rice", "chicken", "onions", "cheese"], time=600, mode="hybrid", likes=[3])
    before = user.post("/recommend")
    user.save(allergies=["milk"], avoid=["pork", "alcohol"])
    after = user.post("/recommend")
    assert after["total"] + after["hidden"]["avoid"] == before["total"]
    assert not any(
        flags(db.normalize_name(i)).get("v:pork") for d in all_dishes(after) for i in d["have"] + d["missing"]
    )
    assert all("Milk" in [a["label"] for a in d["allergens"]] for d in all_dishes(after) if "cheese" in d["have"])
    user.save(hideAllergens="1")
    assert all(not d["allergens"] for d in all_dishes(user.post("/recommend")))
    assert user.save(allergies=["gold"]).status_code == 400


def test_something_new_and_likes():
    user = User("gina", ing=["potatoes", "eggs", "onions", "rice", "chicken"], time=600)

    def ready():
        return [d["id"] for d in user.post("/recommend")["groups"]["ready"]]

    first = ready()[0]
    assert user.post("/cooked", recipe_id=first)["cooked_days"] == 0
    assert ready()[0] != first
    user.post("/cooked", recipe_id=first, on=False)
    assert ready()[0] == first
    user.save(likes=[first])
    assert [d["id"] for d in user.get("/likes")] == [first]


def test_guest_is_deleted():
    guest = client.post("/api/guest").get_json()
    client.post("/api/logout", headers={"X-Session": guest["token"]})
    conn = db.connect()
    assert conn.execute("SELECT COUNT(*) FROM users WHERE user_id = ?", (guest["user_id"],)).fetchone()[0] == 0
    conn.close()


def test_food_rules():
    assert flags("feta cheese")["a:milk"] == 2 and "a:milk" not in flags("coconut milk")
    assert "a:tree_nuts" not in flags("ground nutmeg") and "a:eggs" not in flags("eggplant")
    assert flags("soy sauce")["a:gluten"] == 2 and "a:gluten" not in flags("corn tortilla")
    assert flags("bacon")["v:pork"] == 2 and "v:pork" not in flags("turkey bacon")
    assert "v:alcohol" not in flags("red wine vinegar")
    assert food_rules.diet_of(["rice", "tofu", "peanut butter"]) == "vegan"
    assert food_rules.diet_of(["egg", "onion"]) == "vegetarian"
    assert food_rules.diet_of(["cod fillet"]) == food_rules.diet_of(["onion", "baby back rib"]) == "any"


def test_ingredient_knowledge():
    def covers(general, specific):
        return db.covers(general, specific, seed.DESCRIPTORS, seed.CUTS, seed.FALSE_FRIENDS)

    assert covers("rice", "long grain white rice") and covers("chicken", "boneless chicken breast half")
    assert not covers("pepper", "green bell pepper") and not covers("onion", "green onion")


def test_cleaning():
    names = {"bread crumb": 9, "breadcrumb": 2, "tomatoe": 1, "tomato": 5, "85% lean beef": 1, "90% lean beef": 1}
    assert cleaning.canonical_names(names) == {"breadcrumb": "bread crumb", "tomatoe": "tomato"}
    assert cleaning.estimated_minutes(["Fry for 5 minutes.", "Bake 20 to 25 minutes."]) == 45
    assert cleaning.estimated_minutes(["Mix well."]) is None and cleaning.given_minutes(42635) is None


def test_cooking_steps():
    step = cooking.parse_step(
        "In a large skillet, cook the onions over medium heat until soft, 8 to 10 minutes. "
        "Stir in the rice. Bake at 350 degrees F.",
        ["onions", "rice", "salt"],
    )
    assert (step["title"], step["minutes"], step["heat"]) == ("Cook the onions", 10, "Medium heat")
    assert step["uses"] == ["onions", "rice"] and "175 °C" in step["parts"][2]


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("passed", name)
