export type Locale = "zh-CN" | "en-US";
export type ThemeMode = "system" | "light" | "dark";
export type TabView = "overview" | "fitness" | "food" | "sleep" | "chat" | "profile";

export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  is_demo: boolean;
  locale: Locale;
  theme: ThemeMode;
}

export interface ActivityRingsData {
  move_kcal: number;
  move_goal: number;
  move_ratio: number;
  exercise_min: number;
  exercise_goal: number;
  exercise_ratio: number;
  stand_hrs: number;
  stand_goal: number;
  stand_ratio: number;
}

export interface HeartVitalsData {
  latest_bpm: number;
  min_bpm: number;
  max_bpm: number;
  daytime_avg_bpm: number;
  daytime_status: string;
  latest_hrv_ms: number;
  hrv_baseline_ms: number;
  hrv_delta_ms: number;
  hrv_status: string;
  vo2_max: number;
  vo2_level: string;
  updated_label: string;
}

export interface OverviewResponse {
  date: string;
  insight: {
    severity: "watch" | "info" | "positive";
    headline: string;
    body: string;
    needs_ai_refresh?: boolean;
  };
  heart: HeartVitalsData;
  fitness: {
    rings: ActivityRingsData;
    steps: number;
    steps_avg_7d: number;
    vo2_max: number;
    vo2_level: string;
  };
  food: {
    calories_kcal: number;
    calorie_goal: number;
  };
  dock_preview: {
    sleep: { score: number; label: string; readonly: boolean };
    readiness: { score: number; label: string; readonly: boolean };
  };
}

export interface PlanItem {
  id: string;
  plan_date: string;
  module: string;
  title: string;
  subtitle: string;
  target_value: number;
  unit: string;
  is_completed: boolean;
  linked_log_id?: string | null;
  linked_log_type?: string | null;
}

export interface WorkoutItem {
  id: string;
  title: string;
  category: string;
  duration_min: number;
  calories_kcal: number;
  distance_km: number | null;
  avg_bpm: number | null;
  source: string;
  logged_at: string;
}

export interface FitnessDailyResponse {
  date: string;
  rings: ActivityRingsData;
  steps: number;
  steps_goal: number;
  vo2_max: number;
  vo2_level: string;
  summary: { title: string; body: string; needs_ai_refresh?: boolean };
  plans: PlanItem[];
  workouts: WorkoutItem[];
}

export interface MacroData {
  calories_kcal: number;
  fat_g: number;
  protein_g: number;
  carbs_g: number;
  fiber_g: number;
}

export interface MealItem {
  id: string;
  title: string;
  meal_type: string;
  macros: MacroData;
  image_url: string | null;
  items: Array<{ name: string; portion?: string; kcal?: number }>;
  logged_at: string;
}

export interface FoodDailyResponse {
  date: string;
  totals: MacroData;
  goals: {
    calorie_goal_kcal: number;
    fat_goal_g: number;
    protein_goal_g: number;
    carbs_goal_g: number;
    fiber_goal_g: number;
  };
  summary: { title: string; body: string; needs_ai_refresh?: boolean };
  plans: PlanItem[];
  meals: MealItem[];
}

export interface SleepLogItem {
  id: string;
  sleep_date: string;
  bedtime: string;
  wake_time: string;
  duration_min: number;
  deep_min: number;
  rem_min: number;
  light_min: number;
  awake_min: number;
  sleep_score: number;
  efficiency_pct: number;
  avg_hr_bpm: number | null;
  avg_hrv_ms: number | null;
  notes: string;
  source: string;
}

export interface SleepDailyResponse {
  date: string;
  sleep: SleepLogItem | null;
  summary: { title: string; body: string; needs_ai_refresh?: boolean };
  trend_7d: Array<{ date: string; duration_min: number; sleep_score: number }>;
  plans: PlanItem[];
}

export interface ActionCardData {
  action_id: string;
  action_type: "log_workout" | "log_meal" | "log_sleep" | "update_plan" | "save_memory";
  status: "pending" | "confirmed" | "cancelled";
  summary?: string;
  payload: Record<string, unknown>;
}

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant" | "tool";
  content: string;
  attachments?: Array<{ type: string; url: string }>;
  action_card?: ActionCardData | null;
  created_at: string;
}

export interface MemoryItem {
  id: string;
  category: string;
  content: string;
  confidence: number;
  created_at: string;
}

export interface ProactiveSuggestion {
  suggestion_id: string;
  should_propose: boolean;
  badge?: string;
  title?: string;
  reason?: string;
  cta_label?: string;
  proposed_action?: {
    operation: "add" | "replace" | "toggle" | "delete" | "none";
    module?: "fitness" | "food";
    plan_id?: string | null;
    target_title?: string | null;
    title?: string;
    subtitle?: string;
    target_value?: number;
    unit?: string;
  };
}

export interface UserProfileResponse {
  id: string;
  email: string;
  display_name: string;
  is_demo: boolean;
  locale: Locale;
  theme: ThemeMode;
  gender: string;
  birth_year: number;
  height_cm: number;
  weight_kg: number;
  goals: {
    move_goal_kcal: number;
    exercise_goal_min: number;
    stand_goal_hrs: number;
    steps_goal: number;
    calorie_goal_kcal: number;
    fat_goal_g: number;
    protein_goal_g: number;
    carbs_goal_g: number;
    fiber_goal_g: number;
  };
}
