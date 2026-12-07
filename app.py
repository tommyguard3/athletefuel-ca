import json
import random
import requests
import pandas as pd
import streamlit as st
from recipes_db import STARTER_RECIPES

st.set_page_config(
    page_title="AthleteFuel CA | Multi-Sport Meal Planner",
    page_icon="🏊",
    layout="wide"
)

# --- DEFAULT ATHLETE PROFILE ---
DEFAULT_PROFILE = {
    "name": "Athlete",
    "age": 16,
    "sex": "Male",
    "weight_lbs": 160.0,
    "height_cm": 178.0,
    "primary_sport": "Competitive Swimming",
    "secondary_sport": "Baseball",
    "goal": "Maintain & Fuel Growth",
    "allergies": [],
    "dislikes": ["mushrooms", "olives"],
    "favorites": ["chicken", "rice", "banana", "pasta"],
    "complexity": "Any",
    "units": "Metric (g / mL)"
}

DAYS_OF_WEEK = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
]

DEFAULT_SCHEDULE = {
    "Monday": [{"sport": "Swimming", "minutes": 90, "intensity": "High / Intervals"}],
    "Tuesday": [{"sport": "Baseball", "minutes": 90, "intensity": "Moderate Practice"}],
    "Wednesday": [{"sport": "Swimming", "minutes": 90, "intensity": "High / Intervals"}],
    "Thursday": [{"sport": "Strength / Lift", "minutes": 60, "intensity": "Moderate Practice"}],
    "Friday": [{"sport": "Swimming", "minutes": 75, "intensity": "Light / Technical"}],
    "Saturday": [
        {"sport": "Swimming", "minutes": 120, "intensity": "Competition / Tournament"},
        {"sport": "Baseball", "minutes": 90, "intensity": "Moderate Practice"}
    ],
    "Sunday": [{"sport": "Rest / Active Recovery", "minutes": 0, "intensity": "Rest"}]
}

# --- SESSION STATE INITIALIZATION ---
if "profile" not in st.session_state:
    st.session_state.profile = DEFAULT_PROFILE.copy()
if "schedule" not in st.session_state:
    st.session_state.schedule = {
        day: [dict(s) for s in sessions] for day, sessions in DEFAULT_SCHEDULE.items()
    }
if "custom_recipes" not in st.session_state:
    st.session_state.custom_recipes = []
if "weekly_plan" not in st.session_state:
    st.session_state.weekly_plan = None


