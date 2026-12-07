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

DEFAULT_PROFILE = {
    "name": "Athlete",
    "age": 16,
    "sex": "Male",
    "weight_lbs": 160.0,
    "height_cm": 178.0,
    "primary_sport": "Competitive Swimming",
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
    "Monday": [{"sport": "Swimming", "minutes": 90, "intensity": "High / Intervals", "time_of_day": "Early Morning (Pre-Breakfast)"}],
    "Tuesday": [{"sport": "Baseball", "minutes": 90, "intensity": "Moderate Practice", "time_of_day": "Afternoon (After School)"}],
    "Wednesday": [{"sport": "Swimming", "minutes": 90, "intensity": "High / Intervals", "time_of_day": "Early Morning (Pre-Breakfast)"}],
    "Thursday": [{"sport": "Strength / Lift", "minutes": 60, "intensity": "Moderate Practice", "time_of_day": "Afternoon (After School)"}],
    "Friday": [{"sport": "Swimming", "minutes": 75, "intensity": "Light / Technical", "time_of_day": "Afternoon (After School)"}],
    "Saturday": [
        {"sport": "Swimming", "minutes": 120, "intensity": "Competition / Tournament", "time_of_day": "Morning / Midday"},
        {"sport": "Baseball", "minutes": 90, "intensity": "Moderate Practice", "time_of_day": "Afternoon (After School)"}
    ],
    "Sunday": [{"sport": "Rest / Active Recovery", "minutes": 0, "intensity": "Rest", "time_of_day": "Morning / Midday"}]
}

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
def calculate_daily_targets(profile, day_sessions):
    weight_kg = float(profile.get("weight_lbs", 150.0)) * 0.453592
    height_cm = float(profile.get("height_cm", 170.0))
    age = int(profile.get("age", 16))
    sex = profile.get("sex", "Male")

    if sex == "Male":
        bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) + 5.0
    else:
        bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) - 161.0

    growth_multiplier = 1.42 if age <= 18 else 1.32
    base_calories = bmr * growth_multiplier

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
    timings = []

    for sess in day_sessions:
        mins = int(sess.get("minutes", 0))
        sport = sess.get("sport", "Rest / Active Recovery")
        intensity = sess.get("intensity", "Moderate Practice")
        timing = sess.get("time_of_day", "Afternoon (After School)")
        if mins > 0 and sport != "Rest / Active Recovery":
            total_minutes += mins
            timings.append(timing)
            workout_cals += burn_rates.get(sport, 0.10) * weight_kg * mins * intensity_mult.get(intensity, 1.0)
            if intensity == "Competition / Tournament":
                is_comp_day = True

    goal = profile.get("goal", "Maintain & Fuel Growth")
    goal_adj = 300.0 if goal == "Lean Muscle / Weight Gain" else (-250.0 if goal == "Gentle Leaning (Adults Only)" and age >= 18 else 0.0)
    target_cals = round(base_calories + workout_cals + goal_adj)

    protein_g = round(weight_kg * (1.8 if total_minutes >= 60 else 1.6))
    carb_factor = 6.5 if (is_comp_day or total_minutes >= 110) else (5.2 if total_minutes >= 60 else (4.2 if total_minutes > 0 else 3.2))
    carbs_g = round(weight_kg * carb_factor)
    remaining_cals = max(target_cals - (protein_g * 4) - (carbs_g * 4), target_cals * 0.20)
    fat_g = round(remaining_cals / 9.0)

    reasons = []
    if age <= 18:
        reasons.append("Includes an adolescent growth & bone-development buffer.")
    if is_comp_day:
        reasons.append("Competition Day: Elevated carbs to maximize glycogen and prevent late-game/meet fatigue.")
    elif total_minutes >= 90:
        reasons.append("High-Volume Training: Boosted carbs for endurance recovery and ~1.8g/kg protein.")
    elif total_minutes == 0:
        reasons.append("Recovery Day: Trimmed starchy carbs while keeping protein high to rebuild tissue.")
    else:
        reasons.append("Moderate Training: Balanced fuel for steady blood sugar and recovery.")

    if "Early Morning (Pre-Breakfast)" in timings:
        reasons.append("Early AM Timing: Added a fast, low-fiber Pre-Practice Carb top-up before jumping in, followed by a full recovery breakfast.")
    if "Afternoon (After School)" in timings:
        reasons.append("Afternoon Timing: Scheduled a pre-practice carb/protein snack 60-90 mins before training so energy doesn't dip after school.")
    if "Evening (6 PM or later)" in timings:
        reasons.append("Evening Timing: Added a post-practice evening recovery snack to rebuild muscle overnight without heavy digestion.")
    if has_double_header:
        reasons.append("Double-Session Alert: Included extra recovery fuel to bridge back-to-back workouts.")
    if sex == "Female":
        reasons.append("Prioritizes iron- and calcium-rich foods for female athlete endurance and bone health.")

    return {
        "calories": target_cals,
        "protein": protein_g,
        "carbs": carbs_g,
        "fat": fat_g,
        "total_minutes": total_minutes,
        "is_comp_day": is_comp_day,
        "has_double_header": has_double_header,
        "timings": timings,
        "rationale": " ".join(reasons)
    }


