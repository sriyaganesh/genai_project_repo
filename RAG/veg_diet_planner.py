"""
Veg Diet Planner — Streamlit Chatbot
A pure-vegetarian diet assistant tuned for late risers who want to lose weight.

Features
    • Daily meal planner built around YOUR wake-up time (compressed eating
      window / intermittent-fasting style for late risers)
    • Pure-veg recipe retrieval (lightweight BM25 search over a curated recipe corpus)
    • "Cook from what I have at home" — ingredient/pantry-based meal suggestions
    • Weekly plan + consolidated grocery list (download as .txt)
    • Feedback-based personalization (👍/👎 on any recipe reshapes future suggestions)
    • Calorie targets from BMR/TDEE, with a safety cap on how fast weight loss can go

Run:  streamlit run veg_diet_planner.py

Note on the weight-loss goal: losing 2 kg/week is far beyond medically recommended
limits (a safe pace is ~0.5–1 kg/week, i.e. a ~500-1000 kcal/day deficit). This app
still takes your goal seriously — it builds the most aggressive *safe* plan toward
it, explains the math, and suggests pairing diet with exercise / a doctor's
supervision for anything faster.
"""

import io
import json
import math
import os
import random
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, time as dtime
from collections import Counter
from pathlib import Path
from typing import Optional

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

try:
    from openai import OpenAI
    _OPENAI_LIB = True
except ImportError:
    _OPENAI_LIB = False


# ═══════════════════════════════════════════════════════════════════════════════
# Recipe corpus — every item here is pure vegetarian (no egg, meat or fish)
# ═══════════════════════════════════════════════════════════════════════════════
def _r(id, name, meal_type, cuisine, tags, ingredients, calories, protein_g, carbs_g,
       fat_g, prep_min, steps):
    return {
        "id": id, "name": name, "meal_type": meal_type, "cuisine": cuisine,
        "tags": tags, "ingredients": ingredients, "calories": calories,
        "protein_g": protein_g, "carbs_g": carbs_g, "fat_g": fat_g,
        "prep_min": prep_min, "steps": steps,
        "ingredients_line": ", ".join(ingredients),
    }