# --- NUTRITION MATH ENGINE ---
def calculate_daily_targets(profile, day_sessions):
    """Calculates age/sex-adjusted BMR, youth growth allowance, and workout energy needs."""
    weight_kg = float(profile.get("weight_lbs", 150.0)) * 0.453592
    height_cm = float(profile.get("height_cm", 170.0))
    age = int(profile.get("age", 16))
    sex = profile.get("sex", "Male")

    # Mifflin-St Jeor base BMR
    if sex == "Male":
        bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) + 5.0
    else:
        bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) - 161.0

    # Non-exercise baseline + youth growth buffer (ages <= 18)
    growth_multiplier = 1.42 if age <= 18 else 1.32
    base_calories = bmr * growth_multiplier

    # Sport-specific calorie burn per minute per kg
    burn_rates = {
        "Swimming": 0.145,
        "Baseball": 0.085,
        "Strength / Lift": 0.095,
        "Conditioning / Run": 0.140,
        "Other Sport": 0.100,
        "Rest / Active Recovery": 0.0
    }
    intensity_mult = {
        "Rest": 0.0,
        "Light / Technical": 0.80,
        "Moderate Practice": 1.00,
        "High / Intervals": 1.25,
        "Competition / Tournament": 1.35
    }

    workout_cals = 0.0
    total_minutes = 0
    is_comp_day = False
    has_double_header = len([s for s in day_sessions if s["minutes"] > 0]) >= 2

    for sess in day_sessions:
        mins = int(sess.get("minutes", 0))
        sport = sess.get("sport", "Rest / Active Recovery")
        intensity = sess.get("intensity", "Moderate Practice")
        if mins > 0 and sport != "Rest / Active Recovery":
            total_minutes += mins
            rate = burn_rates.get(sport, 0.10)
            mult = intensity_mult.get(intensity, 1.0)
            workout_cals += rate * weight_kg * mins * mult
            if intensity == "Competition / Tournament":
                is_comp_day = True

    goal = profile.get("goal", "Maintain & Fuel Growth")
    goal_adj = 0.0
    if goal == "Lean Muscle / Weight Gain":
        goal_adj = 300.0
    elif goal == "Gentle Leaning (Adults Only)" and age >= 18:
        goal_adj = -250.0

    target_cals = round(base_calories + workout_cals + goal_adj)

    # Dynamic Macronutrient Periodization
    protein_g = round(weight_kg * (1.8 if total_minutes >= 60 else 1.6))

    if is_comp_day or total_minutes >= 110:
        carb_factor = 6.5
    elif total_minutes >= 60:
        carb_factor = 5.2
    elif total_minutes > 0:
        carb_factor = 4.2
    else:
        carb_factor = 3.2

    carbs_g = round(weight_kg * carb_factor)
    remaining_cals = max(target_cals - (protein_g * 4) - (carbs_g * 4), target_cals * 0.20)
    fat_g = round(remaining_cals / 9.0)

    # Generate Sports Nutritionist Daily Rationale
    reasons = []
    if age <= 18:
        reasons.append("Includes an adolescent growth & bone-development energy buffer.")
    if is_comp_day:
        reasons.append("Competition Day: Elevated carbohydrates to maximize glycogen stores and prevent late-game/late-meet fatigue.")
    elif total_minutes >= 90:
        reasons.append("High-Volume Training: Boosted carbs for endurance recovery and ~1.8g/kg protein for muscle repair.")
    elif total_minutes == 0:
        reasons.append("Recovery Day: Trimmed starchy carbs while keeping protein high to rebuild tissue.")
    else:
        reasons.append("Moderate Training: Balanced fuel for steady blood sugar, focus, and recovery.")

    if has_double_header:
        reasons.append("Double-Session Alert: Added an extra recovery snack to bridge back-to-back workouts.")
    if sex == "Female":
        reasons.append("Prioritizes iron- and calcium-rich whole foods to support female athlete endurance and bone health.")

    return {
        "calories": target_cals,
        "protein": protein_g,
        "carbs": carbs_g,
        "fat": fat_g,
        "total_minutes": total_minutes,
        "is_comp_day": is_comp_day,
        "has_double_header": has_double_header,
        "rationale": " ".join(reasons)
    }


def format_amount(grams, item_name, unit_system):
    """Converts gram amounts into user-friendly kitchen units when requested."""
    grams = round(grams)
    if unit_system == "Metric (g / mL)":
        liquids = ["milk", "beverage", "sauce", "dressing", "oil", "syrup", "honey"]
        unit = "mL" if any(liq in item_name.lower() for liq in liquids) else "g"
        return f"{grams} {unit}"

    # Kitchen / Imperial approximate conversions
    oz = grams / 28.35
    if any(k in item_name.lower() for k in ["milk", "beverage", "oats", "rice", "pasta", "yogurt", "berries", "beans"]):
        cups = grams / 240.0 if "milk" in item_name.lower() or "beverage" in item_name.lower() else grams / 160.0
        return f"{cups:.1f} cups ({oz:.1f} oz)"
    if grams <= 35:
        tbsp = max(0.5, round((grams / 15.0) * 2) / 2)
        return f"{tbsp:g} tbsp"
    return f"{oz:.1f} oz"