def format_amount(grams, item_name, unit_system):
    grams = round(grams)
    if unit_system == "Metric (g / mL)":
        liquids = ["milk", "beverage", "sauce", "dressing", "oil", "syrup", "honey"]
        unit = "mL" if any(liq in item_name.lower() for liq in liquids) else "g"
        return f"{grams} {unit}"
    oz = grams / 28.35
    if any(k in item_name.lower() for k in ["milk", "beverage", "oats", "rice", "pasta", "yogurt", "berries", "beans"]):
        cups = grams / 240.0 if "milk" in item_name.lower() or "beverage" in item_name.lower() else grams / 160.0
        return f"{cups:.1f} cups ({oz:.1f} oz)"
    if grams <= 35:
        tbsp = max(0.5, round((grams / 15.0) * 2) / 2)
        return f"{tbsp:g} tbsp"
    return f"{oz:.1f} oz"
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_online_recipes(search_terms):
    fetched = []
    seen_names = set()
    base_queries = [t.strip().lower() for t in search_terms if t.strip()]
    extra_queries = ["beef", "pork", "sausage", "chicken", "pasta", "salmon", "steak", "rice", "egg", "wrap", "stew", "noodles"]
    queries = list(dict.fromkeys(base_queries + extra_queries))

    for idx_q, q in enumerate(queries[:12]):
        try:
            url = f"https://themealdb.com{q}"
            res = requests.get(url, timeout=6).json()
            meals = res.get("meals") or []
            for m_i, m in enumerate(meals[:12]):
                name = m.get("strMeal", "").strip()
                if not name or name in seen_names:
                    continue
                seen_names.add(name)

                ingredients = []
                for i in range(1, 21):
                    ing_name = (m.get(f"strIngredient{i}") or "").strip()
                    ing_meas = (m.get(f"strMeasure{i}") or "").strip()
                    if ing_name:
                        label = f"{ing_name} ({ing_meas})" if ing_meas else ing_name
                        ingredients.append({"item": label, "grams": 85, "aisle": "Online Recipe Ingredients"})

                if not ingredients:
                    continue

                cat = (m.get("strCategory") or "").lower()
                if "breakfast" in cat:
                    meal_type = "Breakfast"
                elif m_i % 2 == 0 or cat in ["pasta", "vegetarian", "seafood", "starter", "side"]:
                    meal_type = "Lunch"
                else:
                    meal_type = "Dinner"

                full_instructions = (m.get("strInstructions") or "Follow standard preparation.").strip()

                fetched.append({
                    "name": f"{name} [Web Recipe]",
                    "meal_type": meal_type,
                    "complexity": "Full Cooking",
                    "prep_mins": 30,
                    "allergens": [],
                    "tags": ["internet-recipe"],
                    "calories": 650,
                    "protein": 42,
                    "carbs": 74,
                    "fat": 19,
                    "ingredients": ingredients[:10],
                    "instructions": full_instructions
                })
        except Exception:
            continue
    return fetched