RECIPES = [
    # ── Breakfast / Brunch ───────────────────────────────────────────────────
    _r("poha", "Vegetable Poha", "breakfast", "Indian", ["quick", "light"],
       ["flattened rice (poha)", "onion", "mustard seeds", "curry leaves", "peanuts",
        "turmeric", "green chili", "lemon", "coriander"],
       220, 5, 40, 6, 15,
       "Rinse poha; temper mustard seeds, curry leaves & peanuts; add onion, turmeric, "
       "chili; fold in poha; finish with lemon & coriander."),
    _r("moong_chilla", "Moong Dal Chilla with Mint Chutney", "breakfast", "Indian",
       ["high-protein", "quick"],
       ["yellow moong dal", "ginger", "green chili", "cumin", "mint", "yogurt"],
       250, 14, 30, 6, 20,
       "Blend soaked moong dal with ginger, chili, cumin into a batter; cook thin "
       "pancakes on a griddle; serve with mint-yogurt chutney."),
    _r("daliya", "Vegetable Daliya (Broken Wheat Porridge)", "breakfast", "Indian",
       ["light", "high-fiber"],
       ["broken wheat", "mixed vegetables", "cumin", "mustard seeds", "turmeric"],
       210, 7, 38, 3, 20,
       "Roast broken wheat lightly; pressure-cook with vegetables, turmeric and a "
       "mustard-cumin tempering."),
    _r("oats_idli", "Oats Idli", "breakfast", "Indian", ["steamed", "low-fat"],
       ["oats", "semolina", "yogurt", "carrot", "mustard seeds", "curry leaves"],
       200, 8, 32, 4, 25,
       "Mix ground oats, semolina, yogurt and grated carrot into a batter; steam in "
       "an idli mould for 12-15 minutes."),
    _r("sprouts_bowl", "Sprouts Salad Bowl", "breakfast", "Indian",
       ["no-cook", "quick", "high-protein", "high-fiber"],
       ["mixed sprouts", "cucumber", "tomato", "onion", "lemon", "chaat masala",
        "coriander"],
       180, 11, 25, 3, 10,
       "Toss steamed or raw sprouts with chopped vegetables, lemon and chaat masala."),
    _r("besan_chilla", "Besan Chilla", "breakfast", "Indian", ["high-protein", "quick"],
       ["besan (chickpea flour)", "onion", "tomato", "green chili", "turmeric", "ajwain"],
       230, 10, 28, 8, 15,
       "Whisk besan with water into a batter, fold in chopped vegetables and spices, "
       "cook thin pancakes on a hot griddle."),
    _r("overnight_oats", "Overnight Oats with Chia & Berries", "breakfast", "Continental",
       ["no-cook", "make-ahead", "quick"],
       ["oats", "chia seeds", "milk", "berries", "honey"],
       260, 9, 40, 7, 5,
       "Mix oats, chia seeds and milk in a jar, refrigerate overnight, top with berries "
       "and a drizzle of honey."),
    _r("upma", "Vegetable Upma", "breakfast", "Indian", ["quick"],
       ["semolina (rava)", "mixed vegetables", "mustard seeds", "curry leaves", "peanuts"],
       240, 6, 40, 7, 20,
       "Roast semolina; temper mustard seeds, curry leaves, peanuts; add vegetables and "
       "water; stir in semolina until fluffy."),
    _r("paneer_wrap", "Paneer Bhurji Wrap", "breakfast", "Indian", ["high-protein"],
       ["paneer", "onion", "tomato", "capsicum", "whole wheat tortilla", "turmeric",
        "cumin"],
       300, 18, 28, 12, 15,
       "Crumble and sauté paneer with onion, tomato, capsicum and spices; roll up in a "
       "warm whole-wheat tortilla."),
    _r("ragi_dosa", "Ragi Dosa", "breakfast", "Indian", ["light", "gluten-free"],
       ["ragi (finger millet) flour", "rice flour", "buttermilk", "cumin", "green chili"],
       190, 5, 34, 3, 15,
       "Whisk ragi flour, rice flour and buttermilk into a thin batter; rest 15 minutes; "
       "cook thin dosas on a hot tawa."),

    # ── Lunch ────────────────────────────────────────────────────────────────
    _r("rajma_chawal", "Rajma Chawal", "lunch", "Indian",
       ["high-protein", "high-fiber", "comfort-food"],
       ["rajma (kidney beans)", "onion", "tomato", "ginger garlic paste", "garam masala",
        "rice"],
       420, 16, 65, 8, 40,
       "Pressure-cook soaked rajma; simmer in an onion-tomato-ginger-garlic gravy with "
       "garam masala; serve over steamed rice."),
    _r("chole", "Chole with Brown Rice", "lunch", "Indian", ["high-protein"],
       ["chickpeas", "onion", "tomato", "chole masala", "ginger", "brown rice"],
       410, 15, 60, 9, 40,
       "Simmer boiled chickpeas in an onion-tomato masala with chole masala; serve over "
       "brown rice."),
    _r("palak_paneer", "Palak Paneer with Roti", "lunch", "Indian",
       ["high-protein", "high-fiber"],
       ["spinach", "paneer", "onion", "tomato", "garlic", "whole wheat roti"],
       380, 18, 30, 18, 30,
       "Blanch and purée spinach; simmer with onion-tomato-garlic base; add paneer "
       "cubes; serve with whole-wheat roti."),
    _r("dal_tadka", "Dal Tadka with Jeera Rice", "lunch", "Indian", ["comfort-food"],
       ["toor dal", "cumin", "garlic", "tomato", "rice"],
       400, 14, 62, 8, 30,
       "Pressure-cook toor dal; temper with cumin, garlic and tomato; serve with cumin "
       "rice."),
    _r("veg_khichdi", "Vegetable Khichdi", "lunch", "Indian",
       ["light", "easy-digest", "one-pot"],
       ["rice", "moong dal", "mixed vegetables", "turmeric", "cumin", "ghee"],
       320, 10, 55, 6, 30,
       "Pressure-cook rice, moong dal, vegetables and turmeric together; finish with a "
       "cumin-ghee tempering."),
    _r("quinoa_pulao", "Quinoa Vegetable Pulao", "lunch", "Fusion",
       ["high-protein", "low-gi"],
       ["quinoa", "mixed vegetables", "cumin", "bay leaf"],
       300, 9, 48, 7, 25,
       "Rinse quinoa; sauté vegetables with cumin and bay leaf; add quinoa and water; "
       "cook until fluffy."),
    _r("mixed_veg_curry", "Mixed Vegetable Curry with Multigrain Roti", "lunch", "Indian",
       ["high-fiber"],
       ["seasonal vegetables", "onion", "tomato", "spices", "multigrain flour"],
       340, 9, 50, 9, 30,
       "Cook seasonal vegetables in an onion-tomato masala; serve with multigrain "
       "rotis."),
    _r("curd_rice", "Curd Rice with Tempering", "lunch", "Indian",
       ["light", "cooling", "quick"],
       ["rice", "yogurt", "mustard seeds", "curry leaves", "pomegranate"],
       280, 8, 45, 6, 15,
       "Mash cooked rice into yogurt; temper with mustard seeds and curry leaves; top "
       "with pomegranate."),
    _r("paneer_tikka_salad", "Paneer Tikka Salad Bowl", "lunch", "Indian",
       ["high-protein", "low-carb"],
       ["paneer", "capsicum", "onion", "yogurt", "mixed greens"],
       320, 22, 15, 18, 25,
       "Marinate paneer and capsicum in spiced yogurt; grill or pan-sear; serve over "
       "mixed greens."),
    _r("masoor_soup", "Lentil Soup with Multigrain Toast", "lunch", "Continental",
       ["light", "high-protein"],
       ["masoor dal", "tomato", "garlic", "cumin", "multigrain bread"],
       290, 13, 42, 6, 25,
       "Simmer masoor dal with tomato, garlic and cumin; blend partially; serve with "
       "toasted multigrain bread."),

    # ── Snacks ───────────────────────────────────────────────────────────────
    _r("makhana", "Roasted Makhana", "snack", "Indian", ["low-cal", "quick", "crunchy"],
       ["makhana (fox nuts)", "ghee", "turmeric", "black pepper"],
       120, 4, 18, 4, 10,
       "Roast makhana in a little ghee with turmeric and black pepper until crisp."),
    _r("hummus_sticks", "Hummus with Carrot & Cucumber Sticks", "snack", "Mediterranean",
       ["no-cook", "high-fiber"],
       ["chickpeas", "tahini", "lemon", "garlic", "carrot", "cucumber"],
       160, 6, 18, 8, 10,
       "Blend chickpeas, tahini, lemon and garlic into hummus; serve with vegetable "
       "sticks."),
    _r("roasted_chana", "Roasted Chana", "snack", "Indian", ["low-cal", "high-protein"],
       ["boiled chickpeas", "chaat masala", "lemon"],
       140, 7, 20, 3, 10,
       "Toss boiled chickpeas with chaat masala and a squeeze of lemon."),
    _r("greek_yogurt_nuts", "Greek Yogurt with Nuts & Honey", "snack", "Continental",
       ["no-cook", "quick", "high-protein"],
       ["greek yogurt", "almonds", "walnuts", "honey"],
       190, 12, 15, 9, 5,
       "Top greek yogurt with chopped nuts and a drizzle of honey."),
    _r("fruit_chaat", "Fruit Chaat", "snack", "Indian", ["no-cook", "low-cal"],
       ["apple", "papaya", "pomegranate", "chaat masala", "lemon"],
       110, 2, 26, 0, 10,
       "Chop seasonal fruit; toss with chaat masala and lemon juice."),
    _r("sprouted_moong_salad", "Sprouted Moong Salad", "snack", "Indian",
       ["no-cook", "high-protein"],
       ["sprouted moong", "onion", "tomato", "lemon", "chaat masala"],
       130, 9, 18, 2, 10,
       "Toss sprouted moong with chopped onion, tomato, lemon and chaat masala."),
    _r("chaas", "Masala Buttermilk (Chaas)", "snack", "Indian",
       ["no-cook", "cooling", "low-cal"],
       ["yogurt", "water", "cumin", "ginger", "mint"],
       60, 3, 6, 2, 5,
       "Blend yogurt, water, roasted cumin, ginger and mint; serve chilled."),
    _r("veg_sandwich", "Vegetable Sandwich (Whole Wheat)", "snack", "Indian", ["quick"],
       ["whole wheat bread", "cucumber", "tomato", "onion", "mint chutney"],
       210, 6, 34, 5, 10,
       "Layer sliced vegetables and mint chutney between whole-wheat bread slices."),

    # ── Dinner (kept lighter, for weight loss + late-riser compressed window) ──
    _r("veg_clear_soup", "Vegetable Clear Soup", "dinner", "Continental",
       ["light", "low-cal"],
       ["mixed vegetables", "garlic", "ginger", "black pepper", "vegetable stock"],
       90, 3, 14, 2, 20,
       "Simmer chopped vegetables in stock with garlic, ginger and pepper."),
    _r("paneer_skewers", "Grilled Paneer & Vegetable Skewers", "dinner", "Indian",
       ["high-protein", "low-carb"],
       ["paneer", "capsicum", "onion", "tomato", "yogurt"],
       250, 20, 10, 14, 25,
       "Marinate paneer and vegetables in spiced yogurt; skewer and grill or pan-sear."),
    _r("moong_soup", "Moong Dal Soup", "dinner", "Indian", ["light", "easy-digest"],
       ["yellow moong dal", "cumin", "turmeric", "ginger"],
       150, 9, 20, 3, 20,
       "Simmer moong dal with cumin, turmeric and ginger until soft; blend lightly."),
    _r("tofu_stirfry", "Stir-Fried Tofu and Vegetables", "dinner", "Asian",
       ["high-protein", "low-carb"],
       ["tofu", "broccoli", "capsicum", "soy sauce", "garlic"],
       220, 16, 14, 11, 20,
       "Pan-sear cubed tofu; stir-fry with broccoli, capsicum, garlic and soy sauce."),
    _r("soba_noodles", "Vegetable Soba Noodles", "dinner", "Asian", ["light"],
       ["soba noodles", "mixed vegetables", "soy sauce", "sesame"],
       280, 8, 45, 6, 20,
       "Boil soba noodles; stir-fry with mixed vegetables, soy sauce and a dash of "
       "sesame oil."),
    _r("palak_soup", "Palak Soup", "dinner", "Continental",
       ["light", "low-cal", "high-fiber"],
       ["spinach", "garlic", "onion", "black pepper"],
       100, 4, 12, 3, 15,
       "Sauté onion and garlic, add spinach and stock, simmer, then blend smooth."),
    _r("methi_thepla", "Methi Thepla with Curd", "dinner", "Indian", ["light"],
       ["fenugreek leaves", "whole wheat flour", "yogurt", "spices"],
       260, 8, 38, 8, 25,
       "Knead fenugreek leaves, whole-wheat flour and spices into a dough; roll thin "
       "and cook on a griddle; serve with curd."),
    _r("millet_khichdi", "Millet Vegetable Khichdi", "dinner", "Indian",
       ["light", "high-fiber", "gluten-free"],
       ["foxtail millet", "moong dal", "mixed vegetables", "cumin"],
       260, 9, 42, 5, 30,
       "Pressure-cook foxtail millet with moong dal, vegetables and a cumin tempering."),

    # ── On-waking drinks (offered first thing, especially useful for late risers) ──
    _r("lemon_water", "Warm Lemon Honey Water", "drink", "Indian",
       ["detox", "no-cook", "low-cal"], ["lemon", "honey", "warm water"],
       30, 0, 8, 0, 5, "Squeeze lemon and stir in honey with warm water."),
    _r("jeera_water", "Jeera (Cumin) Water", "drink", "Indian",
       ["detox", "digestion", "low-cal"], ["cumin seeds", "water"],
       5, 0, 1, 0, 5, "Boil cumin seeds in water for 3-4 minutes; strain and sip warm."),
    _r("green_smoothie", "Green Detox Smoothie", "drink", "Continental",
       ["detox", "no-cook"], ["spinach", "cucumber", "apple", "mint", "lemon"],
       120, 2, 28, 1, 10, "Blend spinach, cucumber, apple, mint and lemon with water."),
    _r("coconut_water", "Coconut Water", "drink", "Indian",
       ["hydrating", "low-cal"], ["coconut water"],
       45, 1, 9, 0, 2, "Serve fresh coconut water chilled."),
    _r("ajwain_water", "Ajwain (Carom) Water", "drink", "Indian",
       ["detox", "digestion"], ["carom seeds", "water"],
       5, 0, 1, 0, 5, "Boil carom seeds in water for a few minutes; strain and sip warm."),
]