# --- MEAL PLAN GENERATOR & API HELPERS ---
def filter_recipes(recipes, profile, meal_type, is_comp_day=False):
    """Filters by allergies, cooking complexity, and scores by favorites/dislikes."""
    allergies = [a.lower().strip() for a in profile.get("allergies", [])]
    dislikes = [d.lower().strip() for d in profile.get("dislikes", [])]
    favorites = [f.lower().strip() for f in profile.get("favorites", [])]
    pref_complexity = profile.get("complexity", "Any")

    candidates = []
    for r in recipes:
        if r.get("meal_type") != meal_type:
            continue

        # Hard exclusion: Allergies / Dietary Restrictions
        r_allergens = [al.lower() for al in r.get("allergens", [])]
        r_ingredients_text = " ".join([ing["item"].lower() for ing in r.get("ingredients", [])])
        if any(a in r_allergens or a in r_ingredients_text for a in allergies):
            continue

        # Cooking complexity preference
        if pref_complexity != "Any" and r.get("complexity") != pref_complexity:
            continue

        # Weight scoring: boost favorites, penalize dislikes
        score = 10.0
        if any(fav in r_ingredients_text or fav in r["name"].lower() for fav in favorites):
            score += 8.0
        if any(dis in r_ingredients_text or dis in r["name"].lower() for dis in dislikes):
            score -= 7.0
        if is_comp_day and "competition" in r.get("sport_tags", []):
            score += 5.0

        candidates.append((max(score, 1.0), r))

    # Fallback if strict complexity filter returns zero matches
    if not candidates and pref_complexity != "Any":
        relaxed_profile = profile.copy()
        relaxed_profile["complexity"] = "Any"
        return filter_recipes(recipes, relaxed_profile, meal_type, is_comp_day)

    return candidates


def generate_weekly_plan(profile, schedule, all_recipes):
    """Builds a 7-day meal plan scaled to daily calorie targets + shopping list."""
    weekly_output = {}
    shopping_totals = {}

    for day in DAYS_OF_WEEK:
        sessions = schedule.get(day, [])
        targets = calculate_daily_targets(profile, sessions)
        target_cals = targets["calories"]

        # Allocate daily calorie budget across meals
        if targets["has_double_header"] or targets["total_minutes"] >= 90:
            splits = {"Breakfast": 0.25, "Lunch": 0.28, "Dinner": 0.30, "Snack": 0.17}
            num_snacks = 2
        else:
            splits = {"Breakfast": 0.26, "Lunch": 0.30, "Dinner": 0.32, "Snack": 0.12}
            num_snacks = 1

        day_meals = []
        used_names = set()

        for m_type in ["Breakfast", "Lunch", "Dinner", "Snack"]:
            count = num_snacks if m_type == "Snack" else 1
            for _ in range(count):
                pool = filter_recipes(all_recipes, profile, m_type, targets["is_comp_day"])
                if not pool:
                    continue
                # Avoid repeating the exact same snack twice in one day if alternatives exist
                filtered_pool = [p for p in pool if p[1]["name"] not in used_names] or pool
                weights = [p[0] for p in filtered_pool]
                chosen = random.choices([p[1] for p in filtered_pool], weights=weights, k=1)[0]
                used_names.add(chosen["name"])

                meal_cal_budget = (target_cals * splits[m_type]) / count
                base_cals = max(float(chosen.get("base_calories", 500)), 100.0)
                scale = round(min(max(meal_cal_budget / base_cals, 0.6), 2.2), 2)

                scaled_ingredients = []
                for ing in chosen.get("ingredients", []):
                    scaled_g = ing["grams"] * scale
                    scaled_ingredients.append({
                        "item": ing["item"],
                        "grams": scaled_g,
                        "aisle": ing.get("aisle", "Other")
                    })
                    key = (ing["item"], ing.get("aisle", "Other"))
                    shopping_totals[key] = shopping_totals.get(key, 0.0) + scaled_g

                day_meals.append({
                    "slot": m_type,
                    "name": chosen["name"],
                    "scale": scale,
                    "calories": round(base_cals * scale),
                    "protein": round(chosen.get("base_protein", 0) * scale),
                    "carbs": round(chosen.get("base_carbs", 0) * scale),
                    "fat": round(chosen.get("base_fat", 0) * scale),
                    "complexity": chosen.get("complexity", "Quick (<20 min)"),
                    "ingredients": scaled_ingredients,
                    "instructions": chosen.get("instructions", "")
                })

        weekly_output[day] = {"targets": targets, "meals": day_meals}

    return weekly_output, shopping_totals


