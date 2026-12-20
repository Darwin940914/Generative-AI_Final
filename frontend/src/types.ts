// 和 backend/app/schemas.py 對應的型別

export interface Seasoning {
  id: number;
  name: string;
  checked: boolean;
}

export interface Ingredient {
  name: string;
  quantity: string;
}

export type Confidence = "高" | "中" | "低";

export interface RecognizedItem {
  name: string;
  quantity: string;
  confidence: Confidence;
}

export interface RecognitionResponse {
  items: RecognizedItem[];
}

export interface RecipeItem {
  name: string;
  amount: string;
}

export interface Recipe {
  name: string;
  description: string;
  cook_time_minutes: number;
  difficulty: "簡單" | "中等" | "困難";
  servings: number;
  ingredients: RecipeItem[];
  seasonings: RecipeItem[];
  steps: string[];
  tips: string[];
}

export interface RecipeRequest {
  ingredients: Ingredient[];
  seasonings: string[];
  requirements: string;
}

export interface RecipeResponse {
  recipes: Recipe[];
  warnings: string[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  recipe: Recipe;
  ingredients: Ingredient[];
  seasonings: string[];
  messages: ChatMessage[];
}