RECIPES_BY_ID = {r["id"]: r for r in RECIPES}
DRINK_RECIPES = [r for r in RECIPES if r["meal_type"] == "drink"]


# ═══════════════════════════════════════════════════════════════════════════════
# Lightweight retrieval: self-contained BM25 (no external dependency required)
# ═══════════════════════════════════════════════════════════════════════════════
_STOP = {
    "the", "a", "an", "of", "and", "or", "to", "in", "is", "are", "for", "on",
    "with", "as", "by", "at", "it", "this", "that", "i", "me", "my", "some",
    "have", "has", "do", "does", "can", "want", "would", "like", "please",
}


def _tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP]


class BM25Lite:
    """Minimal BM25 (Okapi) implementation over the recipe corpus's searchable text."""

    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self._toks = [_tokenize(d) for d in docs]
        self._len = [len(t) for t in self._toks]
        self._avglen = (sum(self._len) / len(self._len)) if self._len else 0.0
        self._freqs = [Counter(t) for t in self._toks]
        df: Counter = Counter()
        for t in self._toks:
            df.update(set(t))
        n = len(docs)
        self._idf = {
            term: math.log(1 + (n - dfi + 0.5) / (dfi + 0.5)) for term, dfi in df.items()
        }

    def scores(self, query: str) -> list[float]:
        q = _tokenize(query)
        out = []
        for i, freqs in enumerate(self._freqs):
            s = 0.0
            for term in q:
                if term not in freqs:
                    continue
                idf = self._idf.get(term, 0.0)
                tf = freqs[term]
                denom = tf + self.k1 * (1 - self.b + self.b * (self._len[i] / (self._avglen or 1)))
                s += idf * (tf * (self.k1 + 1)) / (denom or 1)
            out.append(s)
        return out


@st.cache_resource(show_spinner=False)
def _recipe_index() -> BM25Lite:
    docs = [f"{r['name']} {r['cuisine']} {' '.join(r['tags'])} {r['ingredients_line']}"
            for r in RECIPES]
    return BM25Lite(docs)


def search_recipes(query: str, k: int = 5, pool: Optional[list[dict]] = None) -> list[dict]:
    """BM25 search restricted to `pool` (defaults to the full corpus)."""
    pool = pool if pool is not None else RECIPES
    if not query.strip():
        return pool[:k]
    idx = _recipe_index()
    all_scores = idx.scores(query)
    id_to_score = {RECIPES[i]["id"]: s for i, s in enumerate(all_scores)}
    ranked = sorted(pool, key=lambda r: id_to_score.get(r["id"], 0.0), reverse=True)
    return ranked[:k]