def search_themealdb(ingredient_query):
    """Fetches fresh recipes from free TheMealDB API by ingredient."""
    try:
        url = f"https://themealdb.com{ingredient_query.strip()}"
        resp = requests.get(url, timeout=6)
        data = resp.json()
        meals = data.get("meals") or []
        detailed = []
        for m in meals[:6]:
            d_resp = requests.get(
                f"https://themealdb.com{m['idMeal']}",
                timeout=6
            ).json()
            if d_resp.get("meals"):
                detailed.append(d_resp["meals"][0])
        return detailed
    except Exception:
        return []


def search_openfoodfacts_canada(query):
    """Searches Canadian packaged foods/snacks on Open Food Facts."""
    try:
        url = "https://openfoodfacts.org"
        params = {"search_terms": query, "search_simple": 1, "action": "process", "json": 1, "page_size": 5}
        resp = requests.get(url, params=params, timeout=6)
        return resp.json().get("products", [])
    except Exception:
        return []
# --- UI HEADER & TABS ---
st.title("🏊⚾ AthleteFuel CA")
st.caption("Personalized Weekly Sports Nutrition & Shopping List Generator (Canadian Nutrient File & Open Food Facts Ready)")

tab_plan, tab_schedule, tab_profile, tab_discover = st.tabs([
    "1. Weekly Meal Plan & Groceries",
    "2. This Week's Workouts",
    "3. Athlete Profile & Preferences",
    "4. Discover New Recipes & Snacks"
])

# --- TAB 3: ATHLETE PROFILE ---
with tab_profile:
    st.subheader("Athlete Profile (Update Anytime as They Grow)")
    p = st.session_state.profile

    col1, col2 = st.columns(2)
    with col1:
        p["name"] = st.text_input("Athlete Name", value=p["name"])
        p["age"] = st.number_input("Age (years)", min_value=8, max_value=65, value=int(p["age"]))
        p["sex"] = st.selectbox("Biological Sex", ["Male", "Female"], index=0 if p["sex"] == "Male" else 1)
        p["weight_lbs"] = st.number_input("Weight (lbs)", min_value=50.0, max_value=350.0, value=float(p["weight_lbs"]), step=1.0)
        p["height_cm"] = st.number_input("Height (cm)", min_value=110.0, max_value=220.0, value=float(p["height_cm"]), step=1.0)

    with col2:
        sports_list = ["Competitive Swimming", "Baseball", "Track / Running", "Hockey / Soccer", "Multi-Sport"]
        p["primary_sport"] = st.selectbox("Primary Sport", sports_list, index=sports_list.index(p["primary_sport"]) if p["primary_sport"] in sports_list else 0)
        p["goal"] = st.selectbox("Nutrition Goal", ["Maintain & Fuel Growth", "Lean Muscle / Weight Gain", "Gentle Leaning (Adults Only)"])
        p["complexity"] = st.selectbox("Cooking Complexity", ["Any", "Quick (<20 min)", "Batch Prep"])
        p["units"] = st.selectbox("Preferred Measurements", ["Metric (g / mL)", "Kitchen / Imperial (cups / oz)"])

    st.markdown("---")
    st.subheader("Food Preferences & Restrictions")
    allergy_options = ["Dairy", "Gluten", "Peanuts", "Tree Nuts", "Eggs", "Soy", "Shellfish", "Fish"]
    p["allergies"] = st.multiselect("Strictly Restricted (Allergies / Intolerances)", allergy_options, default=[a for a in p["allergies"] if a in allergy_options])

    dislikes_str = st.text_input("Foods to Avoid / Minimize (comma-separated)", value=", ".join(p["dislikes"]))
    p["dislikes"] = [x.strip() for x in dislikes_str.split(",") if x.strip()]

    fav_str = st.text_input("Favorite Foods to Include (comma-separated)", value=", ".join(p["favorites"]))
    p["favorites"] = [x.strip() for x in fav_str.split(",") if x.strip()]

    # Save / Load Profile File so updates persist across sessions
    st.markdown("---")
    c_dl, c_ul = st.columns(2)
    with c_dl:
        st.download_button(
            "Download Saved Profile (.json)",
            data=json.dumps(p, indent=2),
            file_name=f"{p['name'].lower().replace(' ', '_')}_profile.json",
            mime="application/json"
        )
    with c_ul:
        uploaded = st.file_uploader("Load Previously Saved Profile (.json)", type=["json"])
        if uploaded is not None:
            st.session_state.profile.update(json.load(uploaded))
            st.success("Profile loaded! Switch to Tab 1 to regenerate your plan.")

