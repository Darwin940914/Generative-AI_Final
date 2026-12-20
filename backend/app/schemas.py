"""
資料格式定義。
- 「API 格式」：前端 <-> 後端
- 「LLM 輸出格式」：直接當 response_schema 丟給 Gemini，強制它回固定 JSON
  （LLM 輸出用的 model 刻意不放預設值，Gemini 的 schema 不吃 default）
"""
from typing import Literal

from pydantic import BaseModel, Field


# ---------- 調味料 ----------
class Seasoning(BaseModel):
    id: int
    name: str
    checked: bool


class SeasoningCreate(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    checked: bool = True


class SeasoningUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=30)
    checked: bool | None = None


# ---------- 食材 ----------
class Ingredient(BaseModel):
    name: str = Field(min_length=1, max_length=30, description="食材名稱，例如：高麗菜")
    quantity: str = Field(default="", max_length=30, description="大概的量，例如：半顆")


# ---------- LLM 輸出：圖片辨識 ----------
class RecognizedItem(BaseModel):
    name: str = Field(description="食材名稱，台灣常用繁體中文說法")
    quantity: str = Field(description="估計的數量，例如：半顆、約 3 顆、1 盒；看不出來填「不確定」")
    confidence: Literal["高", "中", "低"] = Field(description="辨識信心")


class RecognitionResult(BaseModel):
    items: list[RecognizedItem]


# ---------- LLM 輸出：食譜 ----------
class RecipeItem(BaseModel):
    name: str = Field(description="必須與清單上的名稱完全相同")
    amount: str = Field(description="用量，例如：1/4 顆、2 顆、1 小匙")


class Recipe(BaseModel):
    name: str = Field(description="菜名")
    description: str = Field(description="一句話介紹這道菜")
    cook_time_minutes: int = Field(description="含備料的總時間（分鐘）")
    difficulty: Literal["簡單", "中等", "困難"]
    servings: int = Field(description="幾人份")
    ingredients: list[RecipeItem] = Field(description="用到的現有食材")
    seasonings: list[RecipeItem] = Field(description="用到的調味料")
    steps: list[str] = Field(description="料理步驟，依序排列，不要自己加編號")
    tips: list[str] = Field(description="小撇步，1~3 點")


class RecipeList(BaseModel):
    recipes: list[Recipe]


# ---------- API：生成食譜 ----------
class RecipeRequest(BaseModel):
    ingredients: list[Ingredient] = Field(min_length=1, max_length=30)
    seasonings: list[str] = Field(default_factory=list, max_length=40)
    requirements: str = Field(default="", max_length=200)


class RecipeResponse(BaseModel):
    recipes: list[Recipe]
    warnings: list[str] = Field(default_factory=list)


# ---------- API：圖片辨識 ----------
class RecognitionResponse(BaseModel):
    items: list[RecognizedItem]


# ---------- API：邊煮邊問 ----------
class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1000)


class ChatRequest(BaseModel):
    recipe: Recipe
    ingredients: list[Ingredient] = Field(default_factory=list, max_length=30)
    seasonings: list[str] = Field(default_factory=list, max_length=40)
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)


class ChatResponse(BaseModel):
    reply: str