def pantry_overlap(recipe: dict, pantry: list[str]) -> tuple[float, list[str]]:
    """Fraction of a recipe's ingredients present in the pantry, + list of missing ones."""
    if not pantry:
        return 0.0, list(recipe["ingredients"])
    pantry_norm = [p.strip().lower() for p in pantry if p.strip()]
    have, missing = [], []
    for ing in recipe["ingredients"]:
        ing_l = ing.lower()
        if any(p in ing_l or ing_l in p for p in pantry_norm):
            have.append(ing)
        else:
            missing.append(ing)
    frac = len(have) / len(recipe["ingredients"]) if recipe["ingredients"] else 0.0
    return frac, missing


def excluded(recipe: dict, dislikes: list[str], allergies: list[str],
             disliked_ids: set) -> bool:
    if recipe["id"] in disliked_ids:
        return True
    haystack = f"{recipe['name']} {recipe['ingredients_line']} {' '.join(recipe['tags'])}".lower()
    for bad in list(dislikes) + list(allergies):
        b = bad.strip().lower()
        if b and b in haystack:
            return True
    return False


# ═══════════════════════════════════════════════════════════════════════════════
# Feedback persistence
# ═══════════════════════════════════════════════════════════════════════════════
FEEDBACK_PATH = Path(__file__).with_name("veg_diet_feedback.json")


def load_feedback() -> dict:
    if FEEDBACK_PATH.exists():
        try:
            return json.loads(FEEDBACK_PATH.read_text())
        except Exception:
            pass
    return {"liked": [], "disliked": []}


def save_feedback(fb: dict):
    try:
        FEEDBACK_PATH.write_text(json.dumps(fb, indent=2))
    except Exception:
        pass


def record_feedback(recipe_id: str, liked: bool):
    fb = st.session_state.feedback
    for bucket in ("liked", "disliked"):
        if recipe_id in fb[bucket]:
            fb[bucket].remove(recipe_id)
    fb["liked" if liked else "disliked"].append(recipe_id)
    save_feedback(fb)


def liked_tags_from_feedback(fb: dict, top_n: int = 5) -> list[str]:
    tags = Counter()
    for rid in fb.get("liked", []):
        r = RECIPES_BY_ID.get(rid)
        if r:
            tags.update(r["tags"])
    return [t for t, _ in tags.most_common(top_n)]


# ═══════════════════════════════════════════════════════════════════════════════
# Calorie targets (BMR/TDEE) with a safety cap on weight-loss rate
# ═══════════════════════════════════════════════════════════════════════════════
ACTIVITY_FACTORS = {
    "Sedentary (little/no exercise)": 1.20,
    "Light (1-3 days/week)": 1.375,
    "Moderate (3-5 days/week)": 1.55,
    "Active (6-7 days/week)": 1.725,
    "Very active (hard exercise/physical job)": 1.90,
}
KCAL_PER_KG_FAT = 7700
SAFE_MAX_DAILY_DEFICIT = 1000  # ≈0.9 kg/week, the top of medically-recommended range


@dataclass
class UserProfile:
    wake_time: dtime = dtime(9, 0)
    age: int = 30
    gender: str = "Female"
    height_cm: float = 165.0
    weight_kg: float = 70.0
    activity_level: str = "Sedentary (little/no exercise)"
    target_rate_kg_per_week: float = 1.0
    dislikes: list = field(default_factory=list)
    allergies: list = field(default_factory=list)
    pantry: list = field(default_factory=list)


