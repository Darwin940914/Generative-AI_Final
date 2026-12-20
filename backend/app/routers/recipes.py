"""生成食譜。
除了 Prompt 裡寫死「不能加清單外的食材」，後端還會再檢查一次 AI 的回答：
有用到清單外的東西 → 帶著錯誤回饋重生一次 → 還是有就把那道菜拿掉。"""
import re

from fastapi import APIRouter, Depends, HTTPException

from ..config import settings
from ..security import rate_limit, require_password
from ..gemini_client import generate_json
from ..prompts import RECIPE_SYSTEM, build_recipe_prompt
from ..schemas import Ingredient, Recipe, RecipeList, RecipeRequest, RecipeResponse

router = APIRouter(tags=["食譜"], dependencies=[Depends(require_password), Depends(rate_limit)])

# 不用列在清單上也可以用的東西
WATER = {"水", "清水", "開水", "熱水", "冷水", "冰水", "溫水", "飲用水"}
ALWAYS_ALLOWED = WATER | {"冰塊"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def strip_water(recipe: Recipe) -> Recipe:
    """水寫在步驟裡就好，不列在食材／調味料清單（Prompt 已要求，這裡再保險一次）。"""
    recipe.ingredients = [i for i in recipe.ingredients if _norm(i.name) not in WATER]
    recipe.seasonings = [s for s in recipe.seasonings if _norm(s.name) not in WATER]
    return recipe


def _is_allowed(name: str, allowed: list[str]) -> bool:
    """名稱互相包含就算同一樣（例如「蛋」和「雞蛋」、「蔥」和「蔥花」）。"""
    n = _norm(name)
    if not n:
        return True
    return any(a and (a in n or n in a) for a in allowed)


def find_violations(recipe: Recipe, ingredients: list[Ingredient], seasonings: list[str]) -> list[str]:
    allowed = [_norm(i.name) for i in ingredients] + [_norm(s) for s in seasonings]
    allowed += list(ALWAYS_ALLOWED)
    bad = []
    for item in [*recipe.ingredients, *recipe.seasonings]:
        if not _is_allowed(item.name, allowed):
            bad.append(item.name)
    return bad


async def _generate(body: RecipeRequest, feedback: list[str] | None = None) -> list[Recipe]:
    prompt = build_recipe_prompt(body.ingredients, body.seasonings, body.requirements, feedback)
    result = await generate_json(
        contents=prompt,
        schema=RecipeList,
        model=settings.model_recipe,
        thinking_level=settings.thinking_recipe,
        system_instruction=RECIPE_SYSTEM,
    )
    return [strip_water(r) for r in result.recipes[:3]]


@router.post("/recipes", response_model=RecipeResponse)
async def create_recipes(body: RecipeRequest):
    body.ingredients = [i for i in body.ingredients if i.name.strip()]
    if not body.ingredients:
        raise HTTPException(status_code=422, detail="至少要有一樣食材")

    recipes = await _generate(body)
    violations = {r.name: find_violations(r, body.ingredients, body.seasonings) for r in recipes}
    all_bad = sorted({v for vs in violations.values() for v in vs})

    warnings: list[str] = []
    if all_bad:
        # 帶著「你用了哪些不該用的」重生一次
        recipes = await _generate(body, feedback=all_bad)
        kept = []
        for r in recipes:
            bad = find_violations(r, body.ingredients, body.seasonings)
            if bad:
                warnings.append(f"已移除「{r.name}」，因為它用到清單外的：{'、'.join(bad)}")
            else:
                kept.append(r)
        recipes = kept

    if not recipes:
        raise HTTPException(
            status_code=502,
            detail="AI 一直想加清單以外的材料，試著多加幾樣食材或調味料再生成一次。",
        )
    return RecipeResponse(recipes=recipes, warnings=warnings)
