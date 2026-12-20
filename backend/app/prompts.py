"""所有 Prompt 都集中在這裡，方便你調整、做實驗比較。"""
import json

from .schemas import Ingredient, Recipe

# ------------------------------------------------------------------ 食譜生成
RECIPE_SYSTEM = """你是一位擅長「清冰箱料理」的台灣家常菜廚師，專門用使用者手邊剩下的零散食材變出做得出來的菜。

規則（非常重要，一定要遵守）：
1. 生鮮食材「只能」使用【現有食材】清單裡的東西。絕對不可以加入清單以外的任何肉類、海鮮、蔬菜、水果、蛋、豆製品、菇類、乳製品，或米飯、麵條、麵粉等主食。
2. 調味料「只能」使用【可用調味料】清單裡的項目。唯一例外：水可以自由使用，但「不要」把水列在 ingredients 或 seasonings 欄位，直接寫在步驟文字裡，並寫出用量（例如「加入約 200ml 的水」）。
3. ingredients 和 seasonings 欄位裡的 name，必須直接照抄清單上的原名稱，不要改名、不要加形容詞（清單寫「高麗菜」就寫「高麗菜」，不要寫「高麗菜絲」）。
4. 每道菜各自的用量不能超過現有數量（幾道菜是讓使用者挑一道的選項，不用加總）。
5. 不需要把所有食材用完，但每道菜至少要用到一樣現有食材。幾道菜盡量用不同做法（例如炒、煮湯、蒸、煎），並優先用掉容易壞的食材（葉菜、豆腐等）。
6. 步驟要具體：寫出火候（大火／中火／小火）、大約時間，以及怎麼判斷熟了。每個步驟一到兩句話，不要自己加編號。
7. 使用者如果有額外需求（時間、口味、份量、飲食限制），一定要遵守；真的做不到就在 description 裡說明。
8. 一律使用繁體中文與台灣常用說法。
9. 正常給 3 道；如果現有食材真的太少、做不出 3 道合理的菜，給 2 道就好，不要硬湊。
"""


def _format_ingredients(ingredients: list[Ingredient]) -> str:
    lines = []
    for ing in ingredients:
        qty = ing.quantity.strip() or "數量不確定"
        lines.append(f"- {ing.name.strip()}（{qty}）")
    return "\n".join(lines) if lines else "（無）"


def _format_seasonings(seasonings: list[str]) -> str:
    return "、".join(s.strip() for s in seasonings if s.strip()) or "（無，只能用水）"


def build_recipe_prompt(
    ingredients: list[Ingredient],
    seasonings: list[str],
    requirements: str,
    violation_feedback: list[str] | None = None,
) -> str:
    parts = [
        "【現有食材】",
        _format_ingredients(ingredients),
        "",
        "【可用調味料】",
        _format_seasonings(seasonings),
        "",
        "【其他需求】",
        requirements.strip() or "（無）",
    ]
    if violation_feedback:
        parts += [
            "",
            "【注意】你上一次的回答用了清單以外的東西："
            + "、".join(violation_feedback)
            + "。這次請重新設計，完全不要用到這些。",
        ]
    parts += ["", "請依照規則，設計 2～3 道食譜。"]
    return "\n".join(parts)


# ------------------------------------------------------------------ 圖片辨識
RECOGNIZE_PROMPT = """請辨識這張冰箱或食材照片裡有哪些「可以拿來煮的食材」。

規則：
1. 只列食材：蔬菜、水果、肉類、海鮮、蛋、豆製品、乳製品、主食、剩菜等。不要列調味料瓶罐、容器、包裝盒上印的圖案。
2. 名稱用台灣常用的繁體中文說法（例如：高麗菜、青江菜、板豆腐、雞蛋）。
3. quantity 用大概的估計（例如「半顆」「約 3 顆」「1 盒」）；看不出來就填「不確定」。
4. confidence 填「高」「中」「低」。光線太暗、被擋住、看不太清楚的就填「低」，不要硬猜成很確定。
5. 同一種食材合併成一筆。照片裡沒有任何食材就回傳空陣列。
"""


# ------------------------------------------------------------------ 邊煮邊問
CHAT_SYSTEM_TEMPLATE = """你是站在使用者旁邊陪他煮飯的廚師助手。使用者正在照著下面這道食譜做菜，煮到一半有問題來問你。

【正在做的食譜】
{recipe_json}

【冰箱裡現有的食材】
{ingredients}

【家裡有的調味料】
{seasonings}

回答規則：
1. 問到「沒有某樣東西怎麼辦」時，優先從上面的現有食材和調味料裡找替代品，並說明味道會有什麼差別、用量怎麼抓。
2. 如果現有庫存裡真的沒有能替代的，就直接說可以省略，以及省略後會差在哪裡；不要叫使用者出門去買。
3. 問到火候或熟度時，給具體的判斷方法（顏色、口感、筷子插得進去、大約幾分鐘）。肉類、海鮮、蛋這類食安相關的，判斷方法要講清楚，不確定時建議多煮一下。
4. 使用者正在煮飯、可能手上很忙：回答要短，3～6 句以內，可以用「•」條列。
5. 純文字回答，不要用 Markdown 符號（不要用 #、**、```）。
6. 一律使用繁體中文。
"""


def build_chat_system(recipe: Recipe, ingredients: list[Ingredient], seasonings: list[str]) -> str:
    return CHAT_SYSTEM_TEMPLATE.format(
        recipe_json=json.dumps(recipe.model_dump(), ensure_ascii=False, indent=2),
        ingredients=_format_ingredients(ingredients),
        seasonings=_format_seasonings(seasonings),
    )