def compute_targets(p: UserProfile) -> dict:
    if p.gender == "Male":
        bmr = 10 * p.weight_kg + 6.25 * p.height_cm - 5 * p.age + 5
        min_cal = 1500
    else:
        bmr = 10 * p.weight_kg + 6.25 * p.height_cm - 5 * p.age - 161
        min_cal = 1200

    tdee = bmr * ACTIVITY_FACTORS[p.activity_level]
    requested_daily_deficit = (p.target_rate_kg_per_week * KCAL_PER_KG_FAT) / 7
    capped_daily_deficit = min(requested_daily_deficit, SAFE_MAX_DAILY_DEFICIT)
    target_calories = tdee - capped_daily_deficit
    capped = capped_daily_deficit < requested_daily_deficit - 1

    if target_calories < min_cal:
        target_calories = min_cal
        capped_daily_deficit = max(tdee - min_cal, 0)
        capped = True

    weekly_loss_kg = (capped_daily_deficit * 7) / KCAL_PER_KG_FAT
    return {
        "bmr": round(bmr), "tdee": round(tdee),
        "target_calories": round(target_calories),
        "min_cal": min_cal, "capped": capped,
        "weekly_loss_kg": round(weekly_loss_kg, 2),
        "requested_weekly_loss_kg": p.target_rate_kg_per_week,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Wake-time → meal schedule (compressed window for late risers, IF-style)
# ═══════════════════════════════════════════════════════════════════════════════
def get_meal_slots(wake_time: dtime) -> list[tuple]:
    """Returns [(slot_name, minutes_after_waking, pct_of_daily_calories, meal_types)]."""
    h = wake_time.hour + wake_time.minute / 60
    if h < 7:
        return [
            ("Breakfast", 30, 0.20, ["breakfast"]),
            ("Mid-Morning Snack", 180, 0.10, ["snack"]),
            ("Lunch", 300, 0.30, ["lunch"]),
            ("Evening Snack", 480, 0.10, ["snack"]),
            ("Dinner", 660, 0.30, ["dinner", "lunch"]),
        ]
    elif h < 10:
        return [
            ("Breakfast", 45, 0.25, ["breakfast"]),
            ("Lunch", 240, 0.35, ["lunch"]),
            ("Evening Snack", 420, 0.10, ["snack"]),
            ("Dinner", 600, 0.30, ["dinner", "lunch"]),
        ]
    elif h < 13:
        return [
            ("Brunch", 60, 0.35, ["breakfast", "lunch"]),
            ("Afternoon Meal", 240, 0.20, ["lunch", "snack"]),
            ("Evening Snack", 360, 0.10, ["snack"]),
            ("Light Dinner", 480, 0.35, ["dinner"]),
        ]
    else:
        return [
            ("Brunch", 60, 0.45, ["breakfast", "lunch"]),
            ("Light Snack", 240, 0.15, ["snack"]),
            ("Light Dinner", 420, 0.40, ["dinner"]),
        ]


def add_minutes(t: dtime, minutes: int) -> str:
    dt = datetime.combine(datetime.today(), t) + timedelta(minutes=minutes)
    return dt.strftime("%I:%M %p").lstrip("0")


# ═══════════════════════════════════════════════════════════════════════════════
# Plan builders
# ═══════════════════════════════════════════════════════════════════════════════
def _score_candidate(r, slot_kcal, pantry, prioritize_pantry, liked_tags, rng):
    cal_score = -abs(r["calories"] - slot_kcal) / 40
    pantry_score = pantry_overlap(r, pantry)[0] * 35 if prioritize_pantry else 0.0
    tag_score = 12 if any(t in liked_tags for t in r["tags"]) else 0.0
    return cal_score + pantry_score + tag_score + rng.random() * 4


def build_daily_plan(day_index: int, target_calories: int, wake_time: dtime,
                      pantry: list[str], prioritize_pantry: bool, dislikes: list[str],
                      allergies: list[str], disliked_ids: set, liked_tags: list[str],
                      used_ids: set) -> dict:
    rng = random.Random(day_index * 97 + 13)
    slots = get_meal_slots(wake_time)
    drink = rng.choice(DRINK_RECIPES)

    meals = []
    for slot_name, offset, pct, mealtypes in slots:
        slot_kcal = target_calories * pct
        candidates = [r for r in RECIPES if r["meal_type"] in mealtypes]
        candidates = [r for r in candidates if not excluded(r, dislikes, allergies, disliked_ids)]
        if not candidates:
            continue
        fresh = [r for r in candidates if r["id"] not in used_ids]
        pool = fresh if fresh else candidates
        best = max(pool, key=lambda r: _score_candidate(r, slot_kcal, pantry, prioritize_pantry, liked_tags, rng))
        used_ids.add(best["id"])
        meals.append({
            "slot": slot_name, "time": add_minutes(wake_time, offset),
            "recipe": best, "target_kcal": round(slot_kcal),
        })

    total_kcal = drink["calories"] + sum(m["recipe"]["calories"] for m in meals)
    return {"drink": drink, "meals": meals, "total_kcal": total_kcal}


def build_weekly_plan(target_calories: int, wake_time: dtime, pantry: list[str],
                       prioritize_pantry: bool, dislikes: list[str], allergies: list[str],
                       disliked_ids: set, liked_tags: list[str]) -> list[dict]:
    used_ids: set = set()
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    plan = []
    for i, day in enumerate(days):
        d = build_daily_plan(i, target_calories, wake_time, pantry, prioritize_pantry,
                              dislikes, allergies, disliked_ids, liked_tags, used_ids)
        d["day"] = day
        plan.append(d)
    return plan


_CATEGORY_KEYWORDS = [
    ("Vegetables & Fruits", ["onion", "tomato", "spinach", "cucumber", "carrot", "capsicum",
     "broccoli", "apple", "papaya", "pomegranate", "lemon", "ginger", "garlic", "chili",
     "coriander", "mint", "curry leaves", "fenugreek", "vegetables", "berries"]),
    ("Dairy & Paneer", ["paneer", "yogurt", "curd", "milk", "ghee", "buttermilk"]),
    ("Grains, Flours & Pulses", ["rice", "poha", "dal", "wheat", "besan", "semolina",
     "oats", "quinoa", "millet", "ragi", "noodles", "bread", "tortilla", "chickpeas",
     "rajma", "moong", "chana", "flour"]),
    ("Spices & Condiments", ["mustard seeds", "cumin", "turmeric", "garam masala",
     "chaat masala", "chole masala", "ajwain", "carom", "soy sauce", "tahini", "honey",
     "black pepper", "sesame"]),
]


def categorize_ingredient(item: str) -> str:
    il = item.lower()
    for cat, keys in _CATEGORY_KEYWORDS:
        if any(k in il for k in keys):
            return cat
    return "Nuts, Seeds & Others"


def build_grocery_list(weekly_plan: list[dict], pantry: list[str]) -> dict:
    counts = Counter()
    for day in weekly_plan:
        recipes = [day["drink"]] + [m["recipe"] for m in day["meals"]]
        for r in recipes:
            for ing in r["ingredients"]:
                counts[ing] += 1

    pantry_norm = [p.strip().lower() for p in pantry if p.strip()]
    needed = {ing: n for ing, n in counts.items()
              if not any(p in ing.lower() or ing.lower() in p for p in pantry_norm)}

    grouped: dict = {}
    for ing, n in needed.items():
        grouped.setdefault(categorize_ingredient(ing), []).append((ing, n))
    for cat in grouped:
        grouped[cat].sort(key=lambda x: -x[1])
    return grouped


# ═══════════════════════════════════════════════════════════════════════════════
# LLM client (OpenAI, optional — app works without it via templated responses)
# ═══════════════════════════════════════════════════════════════════════════════
MODEL = "gpt-4o-mini"


@st.cache_resource(show_spinner=False)
def _get_client():
    return OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))


def llm(prompt: str, system: str = "", max_tokens: int = 500) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    resp = _get_client().chat.completions.create(
        model=MODEL, max_tokens=max_tokens, messages=messages
    )
    return resp.choices[0].message.content.strip()


# ═══════════════════════════════════════════════════════════════════════════════
# Chat: intent detection + response builders (retrieval-grounded)
# ═══════════════════════════════════════════════════════════════════════════════
def detect_intent(text: str) -> str:
    t = text.lower()
    if any(p in t for p in ["i have ", "at home", "with just", "only have", "i've got",
                             "i got", "using what"]):
        return "pantry"
    if any(p in t for p in ["week", "7 day", "seven day", "grocery", "shopping list"]):
        return "weekly"
    if any(p in t for p in ["don't like", "dont like", "hate", "allerg", "avoid",
                             "i liked", "loved it", "not a fan", "too spicy", "favou",
                             "favorite"]):
        return "feedback"
    if any(p in t for p in ["today", "what should i eat", "daily plan", "plan for today",
                             "my day", "wake up", "woke up"]):
        return "daily"
    return "recipe"


def extract_ingredients(text: str) -> list[str]:
    t = text.lower()
    triggers = ["i have ", "at home i have ", "with just ", "only have ", "i've got ",
                "i got ", "using what i have", "using "]
    after = t
    for trig in triggers:
        if trig in t:
            after = t.split(trig, 1)[1]
            break
    after = re.split(r"[.?!]", after)[0]
    parts = re.split(r",| and ", after)
    return [p.strip(" .") for p in parts if p.strip() and len(p.strip()) > 1]


def handle_daily(profile: UserProfile, targets: dict, fb: dict) -> str:
    liked_tags = liked_tags_from_feedback(fb)
    disliked_ids = set(fb.get("disliked", []))
    plan = build_daily_plan(datetime.today().timetuple().tm_yday, targets["target_calories"],
                             profile.wake_time, profile.pantry, bool(profile.pantry),
                             profile.dislikes, profile.allergies, disliked_ids, liked_tags,
                             set())
    lines = [f"**Today's plan** — target ≈ **{targets['target_calories']} kcal** "
             f"(wake-up {profile.wake_time.strftime('%I:%M %p').lstrip('0')})\n"]
    d = plan["drink"]
    lines.append(f"🌿 **On waking:** {d['name']} — {d['calories']} kcal")
    for m in plan["meals"]:
        r = m["recipe"]
        lines.append(
            f"\n**{m['time']} · {m['slot']}** — {r['name']} "
            f"({r['calories']} kcal, {r['protein_g']}g protein, {r['prep_min']} min)\n"
            f"> {r['ingredients_line']}"
        )
    lines.append(f"\n**Total ≈ {plan['total_kcal']} kcal** vs target {targets['target_calories']} kcal.")
    return "\n".join(lines)