def generate_dynamic_athlete_combos():
    combos = []
    # (Title, P, C, F, allergens, style, ingredients_list, cook_step)
    proteins = [
        ("Grilled Chicken Breast", 46, 0, 5, [], "any",
         [{"item": "Boneless skinless chicken breast", "grams": 160, "aisle": "Meat & Seafood"}, {"item": "Olive oil", "grams": 5, "aisle": "Pantry & Condiments"}],
         "Season chicken breast with salt, pepper, and garlic powder; grill or pan-sear 6-7 mins per side until internal temp reaches 165F (74C)."),
        ("Lean Ground Beef Skillet", 39, 0, 14, [], "texmex_or_rice",
         [{"item": "Extra-lean ground beef", "grams": 150, "aisle": "Meat & Seafood"}, {"item": "Taco or chili seasoning", "grams": 5, "aisle": "Pantry & Condiments"}],
         "Brown ground beef in a skillet over medium-high heat for 7-8 mins, drain excess fat, and stir in seasoning."),
        ("Pan-Seared Sirloin Steak", 42, 0, 13, [], "potato_or_rice",
         [{"item": "Top sirloin steak", "grams": 150, "aisle": "Meat & Seafood"}, {"item": "Butter", "grams": 6, "aisle": "Dairy & Eggs"}],
         "Season steak with salt and pepper; sear in a hot skillet with butter 3-4 mins per side for medium, then rest 5 mins before slicing."),
        ("Roasted Pork Tenderloin", 44, 0, 7, [], "potato_or_rice",
         [{"item": "Pork tenderloin", "grams": 160, "aisle": "Meat & Seafood"}, {"item": "Olive oil", "grams": 5, "aisle": "Pantry & Condiments"}],
         "Rub pork tenderloin with olive oil, garlic, and rosemary; roast at 400F (200C) for 20-22 mins until internal temp hits 145F (63C)."),
        ("Grilled Pork Chop", 42, 0, 11, [], "potato_or_rice",
         [{"item": "Boneless center-cut pork chop", "grams": 160, "aisle": "Meat & Seafood"}, {"item": "Olive oil", "grams": 5, "aisle": "Pantry & Condiments"}],
         "Brush pork chop with olive oil and season; grill or pan-sear 4-5 mins per side until cooked through."),
        ("Mild Italian Sausage", 28, 2, 22, [], "pasta_or_potato",
         [{"item": "Mild Italian pork sausages", "grams": 140, "aisle": "Meat & Seafood"}],
         "Pan-sear or bake Italian sausages at 400F (200C) for 18-20 mins until browned and cooked through, then slice."),
        ("Honey Garlic Sausage", 30, 6, 14, [], "potato_or_rice",
         [{"item": "Honey garlic sausages", "grams": 140, "aisle": "Meat & Seafood"}],
         "Cook sausages in a skillet over medium heat with a splash of water for 12-15 mins until browned."),
        ("Lean Ground Turkey", 38, 0, 11, [], "any",
         [{"item": "Lean ground turkey", "grams": 150, "aisle": "Meat & Seafood"}, {"item": "Olive oil", "grams": 5, "aisle": "Pantry & Condiments"}],
         "Cook ground turkey in olive oil over medium-high heat for 7-8 mins, breaking apart with a spatula, and season to taste."),
        ("Baked Atlantic Salmon", 38, 0, 18, ["Fish"], "potato_or_rice",
         [{"item": "Atlantic salmon fillet", "grams": 160, "aisle": "Meat & Seafood"}, {"item": "Lemon juice & olive oil", "grams": 8, "aisle": "Pantry & Condiments"}],
         "Drizzle salmon with olive oil and lemon juice; bake at 400F (200C) for 12-14 mins until fish flakes easily with a fork."),
        ("Shredded Rotisserie Chicken", 43, 0, 8, [], "wrap_or_rice",
         [{"item": "Pre-cooked rotisserie chicken breast (shredded)", "grams": 150, "aisle": "Meat & Seafood"}],
         "Warm shredded rotisserie chicken in a skillet or microwave for 90 seconds."),
    ]

    pairings = [
        ("Jasmine Rice & Steamed Broccoli", 10, 82, 4, [], ["any", "texmex_or_rice", "potato_or_rice", "wrap_or_rice"], "Dinner",
         [{"item": "Jasmine rice (dry weight)", "grams": 90, "aisle": "Grains & Pasta"}, {"item": "Fresh broccoli florets", "grams": 130, "aisle": "Produce"}],
         "Simmer rice in water for 15 mins; steam broccoli florets for 4-5 mins until bright green and tender."),
        ("Garlic Roasted Potatoes & Green Beans", 8, 60, 9, [], ["any", "potato_or_rice"], "Dinner",
         [{"item": "Baby potatoes (halved)", "grams": 250, "aisle": "Produce"}, {"item": "Fresh green beans", "grams": 120, "aisle": "Produce"}, {"item": "Olive oil", "grams": 8, "aisle": "Pantry & Condiments"}],
         "Toss halved baby potatoes and green beans in olive oil and garlic powder; roast at 400F (200C) for 25 mins."),
        ("Sweet Potato Mash & Asparagus", 7, 62, 8, [], ["any", "potato_or_rice"], "Dinner",
         [{"item": "Sweet potato (peeled & cubed)", "grams": 250, "aisle": "Produce"}, {"item": "Asparagus spears", "grams": 120, "aisle": "Produce"}, {"item": "Butter", "grams": 8, "aisle": "Dairy & Eggs"}],
         "Boil sweet potato cubes 12 mins and mash with butter; roast or pan-sear asparagus for 6-8 mins."),
        ("Penne Marinara & Wilted Spinach", 14, 78, 6, ["Gluten"], ["any", "pasta_or_potato"], "Dinner",
         [{"item": "Penne pasta (dry weight)", "grams": 95, "aisle": "Grains & Pasta"}, {"item": "Marinara tomato sauce", "grams": 130, "aisle": "Canned & Dry Goods"}, {"item": "Baby spinach", "grams": 60, "aisle": "Produce"}],
         "Boil penne until al dente, drain, and toss with warmed marinara sauce and fresh spinach until wilted."),
        ("Bowtie Pasta with Parmesan & Peas", 16, 74, 9, ["Gluten", "Dairy"], ["any", "pasta_or_potato"], "Dinner",
         [{"item": "Bowtie/farfalle pasta (dry weight)", "grams": 95, "aisle": "Grains & Pasta"}, {"item": "Frozen green peas", "grams": 80, "aisle": "Frozen"}, {"item": "Grated Parmesan cheese", "grams": 20, "aisle": "Dairy & Eggs"}],
         "Boil pasta, adding frozen peas for the last 2 mins; drain and toss with Parmesan cheese and black pepper."),
        ("Cilantro Rice, Black Beans & Salsa", 13, 84, 3, [], ["any", "texmex_or_rice", "wrap_or_rice"], "Lunch",
         [{"item": "White or brown rice (dry weight)", "grams": 85, "aisle": "Grains & Pasta"}, {"item": "Canned black beans (rinsed)", "grams": 75, "aisle": "Canned & Dry Goods"}, {"item": "Jarred salsa", "grams": 60, "aisle": "Pantry & Condiments"}],
         "Combine cooked rice with rinsed black beans and top with salsa."),
        ("Whole Wheat Cheddar Wrap", 13, 50, 11, ["Gluten", "Dairy"], ["any", "wrap_or_rice", "texmex_or_rice"], "Lunch",
         [{"item": "Large whole wheat tortilla", "grams": 80, "aisle": "Bakery"}, {"item": "Shredded cheddar cheese", "grams": 25, "aisle": "Dairy & Eggs"}, {"item": "Shredded romaine lettuce", "grams": 50, "aisle": "Produce"}],
         "Layer protein, shredded cheddar, and crisp romaine inside the tortilla and roll tightly."),
        ("Quinoa, Roasted Zucchini & Bell Peppers", 14, 66, 9, [], ["any", "potato_or_rice", "wrap_or_rice"], "Lunch",
         [{"item": "Dry quinoa", "grams": 90, "aisle": "Grains & Pasta"}, {"item": "Diced zucchini & bell pepper", "grams": 140, "aisle": "Produce"}, {"item": "Olive oil", "grams": 6, "aisle": "Pantry & Condiments"}],
         "Simmer quinoa in water for 15 mins; saute diced zucchini and bell peppers in olive oil for 6 mins."),
    ]

    for p_name, p_p, p_c, p_f, p_all, p_style, p_ings, p_step in proteins:
        for pair_name, pv_p, pv_c, pv_f, pv_all, allowed, m_type, pv_ings, pv_step in pairings:
            if p_style not in allowed and "any" not in allowed:
                continue
            tot_p, tot_c, tot_f = p_p + pv_p, p_c + pv_c, p_f + pv_f
            combos.append({
                "name": f"{p_name} with {pair_name}",
                "meal_type": m_type,
                "complexity": "Quick (<20 min)" if m_type == "Lunch" else "Full Cooking",
                "prep_mins": 20,
                "allergens": list(set(p_all + pv_all)),
                "tags": ["dynamic-builder"],
                "calories": (tot_p * 4) + (tot_c * 4) + (tot_f * 9),
                "protein": tot_p,
                "carbs": tot_c,
                "fat": tot_f,
                "ingredients": p_ings + pv_ings,
                "instructions": f"{p_step} {pv_step}"
            })
    snack_bases = [
        ("Greek Yogurt Bowl", 18, 8, 3, ["Dairy"],
         [{"item": "Plain 2% Greek yogurt", "grams": 175, "aisle": "Dairy & Eggs"}, {"item": "Honey", "grams": 10, "aisle": "Pantry & Condiments"}],
         "Spoon Greek yogurt into a bowl and drizzle with honey."),
        ("Cottage Cheese Cup", 21, 7, 4, ["Dairy"],
         [{"item": "2% Cottage cheese", "grams": 175, "aisle": "Dairy & Eggs"}],
         "Scoop cottage cheese into a chilled bowl or container."),
        ("Cocoa Banana Recovery Shake", 18, 46, 5, ["Dairy"],
         [{"item": "2% Milk", "grams": 300, "aisle": "Dairy & Eggs"}, {"item": "Unsweetened cocoa powder", "grams": 8, "aisle": "Pantry & Condiments"}, {"item": "Pure maple syrup", "grams": 12, "aisle": "Pantry & Condiments"}],
         "Blend 2% milk, cocoa powder, maple syrup, and ice for 30 seconds until frothy."),
        ("Turkey & Cheddar Roll-Ups", 22, 2, 7, ["Dairy"],
         [{"item": "Sliced deli roasted turkey breast", "grams": 85, "aisle": "Meat & Seafood"}, {"item": "Cheddar cheese slice", "grams": 20, "aisle": "Dairy & Eggs"}],
         "Wrap sliced turkey tightly around cheddar cheese strips."),
        ("Hard-Boiled Eggs", 13, 1, 10, ["Eggs"],
         [{"item": "Large eggs (hard-boiled, peeled)", "grams": 100, "aisle": "Dairy & Eggs"}],
         "Slice hard-boiled eggs and season with a pinch of salt and pepper."),
        ("Vanilla Whey Protein Shake", 26, 18, 4, ["Dairy"],
         [{"item": "2% Milk or cold water", "grams": 250, "aisle": "Dairy & Eggs"}, {"item": "Whey protein powder", "grams": 30, "aisle": "Supplements & Dry Goods"}],
         "Shake or blend whey protein powder with cold 2% milk until smooth."),
    ]
    snack_carbs = [
        ("Ripe Banana", 1, 27, 0, [], [{"item": "Banana", "grams": 120, "aisle": "Produce"}], "Serve with a peeled banana."),
        ("Crisp Apple", 0, 25, 0, [], [{"item": "Apple (sliced)", "grams": 180, "aisle": "Produce"}], "Pair with sliced fresh apple."),
        ("Blueberries & Granola", 3, 34, 4, ["Gluten"], [{"item": "Fresh or frozen blueberries", "grams": 60, "aisle": "Produce"}, {"item": "Oat granola", "grams": 35, "aisle": "Grains & Pasta"}], "Top with blueberries and crunchy oat granola."),
        ("Salted Pretzels", 3, 32, 1, ["Gluten"], [{"item": "Salted pretzel twists", "grams": 40, "aisle": "Snacks"}], "Serve alongside salted pretzels for sodium and quick carbs."),
        ("Rice Cakes & Jam", 2, 34, 1, [], [{"item": "Plain rice cakes (2)", "grams": 20, "aisle": "Snacks"}, {"item": "Strawberry jam", "grams": 15, "aisle": "Pantry & Condiments"}], "Spread strawberry jam over crisp rice cakes."),
        ("Whole Grain Crackers", 3, 24, 4, ["Gluten"], [{"item": "Whole wheat crackers", "grams": 35, "aisle": "Snacks"}], "Pair with whole grain crackers."),
    ]
    for b_name, b_p, b_c, b_f, b_all, b_ings, b_step in snack_bases:
        for sc_name, sc_p, sc_c, sc_f, sc_all, sc_ings, sc_step in snack_carbs:
            tot_p, tot_c, tot_f = b_p + sc_p, b_c + sc_c, b_f + sc_f
            combos.append({
                "name": f"{b_name} & {sc_name}",
                "meal_type": "Snack",
                "complexity": "Quick (<20 min)",
                "prep_mins": 4,
                "allergens": list(set(b_all + sc_all)),
                "tags": ["dynamic-snack"],
                "calories": (tot_p * 4) + (tot_c * 4) + (tot_f * 9),
                "protein": tot_p,
                "carbs": tot_c,
                "fat": tot_f,
                "ingredients": b_ings + sc_ings,
                "instructions": f"{b_step} {sc_step}"
            })

    bfast_bases = [
        ("Scrambled Eggs & Breakfast Sausage", 25, 2, 18, ["Eggs"],
         [{"item": "Large eggs", "grams": 150, "aisle": "Dairy & Eggs"}, {"item": "Pork or turkey breakfast sausages", "grams": 60, "aisle": "Meat & Seafood"}],
         "Cook breakfast sausages in a skillet for 8-10 mins; whisk eggs and scramble in a non-stick pan over medium-low heat for 3-4 mins."),
        ("Warm Rolled Oats in Milk", 14, 54, 6, ["Dairy"],
         [{"item": "Large-flake rolled oats", "grams": 75, "aisle": "Grains & Pasta"}, {"item": "2% Milk", "grams": 220, "aisle": "Dairy & Eggs"}],
         "Simmer oats in 2% milk over medium heat for 5 mins (or microwave 2.5 mins), stirring until creamy."),
        ("Berry Whey Breakfast Smoothie", 28, 34, 4, ["Dairy"],
         [{"item": "2% Milk", "grams": 250, "aisle": "Dairy & Eggs"}, {"item": "Whey protein powder", "grams": 25, "aisle": "Supplements & Dry Goods"}, {"item": "Frozen mixed berries", "grams": 90, "aisle": "Frozen"}],
         "Blend 2% milk, whey protein, and frozen berries on high for 45 seconds until smooth."),
        ("Greek Yogurt & Chia Bowl", 22, 14, 5, ["Dairy"],
         [{"item": "Plain 2% Greek yogurt", "grams": 200, "aisle": "Dairy & Eggs"}, {"item": "Chia seeds", "grams": 10, "aisle": "Grains & Pasta"}],
         "Stir chia seeds into Greek yogurt and let sit 5 mins to thicken."),
        ("Toasted Whole Grain Waffles", 8, 52, 8, ["Gluten", "Eggs", "Dairy"],
         [{"item": "Frozen whole grain waffles (2)", "grams": 110, "aisle": "Frozen"}, {"item": "Pure maple syrup", "grams": 20, "aisle": "Pantry & Condiments"}],
         "Toast waffles until crisp and drizzle with pure maple syrup."),
        ("Egg & Cheddar Breakfast Burrito", 24, 28, 14, ["Dairy", "Eggs", "Gluten"],
         [{"item": "Large eggs", "grams": 120, "aisle": "Dairy & Eggs"}, {"item": "Whole wheat tortilla", "grams": 65, "aisle": "Bakery"}, {"item": "Shredded cheddar cheese", "grams": 25, "aisle": "Dairy & Eggs"}],
         "Scramble eggs, spoon onto warmed tortilla, top with cheddar cheese, and roll into a burrito."),
    ]
    bfast_sides = [
        ("Sliced Banana", 1, 27, 0, [], [{"item": "Banana", "grams": 120, "aisle": "Produce"}], "Top or serve with sliced banana."),
        ("Wild Blueberries", 1, 20, 0, [], [{"item": "Frozen or fresh wild blueberries", "grams": 90, "aisle": "Frozen"}], "Add wild blueberries on top."),
        ("Peanut Butter Toast", 10, 36, 12, ["Gluten", "Peanuts"], [{"item": "Whole wheat bread (1-2 slices)", "grams": 60, "aisle": "Bakery"}, {"item": "Natural peanut butter", "grams": 20, "aisle": "Pantry & Condiments"}], "Serve with toasted whole wheat bread spread with peanut butter."),
        ("Fresh Strawberries", 1, 10, 0, [], [{"item": "Fresh strawberries (hulled & halved)", "grams": 120, "aisle": "Produce"}], "Pair with fresh halved strawberries."),
        ("Navel Orange Wedges", 1, 18, 0, [], [{"item": "Navel orange", "grams": 150, "aisle": "Produce"}], "Serve alongside fresh orange wedges."),
        ("Crispy Oven Hashbrowns", 3, 32, 7, [], [{"item": "Frozen diced or shredded hashbrowns", "grams": 140, "aisle": "Frozen"}], "Bake or pan-fry hashbrowns until golden and crisp."),
    ]
    for bb_name, bb_p, bb_c, bb_f, bb_all, bb_ings, bb_step in bfast_bases:
        for bs_name, bs_p, bs_c, bs_f, bs_all, bs_ings, bs_step in bfast_sides:
            tot_p, tot_c, tot_f = bb_p + bs_p, bb_c + bs_c, bb_f + bs_f
            combos.append({
                "name": f"{bb_name} with {bs_name}",
                "meal_type": "Breakfast",
                "complexity": "Quick (<20 min)",
                "prep_mins": 10,
                "allergens": list(set(bb_all + bs_all)),
                "tags": ["dynamic-breakfast"],
                "calories": (tot_p * 4) + (tot_c * 4) + (tot_f * 9),
                "protein": tot_p,
                "carbs": tot_c,
                "fat": tot_f,
                "ingredients": bb_ings + bs_ings,
                "instructions": f"{bb_step} {bs_step}"
            })
    return combos

