# Canadian Nutrient File (CNF) aligned athlete recipe database
# Macros and ingredient gram weights represent a standard 1-serving base (scaled dynamically by app.py)

STARTER_RECIPES = [
    {
        "name": "Maple Berry Overnight Oats",
        "meal_type": "Breakfast",
        "complexity": "Quick (<20 min)",
        "prep_mins": 5,
        "allergens": ["Dairy", "Gluten"],
        "tags": ["pre-swim", "high-carb", "vegetarian"],
        "calories": 540,
        "protein": 28,
        "carbs": 82,
        "fat": 11,
        "ingredients": [
            {"item": "Rolled oats", "grams": 80, "aisle": "Grains & Pasta"},
            {"item": "2% Milk", "grams": 200, "aisle": "Dairy & Eggs"},
            {"item": "Plain Greek yogurt (2%)", "grams": 100, "aisle": "Dairy & Eggs"},
            {"item": "Frozen wild blueberries", "grams": 75, "aisle": "Frozen"},
            {"item": "Pure maple syrup", "grams": 20, "aisle": "Pantry & Condiments"},
            {"item": "Chia seeds", "grams": 10, "aisle": "Grains & Pasta"}
        ],
        "instructions": "Combine oats, milk, Greek yogurt, chia seeds, and maple syrup in a jar. Top with blueberries, stir well, and refrigerate overnight (or at least 4 hours). Eat cold before early swim practice."
    },
    {
        "name": "Scrambled Eggs, Toast & Banana",
        "meal_type": "Breakfast",
        "complexity": "Quick (<20 min)",
        "prep_mins": 10,
        "allergens": ["Eggs", "Gluten"],
        "tags": ["baseball", "balanced", "quick"],
        "calories": 520,
        "protein": 26,
        "carbs": 64,
        "fat": 17,
        "ingredients": [
            {"item": "Large eggs", "grams": 150, "aisle": "Dairy & Eggs"},
            {"item": "Whole wheat bread", "grams": 80, "aisle": "Bakery"},
            {"item": "Banana", "grams": 120, "aisle": "Produce"},
            {"item": "Butter or olive oil", "grams": 8, "aisle": "Pantry & Condiments"}
        ],
        "instructions": "Whisk eggs and scramble in a lightly greased pan over medium-low heat for 3-4 minutes. Serve alongside toasted whole wheat bread and a sliced banana."
    },
    {
        "name": "Peanut Butter Banana Smoothie",
        "meal_type": "Breakfast",
        "complexity": "Quick (<20 min)",
        "prep_mins": 5,
        "allergens": ["Peanuts", "Dairy"],
        "tags": ["pre-swim", "liquid-fuel", "high-calorie"],
        "calories": 610,
        "protein": 32,
        "carbs": 74,
        "fat": 21,
        "ingredients": [
            {"item": "2% Milk", "grams": 300, "aisle": "Dairy & Eggs"},
            {"item": "Banana", "grams": 130, "aisle": "Produce"},
            {"item": "Natural peanut butter", "grams": 30, "aisle": "Pantry & Condiments"},
            {"item": "Whey or plant protein powder", "grams": 25, "aisle": "Supplements & Dry Goods"},
            {"item": "Rolled oats", "grams": 30, "aisle": "Grains & Pasta"}
        ],
        "instructions": "Add all ingredients plus a handful of ice to a blender. Blend on high for 45 seconds until completely smooth. Ideal when appetite is low before early training."
    },
    {
        "name": "Chicken, Rice & Broccoli Power Bowl",
        "meal_type": "Lunch",
        "complexity": "Batch Prep",
        "prep_mins": 25,
        "allergens": ["Soy"],
        "tags": ["high-protein", "gluten-free", "staple"],
        "calories": 640,
        "protein": 48,
        "carbs": 78,
        "fat": 14,
        "ingredients": [
            {"item": "Chicken breast (boneless, skinless)", "grams": 160, "aisle": "Meat & Seafood"},
            {"item": "Jasmine or basmati rice (dry weight)", "grams": 90, "aisle": "Grains & Pasta"},
            {"item": "Broccoli florets", "grams": 120, "aisle": "Produce"},
            {"item": "Olive oil", "grams": 10, "aisle": "Pantry & Condiments"},
            {"item": "Low-sodium soy sauce", "grams": 15, "aisle": "Pantry & Condiments"}
        ],
        "instructions": "Cook rice according to package directions. Dice chicken and sear in olive oil over medium-high heat for 6-7 minutes. Steam or roast broccoli, assemble bowl, and drizzle with soy sauce."
    },
    {
        "name": "Turkey & Cheese Sub with Apple",
        "meal_type": "Lunch",
        "complexity": "Quick (<20 min)",
        "prep_mins": 8,
        "allergens": ["Gluten", "Dairy"],
        "tags": ["tournament", "portable", "baseball"],
        "calories": 580,
        "protein": 36,
        "carbs": 72,
        "fat": 16,
        "ingredients": [
            {"item": "Whole grain sub bun", "grams": 100, "aisle": "Bakery"},
            {"item": "Deli roasted turkey breast", "grams": 110, "aisle": "Meat & Seafood"},
            {"item": "Cheddar cheese", "grams": 30, "aisle": "Dairy & Eggs"},
            {"item": "Spinach and tomato slices", "grams": 50, "aisle": "Produce"},
            {"item": "Apple", "grams": 180, "aisle": "Produce"}
        ],
        "instructions": "Layer turkey, cheddar, spinach, and tomato inside the sub bun. Pack with a whole apple for an easy cooler-friendly tournament or school lunch."
    }
]
STARTER_RECIPES.extend([
    {
        "name": "Tuna Pasta Salad",
        "meal_type": "Lunch",
        "complexity": "Batch Prep",
        "prep_mins": 15,
        "allergens": ["Fish", "Gluten", "Eggs"],
        "tags": ["high-carb", "cold-meal", "tournament"],
        "calories": 610,
        "protein": 39,
        "carbs": 76,
        "fat": 16,
        "ingredients": [
            {"item": "Rotini or penne pasta (dry weight)", "grams": 95, "aisle": "Grains & Pasta"},
            {"item": "Canned light tuna in water (drained)", "grams": 120, "aisle": "Canned & Dry Goods"},
            {"item": "Light mayonnaise", "grams": 20, "aisle": "Pantry & Condiments"},
            {"item": "Diced cucumber & bell pepper", "grams": 80, "aisle": "Produce"}
        ],
        "instructions": "Boil pasta until tender, drain, and rinse under cold water. Toss with flaked tuna, chopped vegetables, light mayo, salt, and pepper. Keeps well in the fridge for 3 days."
    },
    {
        "name": "Beef & Bean Burrito Bowl",
        "meal_type": "Dinner",
        "complexity": "Batch Prep",
        "prep_mins": 25,
        "allergens": ["Dairy"],
        "tags": ["iron-rich", "high-protein", "gluten-free"],
        "calories": 710,
        "protein": 46,
        "carbs": 84,
        "fat": 20,
        "ingredients": [
            {"item": "Extra-lean ground beef", "grams": 150, "aisle": "Meat & Seafood"},
            {"item": "White or brown rice (dry weight)", "grams": 85, "aisle": "Grains & Pasta"},
            {"item": "Black beans (canned, rinsed)", "grams": 80, "aisle": "Canned & Dry Goods"},
            {"item": "Salsa", "grams": 60, "aisle": "Pantry & Condiments"},
            {"item": "Shredded Monterey Jack cheese", "grams": 25, "aisle": "Dairy & Eggs"}
        ],
        "instructions": "Cook rice. Brown ground beef in a skillet with taco seasoning, draining excess liquid. Serve beef over rice with warmed black beans, salsa, and cheese."
    },
    {
        "name": "Baked Salmon, Sweet Potato & Green Beans",
        "meal_type": "Dinner",
        "complexity": "Full Cooking",
        "prep_mins": 30,
        "allergens": ["Fish"],
        "tags": ["anti-inflammatory", "omega-3", "gluten-free"],
        "calories": 660,
        "protein": 42,
        "carbs": 68,
        "fat": 23,
        "ingredients": [
            {"item": "Atlantic salmon fillet", "grams": 160, "aisle": "Meat & Seafood"},
            {"item": "Sweet potato", "grams": 250, "aisle": "Produce"},
            {"item": "Green beans", "grams": 120, "aisle": "Produce"},
            {"item": "Olive oil", "grams": 10, "aisle": "Pantry & Condiments"}
        ],
        "instructions": "Preheat oven to 400F (200C). Cube sweet potato, toss with half the olive oil, and roast for 25 minutes. Place salmon and green beans on the pan for the final 12-14 minutes until salmon flakes easily."
    },
    {
        "name": "Turkey Meatballs & Marinara Pasta",
        "meal_type": "Dinner",
        "complexity": "Full Cooking",
        "prep_mins": 30,
        "allergens": ["Gluten", "Eggs"],
        "tags": ["carb-load", "pre-meet", "swimmer-favorite"],
        "calories": 690,
        "protein": 44,
        "carbs": 92,
        "fat": 15,
        "ingredients": [
            {"item": "Spaghetti or penne (dry weight)", "grams": 110, "aisle": "Grains & Pasta"},
            {"item": "Lean ground turkey", "grams": 150, "aisle": "Meat & Seafood"},
            {"item": "Marinara tomato sauce", "grams": 150, "aisle": "Canned & Dry Goods"},
            {"item": "Olive oil", "grams": 8, "aisle": "Pantry & Condiments"}
        ],
        "instructions": "Form seasoned ground turkey into meatballs and bake at 400F for 18 minutes (or pan-sear). Boil pasta, toss with heated marinara sauce, and top with turkey meatballs."
    },
    {
        "name": "Greek Yogurt Parfait & Granola",
        "meal_type": "Snack",
        "complexity": "Quick (<20 min)",
        "prep_mins": 3,
        "allergens": ["Dairy", "Gluten"],
        "tags": ["recovery", "high-protein", "quick"],
        "calories": 340,
        "protein": 22,
        "carbs": 48,
        "fat": 6,
        "ingredients": [
            {"item": "Plain Greek yogurt (0-2%)", "grams": 175, "aisle": "Dairy & Eggs"},
            {"item": "Low-fat oat granola", "grams": 45, "aisle": "Grains & Pasta"},
            {"item": "Honey or maple syrup", "grams": 12, "aisle": "Pantry & Condiments"},
            {"item": "Mixed berries", "grams": 70, "aisle": "Produce"}
        ],
        "instructions": "Spoon Greek yogurt into a bowl or container, drizzle with honey, and top with berries and granola."
    },
    {
        "name": "Chocolate Milk & Pretzels Recovery",
        "meal_type": "Snack",
        "complexity": "Quick (<20 min)",
        "prep_mins": 1,
        "allergens": ["Dairy", "Gluten"],
        "tags": ["post-swim", "fast-carbs", "double-header"],
        "calories": 360,
        "protein": 17,
        "carbs": 60,
        "fat": 5,
        "ingredients": [
            {"item": "1% Chocolate milk", "grams": 400, "aisle": "Dairy & Eggs"},
            {"item": "Salted pretzels", "grams": 35, "aisle": "Snacks"}
        ],
        "instructions": "Drink cold chocolate milk with salted pretzels within 30 minutes of finishing swim practice or a double-header to rapidly replenish glycogen and sodium."
    },
    {
        "name": "Rice Cakes, Turkey & Banana",
        "meal_type": "Snack",
        "complexity": "Quick (<20 min)",
        "prep_mins": 3,
        "allergens": [],
        "tags": ["gluten-free", "dairy-free", "low-fiber-pre-race"],
        "calories": 310,
        "protein": 18,
        "carbs": 54,
        "fat": 2,
        "ingredients": [
            {"item": "Plain or lightly salted rice cakes", "grams": 28, "aisle": "Snacks"},
            {"item": "Deli sliced turkey breast", "grams": 75, "aisle": "Meat & Seafood"},
            {"item": "Banana", "grams": 115, "aisle": "Produce"}
        ],
        "instructions": "Top rice cakes with sliced turkey and pair with a ripe banana. Low in fat and fiber so it digests easily 60-90 minutes before races or games."
    }
])