def handle_pantry(query_ingredients: list[str], dislikes, allergies, disliked_ids,
                   top_k: int = 5) -> str:
    scored = []
    for r in RECIPES:
        if r["meal_type"] == "drink" or excluded(r, dislikes, allergies, disliked_ids):
            continue
        overlap, missing = pantry_overlap(r, query_ingredients)
        if overlap <= 0:
            continue
        scored.append((overlap, missing, r))
    scored.sort(key=lambda x: -x[0])
    if not scored:
        return ("I couldn't match those ingredients to a recipe in my list. Try "
                "naming a few core items (e.g. *paneer, spinach, rice*), or check the "
                "🍳 Recipe Finder tab for the full ingredient list per recipe.")
    lines = [f"Using **{', '.join(query_ingredients)}**, here's what you can make:\n"]
    for overlap, missing, r in scored[:top_k]:
        pct = round(overlap * 100)
        miss_txt = f" · missing: {', '.join(missing)}" if missing else " · you have everything!"
        lines.append(f"- **{r['name']}** ({r['calories']} kcal, {pct}% match){miss_txt}")
    return "\n".join(lines)


def handle_recipe_query(query: str, dislikes, allergies, disliked_ids, has_key: bool,
                         top_k: int = 4) -> str:
    pool = [r for r in RECIPES if not excluded(r, dislikes, allergies, disliked_ids)]
    results = search_recipes(query, k=top_k, pool=pool)
    if not results:
        return "No matching pure-veg recipes found — try a different keyword."
    context = "\n".join(
        f"- {r['name']} ({r['meal_type']}, {r['calories']} kcal): {r['ingredients_line']}. "
        f"Steps: {r['steps']}" for r in results
    )
    if has_key:
        try:
            return llm(
                f"Using ONLY the pure-vegetarian recipes below, answer the user's message "
                f"helpfully and concisely (a few sentences, may use a short list). Never "
                f"suggest egg, meat or fish.\n\nRecipes:\n{context}\n\nUser: {query}",
                system="You are a friendly pure-vegetarian diet coach chatbot.",
            )
        except Exception as exc:
            return f"(LLM error, showing raw matches instead: {exc})\n\n{context}"
    lines = [f"Here's what I found for **{query}**:\n"]
    for r in results:
        lines.append(f"- **{r['name']}** — {r['calories']} kcal, {r['prep_min']} min. "
                      f"{r['steps']}")
    return "\n".join(lines)


def handle_feedback(text: str) -> str:
    match = None
    for r in RECIPES:
        if r["name"].lower() in text.lower():
            match = r
            break
    negative = any(w in text.lower() for w in
                    ["don't", "dont", "hate", "not a fan", "too spicy", "avoid", "allerg"])
    if match:
        record_feedback(match["id"], liked=not negative)
        verb = "won't suggest it again" if negative else "will suggest it more often"
        return f"Got it — noted your feedback on **{match['name']}**, I {verb}."
    # No exact recipe name — try to capture a disliked ingredient/tag instead.
    ingredient_hits = [w for r in RECIPES for w in r["ingredients"] if w in text.lower()]
    if ingredient_hits and negative:
        item = ingredient_hits[0]
        if item not in st.session_state.profile.dislikes:
            st.session_state.profile.dislikes.append(item)
        return f"Understood — I'll avoid **{item}** in future suggestions."
    return ("Thanks! Tell me a specific recipe name (e.g. \"I didn't like the Paneer "
            "Bhurji Wrap\") or an ingredient to avoid, and I'll remember it.")


def handle_weekly_summary() -> str:
    return ("A full 7-day plan with a consolidated grocery list is best viewed in the "
            "**📅 Weekly Plan & Grocery List** tab — head there and click *Generate*.")


def route_chat(text: str, profile: UserProfile, targets: dict, has_key: bool) -> str:
    fb = st.session_state.feedback
    disliked_ids = set(fb.get("disliked", []))
    intent = detect_intent(text)
    if intent == "pantry":
        ingredients = extract_ingredients(text)
        return handle_pantry(ingredients, profile.dislikes, profile.allergies, disliked_ids)
    if intent == "weekly":
        return handle_weekly_summary()
    if intent == "feedback":
        return handle_feedback(text)
    if intent == "daily":
        return handle_daily(profile, targets, fb)
    return handle_recipe_query(text, profile.dislikes, profile.allergies, disliked_ids, has_key)


# ═══════════════════════════════════════════════════════════════════════════════
# UI
# ═══════════════════════════════════════════════════════════════════════════════
CSS = """
<style>
.stApp { background:#0a1f38 !important; color:#cbd5e1; }
.main .block-container { padding-top:1rem; max-width:1080px; }
h1,h2,h3 { color:#fff !important; }
.stApp p, .stApp li, .stApp span { color:#cbd5e1; }
hr { border-color:rgba(255,255,255,0.1) !important; }
.stTextArea textarea, .stTextInput input, .stNumberInput input {
    background:#0d2744 !important; color:#e2e8f0 !important;
    border:1.5px solid #1e4a3a !important; border-radius:8px !important;
}
.stTextArea label, .stTextInput label, .stSelectbox label, .stNumberInput label,
.stSlider label, .stTimeInput label { color:#e2e8f0 !important; font-weight:600; }
.stSelectbox > div > div { background:#0d2744 !important; color:#e2e8f0 !important;
    border-color:#1e4a3a !important; }
.stButton button, .stFormSubmitButton button, .stDownloadButton button {
    background:linear-gradient(135deg,#15803d,#16a34a) !important; color:#fff !important;
    border:none !important; border-radius:8px !important; font-weight:700 !important; }
[data-testid="stExpander"] details { background:#0d2744 !important; border-radius:10px !important;
    border:1px solid rgba(255,255,255,0.08) !important; }
[data-testid="stExpander"] summary { color:#e2e8f0 !important; font-weight:600; }
[data-testid="stMetric"] { background:#112d4e; border:1px solid rgba(255,255,255,0.08);
    border-radius:10px; padding:12px 14px; }
[data-testid="stMetricValue"], [data-testid="stMetricLabel"] { color:#e2e8f0 !important; }
[data-testid="stChatMessage"] { background:#0d2744; border-radius:10px; }

/* Section nav (replaces st.tabs so st.chat_input can pin to the page bottom) */
[data-testid="stSegmentedControl"] { margin-bottom: 6px; }
[data-testid="stSegmentedControl"] label { background:#0d2744 !important; color:#cbd5e1 !important;
    border-color:rgba(255,255,255,0.12) !important; }
[data-testid="stSegmentedControl"] label[aria-checked="true"] {
    background:#164a2e !important; color:#fff !important; }

/* Scrollable chat history pane sits above the pinned input, auto-scrolls to newest message */
[data-testid="stVerticalBlockBorderWrapper"]:has([data-testid="stChatMessage"]) {
    background:#08192e; border-color:rgba(255,255,255,0.08) !important;
}

/* Chat input pinned to the bottom of the viewport (only true when not nested in a tab/column) */
[data-testid="stChatInput"] { background:#0a1f38 !important; }
[data-testid="stBottomBlockContainer"] { background:#0a1f38 !important; }
</style>
"""