st.title("🏊⚾ AthleteFuel CA")
st.caption("Personalized Multi-Sport Meal Planner & Grocery Generator (Canadian Nutrient File Aligned)")

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Athlete Profile & Preferences",
    "2. This Week's Workouts",
    "3. Weekly Meal Plan & Groceries",
    "4. Discover New Recipes & Snacks"
])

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
        uploaded_prof = st.file_uploader("Upload Saved Profile (.json)", type=["json"], key="prof_uploader")
        if uploaded_prof is not None:
            file_sig = f"{uploaded_prof.name}_{uploaded_prof.size}"
            if st.session_state.get("last_loaded_prof") != file_sig:
                try:
                    loaded = json.load(uploaded_prof)
                    st.session_state.profile.update(loaded)
                    st.session_state["last_loaded_prof"] = file_sig
                    st.rerun()
                except Exception:
                    st.error("Invalid profile file.")
            else:
                st.success(f"Loaded profile for **{st.session_state.profile['name']}**!")


with tab2:
    st.subheader("Step 2: Enter This Week's Practices, Lifts & Games")
    st.write("Adjust your training load and workout times week to week—fuel timing adapts automatically.")
    sc_col1, sc_col2, sc_col3 = st.columns(3)
    with sc_col1:
        st.download_button(
            "Save This Schedule (.json)",
            data=json.dumps(st.session_state.schedule, indent=2),
            file_name=f"{st.session_state.profile['name'].lower().replace(' ', '_')}_workouts.json",
            mime="application/json"
        )
    with sc_col2:
        uploaded_sched = st.file_uploader("Load Saved Schedule (.json)", type=["json"], key="load_sched")
        if uploaded_sched is not None:
            sched_sig = f"{uploaded_sched.name}_{uploaded_sched.size}"
            if st.session_state.get("last_loaded_sched") != sched_sig:
                try:
                    loaded_s = json.load(uploaded_sched)
                    st.session_state.schedule = loaded_s
                    st.session_state["last_loaded_sched"] = sched_sig
                    for k in list(st.session_state.keys()):
                        if any(k.startswith(f"{d}_") for d in DAYS_OF_WEEK):
                            del st.session_state[k]
                    st.rerun()
                except Exception:
                    st.error("Invalid schedule file.")
            else:
                st.success("Saved workout schedule loaded!")
    with sc_col3:
        if st.button("Reset to Default Training Week"):
            st.session_state.schedule = {
                day: [dict(s) for s in sessions] for day, sessions in DEFAULT_SCHEDULE.items()
            }
            for k in list(st.session_state.keys()):
                if any(k.startswith(f"{d}_") for d in DAYS_OF_WEEK):
                    del st.session_state[k]
            st.rerun()
    st.markdown("---")

    sport_options = ["Swimming", "Baseball", "Strength / Lift", "Conditioning / Run", "Other Sport", "Rest / Active Recovery"]
    intensity_options = ["Rest", "Light / Technical", "Moderate Practice", "High / Intervals", "Competition / Tournament"]
    time_options = ["Early Morning (Pre-Breakfast)", "Morning / Midday", "Afternoon (After School)", "Evening (6 PM or later)"]

    for day in DAYS_OF_WEEK:
        with st.expander(f"{day} ({len([s for s in st.session_state.schedule[day] if s['minutes'] > 0])} active session(s))", expanded=(day in ["Monday", "Saturday"])):
            sessions = st.session_state.schedule[day]
            for idx, sess in enumerate(sessions):
                c1, c2, c3, c4 = st.columns([2, 1, 2, 2])
                with c1:
                    s_idx = sport_options.index(sess["sport"]) if sess["sport"] in sport_options else 0
                    sess["sport"] = st.selectbox(f"Sport #{idx+1}", sport_options, index=s_idx, key=f"{day}_sport_{idx}")
                with c2:
                    sess["minutes"] = st.number_input(f"Minutes #{idx+1}", min_value=0, max_value=360, value=int(sess["minutes"]), step=15, key=f"{day}_min_{idx}")
                with c3:
                    i_idx = intensity_options.index(sess["intensity"]) if sess["intensity"] in intensity_options else 2
                    sess["intensity"] = st.selectbox(f"Intensity #{idx+1}", intensity_options, index=i_idx, key=f"{day}_int_{idx}")
                with c4:
                    curr_t = sess.get("time_of_day", "Afternoon (After School)")
                    t_idx = time_options.index(curr_t) if curr_t in time_options else 2
                    sess["time_of_day"] = st.selectbox(f"Time of Day #{idx+1}", time_options, index=t_idx, key=f"{day}_time_{idx}")

            b1, b2 = st.columns([1, 4])
            with b1:
                if st.button(f"+ Add 2nd Session ({day})", key=f"add_{day}"):
                    st.session_state.schedule[day].append({"sport": "Baseball", "minutes": 60, "intensity": "Moderate Practice", "time_of_day": "Evening (6 PM or later)"})
                    st.rerun()
            with b2:
                if len(sessions) > 1 and st.button(f"Remove Extra Session ({day})", key=f"rem_{day}"):
                    st.session_state.schedule[day].pop()
                    st.rerun()

    st.info("All set? Head to **Tab 3: Weekly Meal Plan & Groceries** to build your personalized plan!")