# --- TAB 2: WEEKLY WORKOUT SCHEDULE ---
with tab_schedule:
    st.subheader("Weekly Training & Competition Log")
    st.write("Adjust workouts week-to-week. Double-header days automatically add recovery fuel.")

    sport_choices = ["Swimming", "Baseball", "Strength / Lift", "Conditioning / Run", "Other Sport", "Rest / Active Recovery"]
    intensity_choices = ["Rest", "Light / Technical", "Moderate Practice", "High / Intervals", "Competition / Tournament"]

    for day in DAYS_OF_WEEK:
        with st.expander(f"{day} ({len(st.session_state.schedule[day])} session(s))", expanded=(day in ["Monday", "Saturday"])):
            num_sess = st.number_input(f"Sessions on {day}", min_value=1, max_value=3, value=len(st.session_state.schedule[day]), key=f"num_{day}")
            updated_day = []
            for i in range(int(num_sess)):
                existing = st.session_state.schedule[day][i] if i < len(st.session_state.schedule[day]) else {"sport": "Swimming", "minutes": 60, "intensity": "Moderate Practice"}
                c1, c2, c3 = st.columns(3)
                sp = c1.selectbox("Sport", sport_choices, index=sport_choices.index(existing["sport"]) if existing["sport"] in sport_choices else 0, key=f"{day}_sp_{i}")
                mins = c2.number_input("Duration (mins)", min_value=0, max_value=300, value=int(existing["minutes"]), step=15, key=f"{day}_min_{i}")
                inten = c3.selectbox("Intensity / Type", intensity_choices, index=intensity_choices.index(existing["intensity"]) if existing["intensity"] in intensity_choices else 2, key=f"{day}_int_{i}")
                updated_day.append({"sport": sp, "minutes": mins, "intensity": inten})
            st.session_state.schedule[day] = updated_day