def _recipe_card(r: dict, color: str = "#16a34a", key_prefix: str = ""):
    st.markdown(
        f'<div style="background:#112d4e;border-left:5px solid {color};border-radius:10px;'
        f'padding:14px 18px;margin:8px 0;">'
        f'<b style="color:#fff;font-size:15px;">{r["name"]}</b> '
        f'<span style="color:#94a3b8;font-size:12px;">· {r["meal_type"]} · {r["cuisine"]}</span><br>'
        f'<span style="color:#cbd5e1;font-size:13px;">{r["calories"]} kcal · {r["protein_g"]}g '
        f'protein · {r["prep_min"]} min</span><br>'
        f'<span style="color:#94a3b8;font-size:12px;">{r["ingredients_line"]}</span><br>'
        f'<span style="color:#cbd5e1;font-size:13px;">{r["steps"]}</span>'
        f'</div>', unsafe_allow_html=True,
    )
    c1, c2, _ = st.columns([1, 1, 6])
    with c1:
        if st.button("👍", key=f"{key_prefix}_like_{r['id']}"):
            record_feedback(r["id"], liked=True)
            st.toast(f"Liked {r['name']}")
    with c2:
        if st.button("👎", key=f"{key_prefix}_dislike_{r['id']}"):
            record_feedback(r["id"], liked=False)
            st.toast(f"Won't suggest {r['name']} again")


def tab_chat(profile: UserProfile, targets: dict, has_key: bool):
    st.markdown("### 💬 Chat with your Veg Diet Planner")
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = [{
            "role": "assistant",
            "content": (
                "Hi! I'm your pure-veg diet planner 🥗. I can:\n"
                "- Build **today's meal plan** around your wake-up time (\"what should I eat today?\")\n"
                "- Suggest meals from **what's at home** (\"I have paneer, spinach and rice\")\n"
                "- Find **pure-veg recipes** (\"give me a high-protein breakfast\")\n"
                "- Remember your **feedback** (\"I didn't like the Palak Soup\")\n"
                "- Build a **weekly plan + grocery list** (see that tab)\n\n"
                "Set your wake-up time and body stats in the sidebar first for accurate calorie targets."
            ),
        }]

    # Fixed-height, auto-scrolling pane: history and any newly-added messages always render
    # here, in order — never below a floating input box.
    history_box = st.container(height=520, border=True)
    with history_box:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    # Called at the top level (not nested inside st.tabs/columns), so Streamlit pins this
    # to the bottom of the page — a stable, ChatGPT-style input that never drifts.
    prompt = st.chat_input("Ask about today's meals, recipes, or what to cook with what you have…")
    if prompt:
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with history_box:
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                with st.spinner("Thinking…"):
                    try:
                        reply = route_chat(prompt, profile, targets, has_key)
                    except Exception as exc:
                        reply = f"Something went wrong: {exc}"
                st.markdown(reply)
        st.session_state.chat_history.append({"role": "assistant", "content": reply})


def tab_recipe_finder(profile: UserProfile):
    st.markdown("### 🍳 Recipe Finder")
    fb = st.session_state.feedback
    disliked_ids = set(fb.get("disliked", []))

    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        query = st.text_input("Search (e.g. \"high protein breakfast\")", key="rf_query")
    with c2:
        meal_type = st.selectbox("Meal type", ["Any", "breakfast", "lunch", "snack", "dinner", "drink"])
    with c3:
        max_prep = st.slider("Max prep time (min)", 5, 45, 45)

    prioritize_pantry = st.checkbox(
        "🏠 Prioritize what I have at home (uses pantry from sidebar)", value=bool(profile.pantry)
    )

    pool = [r for r in RECIPES if not excluded(r, profile.dislikes, profile.allergies, disliked_ids)
            and r["prep_min"] <= max_prep]
    if meal_type != "Any":
        pool = [r for r in pool if r["meal_type"] == meal_type]

    results = search_recipes(query, k=8, pool=pool)
    if prioritize_pantry and profile.pantry:
        results = sorted(results, key=lambda r: -pantry_overlap(r, profile.pantry)[0])

    if not results:
        st.info("No recipes match those filters.")
    for r in results:
        _recipe_card(r, key_prefix="finder")
        if prioritize_pantry and profile.pantry:
            overlap, missing = pantry_overlap(r, profile.pantry)
            if missing:
                st.caption(f"🛒 You'd still need: {', '.join(missing)}")


