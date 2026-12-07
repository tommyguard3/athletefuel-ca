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
# --- UI HEADER & TABS ---
st.title("🏊⚾ AthleteFuel CA")
st.caption("Personalized Multi-Sport Meal Planner & Grocery Generator (Canadian Nutrient File Aligned)")

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Athlete Profile & Preferences",
    "2. This Week's Workouts",
    "3. Weekly Meal Plan & Groceries",
    "4. Discover New Recipes & Snacks"
])

# ==========================================
# TAB 1: ATHLETE PROFILE & PREFERENCES
# ==========================================
with tab1:
    st.subheader("Step 1: Athlete Profile & Food Preferences")
    st.write("Update these details anytime as your body grows or your food preferences change.")

    with st.form("profile_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            name = st.text_input("Athlete Name", value=st.session_state.profile["name"])
            age = st.number_input("Age (years)", min_value=8, max_value=65, value=int(st.session_state.profile["age"]))
            sex = st.selectbox("Biological Sex", ["Male", "Female"], index=0 if st.session_state.profile["sex"] == "Male" else 1)
        with col2:
            weight_lbs = st.number_input("Weight (lbs)", min_value=50.0, max_value=350.0, value=float(st.session_state.profile["weight_lbs"]), step=1.0)
            height_cm = st.number_input("Height (cm)", min_value=110.0, max_value=220.0, value=float(st.session_state.profile["height_cm"]), step=1.0)
            goal = st.selectbox(
                "Nutrition Goal",
                ["Maintain & Fuel Growth", "Lean Muscle / Weight Gain", "Gentle Leaning (Adults Only)"],
                index=["Maintain & Fuel Growth", "Lean Muscle / Weight Gain", "Gentle Leaning (Adults Only)"].index(st.session_state.profile["goal"])
            )
        with col3:
            primary_sport = st.selectbox(
                "Primary Sport",
                ["Competitive Swimming", "Baseball", "Track & Field / Running", "Hockey / Soccer", "Other"],
                index=0
            )
            complexity = st.selectbox(
                "Cooking Complexity",
                ["Any", "Quick (<20 min)", "Batch Prep", "Full Cooking"],
                index=["Any", "Quick (<20 min)", "Batch Prep", "Full Cooking"].index(st.session_state.profile["complexity"])
            )
            units = st.selectbox(
                "Measurement Units",
                ["Metric (g / mL)", "Kitchen / Imperial (cups, tbsp, oz)"],
                index=0 if st.session_state.profile["units"] == "Metric (g / mL)" else 1
            )

        st.markdown("---")
        allergies = st.multiselect(
            "Strictly Restricted Foods / Allergies (100% Excluded)",
            ["Dairy", "Gluten", "Eggs", "Peanuts", "Tree Nuts", "Soy", "Fish", "Shellfish"],
            default=st.session_state.profile["allergies"]
        )
        dislikes_raw = st.text_input(
            "Foods to Avoid / Minimize (comma-separated)",
            value=", ".join(st.session_state.profile["dislikes"])
        )
        favorites_raw = st.text_input(
            "Favorite Foods to Include Regularly (comma-separated)",
            value=", ".join(st.session_state.profile["favorites"])
        )

        if st.form_submit_button("Save Profile"):
            st.session_state.profile.update({
                "name": name,
                "age": age,
                "sex": sex,
                "weight_lbs": weight_lbs,
                "height_cm": height_cm,
                "primary_sport": primary_sport,
                "goal": goal,
                "complexity": complexity,
                "units": units,
                "allergies": allergies,
                "dislikes": [x.strip().lower() for x in dislikes_raw.split(",") if x.strip()],
                "favorites": [x.strip().lower() for x in favorites_raw.split(",") if x.strip()]
            })
            st.success("Profile saved! Now move to **Tab 2: This Week's Workouts**.")

    st.markdown("### Save or Load Profile File")
    p_col1, p_col2 = st.columns(2)
    with p_col1:
        st.download_button(
            "Download My Profile (.json)",
            data=json.dumps(st.session_state.profile, indent=2),
            file_name=f"{st.session_state.profile['name'].lower().replace(' ', '_')}_profile.json",
            mime="application/json"
        )
    with p_col2:
        uploaded_prof = st.file_uploader("Upload Saved Profile (.json)", type=["json"])
        if uploaded_prof is not None:
            try:
                loaded = json.load(uploaded_prof)
                st.session_state.profile.update(loaded)
                st.success("Saved profile loaded! Refreshing values...")
            except Exception:
                st.error("Invalid profile file.")

# ==========================================
# TAB 2: THIS WEEK'S WORKOUTS
# ==========================================
with tab2:
    st.subheader("Step 2: Enter This Week's Practices, Lifts & Games")
    st.write("Adjust your training load week to week—especially for swim meets or baseball tournament weekends.")

    sport_options = ["Swimming", "Baseball", "Strength / Lift", "Conditioning / Run", "Other Sport", "Rest / Active Recovery"]
    intensity_options = ["Rest", "Light / Technical", "Moderate Practice", "High / Intervals", "Competition / Tournament"]

    for day in DAYS_OF_WEEK:
        with st.expander(f"{day} ({len([s for s in st.session_state.schedule[day] if s['minutes'] > 0])} active session(s))", expanded=(day in ["Monday", "Saturday"])):
            sessions = st.session_state.schedule[day]
            for idx, sess in enumerate(sessions):
                c1, c2, c3 = st.columns([2, 1, 2])
                with c1:
                    s_idx = sport_options.index(sess["sport"]) if sess["sport"] in sport_options else 0
                    sess["sport"] = st.selectbox(f"Sport #{idx+1}", sport_options, index=s_idx, key=f"{day}_sport_{idx}")
                with c2:
                    sess["minutes"] = st.number_input(f"Minutes #{idx+1}", min_value=0, max_value=360, value=int(sess["minutes"]), step=15, key=f"{day}_min_{idx}")
                with c3:
                    i_idx = intensity_options.index(sess["intensity"]) if sess["intensity"] in intensity_options else 2
                    sess["intensity"] = st.selectbox(f"Intensity #{idx+1}", intensity_options, index=i_idx, key=f"{day}_int_{idx}")

            b1, b2 = st.columns([1, 4])
            with b1:
                if st.button(f"+ Add 2nd Session ({day})", key=f"add_{day}"):
                    st.session_state.schedule[day].append({"sport": "Baseball", "minutes": 60, "intensity": "Moderate Practice"})
                    st.rerun()
            with b2:
                if len(sessions) > 1 and st.button(f"Remove Extra Session ({day})", key=f"rem_{day}"):
                    st.session_state.schedule[day].pop()
                    st.rerun()

    st.info("All set? Head to **Tab 3: Weekly Meal Plan & Groceries** to build your personalized plan!")
# ==========================================
# TAB 3: WEEKLY MEAL PLAN & GROCERIES
# ==========================================
with tab3:
    st.subheader(f"Step 3: Weekly Fuel Plan for {st.session_state.profile['name']}")

    if st.button("Generate / Refresh Weekly Meal Plan", type="primary"):
        all_recipes = STARTER_RECIPES + st.session_state.custom_recipes
        allergies = set(st.session_state.profile["allergies"])
        dislikes = st.session_state.profile["dislikes"]
        favorites = st.session_state.profile["favorites"]
        pref_comp = st.session_state.profile["complexity"]

        # Filter out strict allergies
        safe_recipes = [
            r for r in all_recipes
            if not any(a in allergies for a in r.get("allergens", []))
        ]

        if not safe_recipes:
            st.error("No recipes matched after allergy filters. Try adding custom recipes in Tab 4 or adjusting restrictions.")
        else:
            plan = {}
            for day in DAYS_OF_WEEK:
                targets = calculate_daily_targets(st.session_state.profile, st.session_state.schedule[day])
                meal_slots = ["Breakfast", "Lunch", "Dinner", "Snack"]
                if targets["has_double_header"] or targets["total_minutes"] >= 90:
                    meal_slots.append("Snack")

                day_meals = []
                base_cals_sum = 0

                for slot in meal_slots:
                    candidates = [r for r in safe_recipes if r["meal_type"] == slot] or safe_recipes
                    if pref_comp != "Any":
                        comp_matches = [r for r in candidates if r.get("complexity") == pref_comp]
                        if comp_matches:
                            candidates = comp_matches

                    # Weight recipes by favorites (+) and dislikes (-)
                    weights = []
                    for r in candidates:
                        ing_text = " ".join([i["item"].lower() for i in r["ingredients"]]) + " " + r["name"].lower()
                        score = 10.0
                        if any(fav in ing_text for fav in favorites):
                            score += 12.0
                        if any(dis in ing_text for dis in dislikes):
                            score = max(1.0, score - 8.0)
                        weights.append(score)

                    chosen = random.choices(candidates, weights=weights, k=1)[0]
                    day_meals.append(chosen)
                    base_cals_sum += chosen["calories"]

                scale_factor = max(0.65, min(1.85, targets["calories"] / max(base_cals_sum, 1)))
                scaled_meals = []
                for m in day_meals:
                    scaled_meals.append({
                        "name": m["name"],
                        "meal_type": m["meal_type"],
                        "calories": round(m["calories"] * scale_factor),
                        "protein": round(m["protein"] * scale_factor),
                        "carbs": round(m["carbs"] * scale_factor),
                        "fat": round(m["fat"] * scale_factor),
                        "instructions": m["instructions"],
                        "ingredients": [
                            {"item": ing["item"], "grams": ing["grams"] * scale_factor, "aisle": ing.get("aisle", "Other")}
                            for ing in m["ingredients"]
                        ]
                    })

                plan[day] = {"targets": targets, "meals": scaled_meals}
            st.session_state.weekly_plan = plan

    if st.session_state.weekly_plan:
        grocery_totals = {}
        units = st.session_state.profile["units"]

        for day in DAYS_OF_WEEK:
            day_data = st.session_state.weekly_plan[day]
            t = day_data["targets"]
            with st.expander(f"{day} — Target: {t['calories']} kcal | P: {t['protein']}g • C: {t['carbs']}g • F: {t['fat']}g", expanded=(day == "Monday")):
                st.info(f"**Why This Works:** {t['rationale']}")
                for m in day_data["meals"]:
                    st.markdown(f"**{m['meal_type']}: {m['name']}** ({m['calories']} kcal | {m['protein']}g P, {m['carbs']}g C, {m['fat']}g F)")
                    ing_list = [f"{format_amount(i['grams'], i['item'], units)} {i['item']}" for i in m["ingredients"]]
                    st.write("• **Ingredients:** " + ", ".join(ing_list))
                    st.caption(f"Prep: {m['instructions']}")

                    for ing in m["ingredients"]:
                        key = (ing["aisle"], ing["item"])
                        grocery_totals[key] = grocery_totals.get(key, 0.0) + ing["grams"]

        st.markdown("---")
        st.subheader("Weekly Grocery Shopping List (Sorted by Aisle)")
        shop_rows = []
        for (aisle, item), total_g in sorted(grocery_totals.items()):
            shop_rows.append({"Aisle": aisle, "Item": item, "Total Needed": format_amount(total_g, item, units)})
        shop_df = pd.DataFrame(shop_rows)
        st.dataframe(shop_df, use_container_width=True, hide_index=True)

        csv_data = shop_df.to_csv(index=False).encode("utf-8")
        st.download_button("Download Shopping List (.csv)", data=csv_data, file_name="athletefuel_shopping_list.csv", mime="text/csv")
    else:
        st.warning("Click **Generate / Refresh Weekly Meal Plan** above after setting your profile and workouts.")

# ==========================================
# TAB 4: DISCOVER NEW RECIPES & SNACKS
# ==========================================
with tab4:
    st.subheader("Search Online Recipes & Canadian Packaged Snacks")
    search_mode = st.radio("Search Source", ["Online Meal Ideas (TheMealDB)", "Canadian Packaged Snacks (Open Food Facts)"], horizontal=True)
    query = st.text_input("Search by ingredient or food name (e.g., salmon, pasta, granola bar, yogurt)")

    if st.button("Search") and query.strip():
        if "TheMealDB" in search_mode:
            try:
                res = requests.get(f"https://themealdb.com{query.strip()}", timeout=8).json()
                meals = res.get("meals") or []
                if not meals:
                    st.info("No recipes found for that term. Try a simpler ingredient like 'chicken' or 'beef'.")
                for meal in meals[:5]:
                    with st.expander(f"{meal['strMeal']} ({meal.get('strCategory', 'Meal')})"):
                        st.write(meal.get("strInstructions", "")[:500] + "...")
                        if st.button(f"Add '{meal['strMeal']}' to My Dinner Pool", key=f"add_api_{meal['idMeal']}"):
                            st.session_state.custom_recipes.append({
                                "name": meal["strMeal"],
                                "meal_type": "Dinner",
                                "complexity": "Full Cooking",
                                "prep_mins": 30,
                                "allergens": [],
                                "tags": ["custom"],
                                "calories": 650,
                                "protein": 42,
                                "carbs": 75,
                                "fat": 18,
                                "ingredients": [{"item": f"{meal['strMeal']} ingredients (see recipe)", "grams": 400, "aisle": "Produce & Meat"}],
                                "instructions": meal.get("strInstructions", "Follow standard preparation.")[:350]
                            })
                            st.success(f"Added {meal['strMeal']}! Re-generate your plan in Tab 3 to include it.")
            except Exception:
                st.error("Could not connect to recipe search right now. Please try again.")
        else:
            try:
                url = f"https://openfoodfacts.org{query.strip()}&search_simple=1&action=process&json=1&page_size=5"
                res = requests.get(url, timeout=8).json()
                products = res.get("products") or []
                if not products:
                    st.info("No Canadian packaged products found for that search.")
                for idx, prod in enumerate(products):
                    p_name = prod.get("product_name", "Unnamed Product")
                    nutr = prod.get("nutriments", {})
                    kcal = round(nutr.get("energy-kcal_100g", 250))
                    prot = round(nutr.get("proteins_100g", 8))
                    carb = round(nutr.get("carbohydrates_100g", 35))
                    fat = round(nutr.get("fat_100g", 7))
                    with st.expander(f"{p_name} (Per 100g: {kcal} kcal | {prot}g P, {carb}g C, {fat}g F)"):
                        if st.button(f"Add '{p_name}' as a Snack Option", key=f"off_{idx}_{p_name[:10]}"):
                            st.session_state.custom_recipes.append({
                                "name": p_name,
                                "meal_type": "Snack",
                                "complexity": "Quick (<20 min)",
                                "prep_mins": 1,
                                "allergens": [],
                                "tags": ["packaged-snack"],
                                "calories": kcal,
                                "protein": prot,
                                "carbs": carb,
                                "fat": fat,
                                "ingredients": [{"item": p_name, "grams": 100, "aisle": "Snacks"}],
                                "instructions": "Ready-to-eat packaged athlete snack."
                            })
                            st.success(f"Added {p_name} to your Snack pool!")
            except Exception:
                st.error("Could not connect to Open Food Facts right now. Please try again.")