# --- TAB 4: DISCOVER RECIPES & CANADIAN SNACKS ---
with tab_discover:
    st.subheader("Find Fresh Recipes & Canadian Packaged Snacks")
    col_r, col_s = st.columns(2)

    with col_r:
        st.markdown("#### Search Web Recipes by Ingredient (TheMealDB)")
        ing_query = st.text_input("Enter an ingredient (e.g., salmon, chicken, pasta, beef)", value="chicken")
        if st.button("Search Recipes"):
            results = search_themealdb(ing_query)
            if not results:
                st.warning("No recipes found or API busy—try a simple single ingredient.")
            for idx, item in enumerate(results):
                with st.expander(item.get("strMeal", "Recipe")):
                    st.write(f"**Category:** {item.get('strCategory')} | **Cuisine:** {item.get('strArea')}")
                    st.write(item.get("strInstructions", "")[:400] + "...")
                    if st.button("Add to My Meal Rotation", key=f"add_api_{idx}"):
                        st.session_state.custom_recipes.append({
                            "name": item.get("strMeal"),
                            "meal_type": "Dinner",
                            "complexity": "Quick (<20 min)",
                            "sport_tags": ["swimming", "baseball"],
                            "allergens": [],
                            "base_calories": 600,
                            "base_protein": 40,
                            "base_carbs": 65,
                            "base_fat": 18,
                            "ingredients": [{"item": f"{item.get('strMeal')} ingredients (see recipe)", "grams": 400, "aisle": "Produce & Meat"}],
                            "instructions": item.get("strInstructions", "")
                        })
                        st.success("Added! Regenerate your weekly plan in Tab 1 to include it.")

    with col_s:
        st.markdown("#### Search Canadian Packaged Foods (Open Food Facts)")
        snack_query = st.text_input("Search Canadian products (e.g., granola bar, greek yogurt)", value="granola bar")
        if st.button("Search Open Food Facts CA"):
            products = search_openfoodfacts_canada(snack_query)
            if not products:
                st.info("No matching products returned.")
            for prod in products:
                name = prod.get("product_name", "Unnamed Product")
                nutr = prod.get("nutriments", {})
                kcal = nutr.get("energy-kcal_100g", "N/A")
                prot = nutr.get("proteins_100g", "N/A")
                carb = nutr.get("carbohydrates_100g", "N/A")
                st.write(f"**{name}** — Per 100g: {kcal} kcal | {prot}g P | {carb}g C")

# --- TAB 1: GENERATE MEAL PLAN & SHOPPING LIST ---
with tab_plan:
    if st.button("Generate / Refresh This Week's Meal Plan", type="primary"):
        all_pool = STARTER_RECIPES + st.session_state.custom_recipes
        st.session_state.weekly_plan = generate_weekly_plan(st.session_state.profile, st.session_state.schedule, all_pool)

    if st.session_state.weekly_plan is None:
        all_pool = STARTER_RECIPES + st.session_state.custom_recipes
        st.session_state.weekly_plan = generate_weekly_plan(st.session_state.profile, st.session_state.schedule, all_pool)

    plan_data, shopping_totals = st.session_state.weekly_plan
    unit_sys = st.session_state.profile.get("units", "Metric (g / mL)")

    view_plan, view_shop = st.tabs(["7-Day Meal Plan & Nutritionist Notes", "Combined Grocery List"])

    with view_plan:
        for day in DAYS_OF_WEEK:
            d_info = plan_data[day]
            t = d_info["targets"]
            st.markdown(f"### {day} — Target: {t['calories']} kcal ({t['protein']}g P | {t['carbs']}g C | {t['fat']}g F)")
            st.info(f"**Why this meets your needs:** {t['rationale']}")
            for m in d_info["meals"]:
                with st.expander(f"{m['slot']}: {m['name']} ({m['calories']} kcal | {m['protein']}g P | {m['carbs']}g C)"):
                    st.write(f"**Prep Style:** {m['complexity']} | **Portion Scale:** {m['scale']}x")
                    for ing in m["ingredients"]:
                        st.write(f"- {format_amount(ing['grams'], ing['item'], unit_sys)} {ing['item']}")
                    st.write(f"**Instructions:** {m['instructions']}")

    with view_shop:
        st.subheader("Weekly Shopping List (Grouped by Store Aisle)")
        rows = []
        for (item_name, aisle), total_g in sorted(shopping_totals.items(), key=lambda x: (x[0][1], x[0][0])):
            rows.append({
                "Aisle": aisle,
                "Ingredient": item_name,
                "Total Needed": format_amount(total_g, item_name, unit_sys)
            })
        df_shop = pd.DataFrame(rows)
        st.dataframe(df_shop, use_container_width=True, hide_index=True)
        st.download_button(
            "Download Shopping List (.csv)",
            data=df_shop.to_csv(index=False),
            file_name="athletefuel_shopping_list.csv",
            mime="text/csv"
        )