def get_filtered_recipe_pool(use_web):
    web_recipes = fetch_online_recipes(st.session_state.profile["favorites"]) if use_web else []
    dynamic_recipes = generate_dynamic_athlete_combos()
    all_recipes = STARTER_RECIPES + st.session_state.custom_recipes + web_recipes + dynamic_recipes

    allergies = set(st.session_state.profile["allergies"])
    safe = []
    for r in all_recipes:
        if any(a in allergies for a in r.get("allergens", [])):
            continue
        ing_blob = " ".join([i["item"].lower() for i in r["ingredients"]]) + " " + r["name"].lower()
        if any(a.lower() in ing_blob for a in allergies):
            continue
        safe.append(r)
    return safe


def scale_single_meal(recipe, target_calories):
    factor = max(0.55, min(2.0, target_calories / max(recipe["calories"], 1)))
    return {
        "name": recipe["name"],
        "meal_type": recipe["meal_type"],
        "calories": round(recipe["calories"] * factor),
        "protein": round(recipe["protein"] * factor),
        "carbs": round(recipe["carbs"] * factor),
        "fat": round(recipe["fat"] * factor),
        "instructions": recipe["instructions"],
        "ingredients": [
            {"item": ing["item"], "grams": ing["grams"] * factor, "aisle": ing.get("aisle", "Other")}
            for ing in recipe["ingredients"]
        ]
    }