def tab_weekly(profile: UserProfile, targets: dict):
    st.markdown("### 📅 Weekly Plan & Grocery List")
    fb = st.session_state.feedback
    disliked_ids = set(fb.get("disliked", []))
    liked_tags = liked_tags_from_feedback(fb)

    prioritize_pantry = st.checkbox("🏠 Prioritize pantry ingredients across the week",
                                     value=bool(profile.pantry), key="wk_pantry")
    generate = st.button("⚡ Generate 7-day plan", use_container_width=True)

    if generate:
        st.session_state.weekly_plan = build_weekly_plan(
            targets["target_calories"], profile.wake_time, profile.pantry, prioritize_pantry,
            profile.dislikes, profile.allergies, disliked_ids, liked_tags,
        )

    plan = st.session_state.get("weekly_plan")
    if not plan:
        st.caption("Click *Generate* to build your week.")
        return

    weekly_total = sum(d["total_kcal"] for d in plan)
    m1, m2, m3 = st.columns(3)
    m1.metric("Daily target", f"{targets['target_calories']} kcal")
    m2.metric("Week avg", f"{round(weekly_total / 7)} kcal/day")
    m3.metric("Projected loss", f"{targets['weekly_loss_kg']} kg this week")
    if targets["capped"]:
        st.warning(
            f"Your requested pace ({targets['requested_weekly_loss_kg']} kg/week) was capped to a "
            f"safer **{targets['weekly_loss_kg']} kg/week** — see the note in the sidebar."
        )

    for day in plan:
        with st.expander(f"**{day['day']}** — {day['total_kcal']} kcal"):
            st.markdown(f"🌿 On waking: **{day['drink']['name']}** ({day['drink']['calories']} kcal)")
            for m in day["meals"]:
                r = m["recipe"]
                st.markdown(
                    f"**{m['time']} · {m['slot']}** — {r['name']} "
                    f"({r['calories']} kcal, {r['protein_g']}g protein)"
                )
                st.caption(r["ingredients_line"])

    st.markdown("#### 🛒 Grocery List")
    st.caption("Consolidated across the week, excluding items already in your pantry.")
    grouped = build_grocery_list(plan, profile.pantry)
    grocery_lines = []
    for cat, items in grouped.items():
        st.markdown(f"**{cat}**")
        for ing, n in items:
            label = f"- {ing}" + (f" ×{n}" if n > 1 else "")
            st.markdown(label)
            grocery_lines.append(label)
        grocery_lines.append("")

    if grocery_lines:
        txt = "Veg Diet Planner — Weekly Grocery List\n\n" + "\n".join(grocery_lines)
        st.download_button("⬇️ Download grocery list (.txt)", txt,
                            file_name="grocery_list.txt", use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════════════
def main():
    st.set_page_config(page_title="Veg Diet Planner", page_icon="🥗", layout="wide",
                        initial_sidebar_state="expanded")
    st.markdown(CSS, unsafe_allow_html=True)

    st.markdown(
        '<div style="display:flex;align-items:center;gap:14px;padding:10px 0 4px;">'
        '<span style="font-size:38px;">🥗</span>'
        '<div><div style="font-size:26px;font-weight:800;color:#fff;">Veg Diet Planner</div>'
        '<div style="font-size:12px;color:#94a3b8;">Pure-veg meals, built around your wake-up time '
        'and what\'s in your kitchen</div></div></div>',
        unsafe_allow_html=True,
    )

    if "feedback" not in st.session_state:
        st.session_state.feedback = load_feedback()
    if "profile" not in st.session_state:
        st.session_state.profile = UserProfile()

    has_key = bool(os.environ.get("OPENAI_API_KEY")) and _OPENAI_LIB

    with st.sidebar:
        st.markdown("### ⏰ Wake-up & Body Stats")
        wake_time = st.time_input("Wake-up time", value=st.session_state.profile.wake_time)
        c1, c2 = st.columns(2)
        with c1:
            age = st.number_input("Age", 12, 90, st.session_state.profile.age)
            height_cm = st.number_input("Height (cm)", 120.0, 220.0, st.session_state.profile.height_cm)
        with c2:
            gender = st.selectbox("Gender", ["Female", "Male"],
                                   index=0 if st.session_state.profile.gender == "Female" else 1)
            weight_kg = st.number_input("Weight (kg)", 30.0, 200.0, st.session_state.profile.weight_kg)
        activity_level = st.selectbox("Activity level", list(ACTIVITY_FACTORS.keys()))
        target_rate = st.slider("Target weight loss (kg/week)", 0.25, 2.0, 1.0, 0.25)

        st.markdown("### 🏠 Pantry & Preferences")
        pantry_txt = st.text_area("Ingredients I have at home (comma separated)",
                                   value=", ".join(st.session_state.profile.pantry), height=70)
        dislikes_txt = st.text_input("Dislikes (comma separated)",
                                      value=", ".join(st.session_state.profile.dislikes))
        allergies_txt = st.text_input("Allergies (comma separated)",
                                       value=", ".join(st.session_state.profile.allergies))

        profile = UserProfile(
            wake_time=wake_time, age=age, gender=gender, height_cm=height_cm,
            weight_kg=weight_kg, activity_level=activity_level,
            target_rate_kg_per_week=target_rate,
            pantry=[x.strip() for x in pantry_txt.split(",") if x.strip()],
            dislikes=[x.strip() for x in dislikes_txt.split(",") if x.strip()],
            allergies=[x.strip() for x in allergies_txt.split(",") if x.strip()],
        )
        st.session_state.profile = profile

        targets = compute_targets(profile)
        st.markdown("### 🎯 Calorie Target")
        st.markdown(
            f"- BMR: **{targets['bmr']} kcal** · TDEE: **{targets['tdee']} kcal**\n"
            f"- Daily target: **{targets['target_calories']} kcal**\n"
            f"- Realistic pace: **{targets['weekly_loss_kg']} kg/week**"
        )
        if targets["capped"]:
            st.warning(
                f"⚠️ {target_rate} kg/week isn't medically safe from diet alone (max recommended "
                f"≈0.9 kg/week / ~1000 kcal/day deficit). Your plan is capped to the safest fast "
                f"pace above; for anything faster, pair this with exercise and a doctor's supervision."
            )

        st.markdown("### 💬 Feedback")
        fb = st.session_state.feedback
        st.caption(f"❤️ Liked: {len(fb['liked'])} · 🚫 Disliked: {len(fb['disliked'])}")
        if st.button("Reset feedback", use_container_width=True):
            st.session_state.feedback = {"liked": [], "disliked": []}
            save_feedback(st.session_state.feedback)
            st.rerun()

        st.markdown("---")
        st.caption(f"OpenAI key: {'✅ found' if has_key else '⚠️ missing — using templated replies'}")

    # A segmented-control nav (instead of st.tabs) so the selected section's content is
    # rendered at the script's top level. This matters specifically for the Chat section:
    # st.chat_input only auto-pins to the bottom of the page when it isn't nested inside a
    # tab/column/expander — inside st.tabs it renders inline instead, and its position keeps
    # drifting downward as the conversation grows, which is what caused the "next question
    # box lands above the previous answer" issue.
    NAV_OPTIONS = ["💬 Chat", "🍳 Recipe Finder", "📅 Weekly Plan & Grocery List"]
    if "active_section" not in st.session_state:
        st.session_state.active_section = NAV_OPTIONS[0]
    section = st.segmented_control(
        "Section", NAV_OPTIONS, key="active_section", label_visibility="collapsed",
    )
    section = section or st.session_state.active_section

    if section == NAV_OPTIONS[0]:
        tab_chat(profile, targets, has_key)
    elif section == NAV_OPTIONS[1]:
        tab_recipe_finder(profile)
    else:
        tab_weekly(profile, targets)


if __name__ == "__main__":
    main()