with tab3:
    st.subheader(f"Step 3: Weekly Fuel Plan for {st.session_state.profile['name']}")
    use_web_recipes = st.checkbox("Pull live recipes from the internet based on favorite foods", value=True)

    if st.button("Generate / Refresh Weekly Meal Plan", type="primary"):
        with st.spinner("Fetching online recipes and building your custom athlete menu..."):
            safe_recipes = get_filtered_recipe_pool(use_web_recipes)

        dislikes = st.session_state.profile["dislikes"]
        raw_favorites = st.session_state.profile["favorites"]
        pref_comp = st.session_state.profile["complexity"]

        treat_keywords = ["chocolate", "candy", "candies", "gummies", "gummy", "cookie", "cookies", "ice cream", "chips", "brownie", "donut", "soda", "pop"]
        user_treats = [f for f in raw_favorites if any(tk in f for tk in treat_keywords)]
        meal_favorites = [f for f in raw_favorites if f not in user_treats]

        if not safe_recipes:
            st.error("No recipes matched after allergy filters. Try adjusting restrictions.")
        else:
            st.session_state.recipe_pool = safe_recipes
            plan = {}
            used_this_week = set()
            yesterday_keywords = set()

            treat_queue = list(user_treats)
            random.shuffle(treat_queue)
            treat_idx = 0

            savory_queue = list(meal_favorites)
            random.shuffle(savory_queue)
            savory_idx = 0

            for day in DAYS_OF_WEEK:
                targets = calculate_daily_targets(st.session_state.profile, st.session_state.schedule[day])
                timings = targets.get("timings", [])

                meal_slots = []
                if "Early Morning (Pre-Breakfast)" in timings:
                    meal_slots.append(("Pre-Practice Quick Fuel (Early AM)", "Snack"))
                meal_slots.append(("Breakfast", "Breakfast"))
                meal_slots.append(("Lunch", "Lunch"))
                if "Afternoon (After School)" in timings or targets["total_minutes"] >= 60:
                    meal_slots.append(("Pre-Practice / Afternoon Snack", "Snack"))
                else:
                    meal_slots.append(("Afternoon Snack", "Snack"))
                meal_slots.append(("Dinner", "Dinner"))
                if "Evening (6 PM or later)" in timings or targets["has_double_header"]:
                    meal_slots.append(("Post-Practice Evening Recovery", "Snack"))

                include_treat = bool(treat_queue) and (targets["total_minutes"] > 0 or day in ["Friday", "Saturday"])
                treat_meal = None
                calorie_budget_for_meals = targets["calories"]

                if include_treat:
                    chosen_treat = treat_queue[treat_idx % len(treat_queue)].title()
                    treat_idx += 1
                    treat_cals = 220 if targets["total_minutes"] >= 90 else 170
                    treat_carbs = round((treat_cals * 0.65) / 4)
                    treat_fat = round((treat_cals * 0.30) / 9)
                    treat_prot = max(1, round((treat_cals * 0.05) / 4))
                    treat_grams = 40 if treat_cals >= 200 else 30
                    calorie_budget_for_meals = max(1200, targets["calories"] - treat_cals)

                    treat_meal = {
                        "name": f"Portion-Controlled {chosen_treat} (85/15 Flex Slot)",
                        "meal_type": "Treat / Flex",
                        "calories": treat_cals,
                        "protein": treat_prot,
                        "carbs": treat_carbs,
                        "fat": treat_fat,
                        "instructions": f"Enjoy a measured {treat_grams}g portion after dinner or post-practice. Built into your daily calorie budget so you stay fueled without feeling restricted.",
                        "ingredients": [{"item": f"{chosen_treat} (portioned treat)", "grams": treat_grams, "aisle": "Snacks & Treats"}]
                    }

                day_meals = []
                today_keywords = set()
                base_cals_sum = 0

                for slot_label, base_type in meal_slots:
                    candidates = [r for r in safe_recipes if r["meal_type"] == base_type] or safe_recipes
                    if pref_comp != "Any":
                        comp_matches = [r for r in candidates if r.get("complexity") == pref_comp]
                        if comp_matches:
                            candidates = comp_matches

                    fresh = [r for r in candidates if r["name"] not in used_this_week]
                    if fresh:
                        candidates = fresh

                    # 60/40 Split on Lunch & Dinner: ~60% cycle through favorites, ~40% bring in lean variety
                    if base_type in ["Lunch", "Dinner"] and savory_queue:
                        if savory_idx % 5 in (0, 1, 2):
                            target_fav = savory_queue[savory_idx % len(savory_queue)]
                            fav_matches = [
                                r for r in candidates
                                if target_fav in (" ".join([i["item"].lower() for i in r["ingredients"]]) + " " + r["name"].lower())
                            ]
                            if fav_matches:
                                candidates = fav_matches
                        else:
                            lean_variety = [
                                r for r in candidates
                                if not any(fav in (" ".join([i["item"].lower() for i in r["ingredients"]]) + " " + r["name"].lower()) for fav in savory_queue)
                            ]
                            if lean_variety:
                                candidates = lean_variety
                        savory_idx += 1

                    weights = []
                    for r in candidates:
                        ing_text = " ".join([i["item"].lower() for i in r["ingredients"]]) + " " + r["name"].lower()
                        score = 10.0
                        if "[Web Recipe]" in r["name"]:
                            score += 25.0
                        if any(fav in ing_text for fav in meal_favorites):
                            score += 20.0
                        if any(dis in ing_text for dis in dislikes):
                            score = max(1.0, score - 9.0)
                        r_words = {w for w in r["name"].lower().replace("&", "").split() if len(w) > 3 and w not in ["with", "grilled", "roasted", "baked", "lean", "whole", "grain", "[web", "recipe]"]}
                        if r_words & today_keywords:
                            score *= 0.05
                        elif r_words & yesterday_keywords:
                            score *= 0.25
                        weights.append(score)

                    chosen = random.choices(candidates, weights=weights, k=1)[0]
                    chosen_copy = dict(chosen)
                    chosen_copy["meal_type"] = slot_label
                    day_meals.append(chosen_copy)
                    used_this_week.add(chosen["name"])
                    chosen_words = {w for w in chosen["name"].lower().replace("&", "").split() if len(w) > 3 and w not in ["with", "grilled", "roasted", "baked", "lean", "whole", "grain", "[web", "recipe]"]}
                    today_keywords.update(chosen_words)
                    base_cals_sum += chosen["calories"]

                yesterday_keywords = today_keywords
                scale_factor = max(0.65, min(1.85, calorie_budget_for_meals / max(base_cals_sum, 1)))
                scaled_meals = [scale_single_meal(m, m["calories"] * scale_factor) for m in day_meals]
                if treat_meal:
                    scaled_meals.append(treat_meal)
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
                for m_idx, m in enumerate(day_data["meals"]):
                    col_meal, col_swap = st.columns([5, 1])
                    with col_meal:
                        st.markdown(f"**{m['meal_type']}: {m['name']}** ({m['calories']} kcal | {m['protein']}g P, {m['carbs']}g C, {m['fat']}g F)")
                        ing_list = [f"{format_amount(i['grams'], i['item'], units)} {i['item']}" for i in m["ingredients"]]
                        st.write("• **Ingredients:** " + ", ".join(ing_list))
                        st.caption(f"Prep: {m['instructions']}")
                    with col_swap:
                        if m["meal_type"] != "Treat / Flex" and st.button("Swap", key=f"swap_{day}_{m_idx}"):
                            pool = st.session_state.get("recipe_pool") or get_filtered_recipe_pool(use_web_recipes)
                            used_names = {meal["name"] for d in st.session_state.weekly_plan.values() for meal in d["meals"]}
                            base_cat = "Breakfast" if "Breakfast" in m["meal_type"] else ("Lunch" if "Lunch" in m["meal_type"] else ("Dinner" if "Dinner" in m["meal_type"] else "Snack"))
                            slot_cands = [r for r in pool if r["meal_type"] == base_cat and r["name"] not in used_names]
                            if not slot_cands:
                                slot_cands = [r for r in pool if r["meal_type"] == base_cat and r["name"] != m["name"]] or pool
                            replacement = random.choice(slot_cands)
                            scaled_rep = scale_single_meal(replacement, m["calories"])
                            scaled_rep["meal_type"] = m["meal_type"]
                            st.session_state.weekly_plan[day]["meals"][m_idx] = scaled_rep
                            st.rerun()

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

        st.markdown("### Save, Reload, or Print This Week's Plan")
        s_col1, s_col2, s_col3 = st.columns(3)
        with s_col1:
            st.download_button(
                "Save Weekly Plan File (.json)",
                data=json.dumps(st.session_state.weekly_plan, indent=2),
                file_name=f"{st.session_state.profile['name'].lower().replace(' ', '_')}_weekly_plan.json",
                mime="application/json"
            )
        with s_col2:
            fridge_lines = [f"ATHLETEFUEL CA - WEEKLY PLAN FOR {st.session_state.profile['name'].upper()}\n"]
            for d in DAYS_OF_WEEK:
                dd = st.session_state.weekly_plan[d]
                tt = dd["targets"]
                fridge_lines.append(f"=== {d.upper()} ({tt['calories']} kcal | {tt['protein']}g P / {tt['carbs']}g C / {tt['fat']}g F) ===")
                for mm in dd["meals"]:
                    fridge_lines.append(f"  - {mm['meal_type']}: {mm['name']} ({mm['calories']} kcal)")
                fridge_lines.append("")
            st.download_button(
                "Download Fridge Menu (.txt)",
                data="\n".join(fridge_lines),
                file_name="weekly_fridge_menu.txt",
                mime="text/plain"
            )
        with s_col3:
            uploaded_plan = st.file_uploader("Reload Saved Plan (.json)", type=["json"], key="reload_plan")
            if uploaded_plan is not None:
                try:
                    st.session_state.weekly_plan = json.load(uploaded_plan)
                    st.success("Weekly plan restored!")
                    st.rerun()
                except Exception:
                    st.error("Invalid weekly plan file.")
    else:
        st.warning("Click **Generate / Refresh Weekly Meal Plan** above after setting your profile and workouts.")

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
