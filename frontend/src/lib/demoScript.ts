import type {
  FitnessDailyResponse,
  FoodDailyResponse,
  MemoryItem,
  OverviewResponse,
  ProactiveSuggestion,
  SleepDailyResponse,
  UserProfileResponse,
} from "./types";

const TODAY = new Date().toISOString().slice(0, 10);

export const DEMO_INITIAL_OVERVIEW: OverviewResponse = {
  date: TODAY,
  insight: {
    severity: "watch",
    headline: "值得关注",
    body: "正在结合你的近 7 日体征基线与今日活动状态生成个性化洞察...",
    needs_ai_refresh: true,
  },
  heart: {
    latest_bpm: 82,
    min_bpm: 50,
    max_bpm: 148,
    daytime_avg_bpm: 68,
    daytime_status: "Typical",
    latest_hrv_ms: 31,
    hrv_baseline_ms: 46,
    hrv_delta_ms: -15,
    hrv_status: "15ms Below",
    vo2_max: 43.8,
    vo2_level: "High",
    updated_label: "1m ago",
  },
  fitness: {
    rings: {
      move_kcal: 244,
      move_goal: 300,
      move_ratio: 0.813,
      exercise_min: 22,
      exercise_goal: 30,
      exercise_ratio: 0.733,
      stand_hrs: 9,
      stand_goal: 12,
      stand_ratio: 0.75,
    },
    steps: 6420,
    steps_avg_7d: 5890,
    vo2_max: 43.8,
    vo2_level: "High",
  },
  food: {
    calories_kcal: 1220,
    calorie_goal: 2000,
  },
  dock_preview: {
    sleep: { score: 85, label: "Good", readonly: false },
    readiness: { score: 8, label: "Ready", readonly: true },
  },
};

export const DEMO_AI_OVERVIEW_INSIGHT = {
  severity: "watch" as const,
  headline: "HRV 偏低需放缓节奏",
  body: "今日恢复期 HRV 为 31ms（低于基线 15ms），活动环已完成 244/300 kcal，建议晚间以低冲击拉伸恢复为主。",
  needs_ai_refresh: false,
};

export const DEMO_INITIAL_FITNESS: FitnessDailyResponse = {
  date: TODAY,
  rings: DEMO_INITIAL_OVERVIEW.fitness.rings,
  steps: 6420,
  steps_goal: 8000,
  vo2_max: 43.8,
  vo2_level: "High",
  summary: {
    title: "稳步推进 · 保护膝盖",
    body: "今日已消耗 244/300 活动大卡，结合你近期右膝疲劳的记忆，已将剩余计划调整为低冲击舒缓拉伸。",
    needs_ai_refresh: false,
  },
  plans: [
    {
      id: "plan-fit-1",
      plan_date: TODAY,
      module: "fitness",
      title: "晨间快走",
      subtitle: "1.8 km · 唤醒心肺",
      target_value: 112,
      unit: "cal",
      is_completed: true,
      linked_log_id: "w-1",
      linked_log_type: "workout",
    },
    {
      id: "plan-fit-2",
      plan_date: TODAY,
      module: "fitness",
      title: "Brisk Walk",
      subtitle: "20 min · 闭合锻炼环",
      target_value: 20,
      unit: "min",
      is_completed: false,
    },
    {
      id: "plan-fit-3",
      plan_date: TODAY,
      module: "fitness",
      title: "晚间核心拉伸",
      subtitle: "10 min · HRV 恢复",
      target_value: 10,
      unit: "min",
      is_completed: false,
    },
  ],
  workouts: [
    {
      id: "w-1",
      title: "晨间快走",
      category: "walk",
      duration_min: 18,
      calories_kcal: 112,
      distance_km: 1.8,
      avg_bpm: 104,
      source: "simulator",
      logged_at: new Date().toISOString(),
    },
    {
      id: "w-2",
      title: "肩颈活动拉伸",
      category: "recovery",
      duration_min: 12,
      calories_kcal: 42,
      distance_km: null,
      avg_bpm: 88,
      source: "simulator",
      logged_at: new Date().toISOString(),
    },
  ],
};

export const DEMO_INITIAL_FOOD: FoodDailyResponse = {
  date: TODAY,
  totals: {
    calories_kcal: 1220,
    fat_g: 36,
    protein_g: 76,
    carbs_g: 148,
    fiber_g: 17,
  },
  goals: {
    calorie_goal_kcal: 2000,
    fat_goal_g: 65,
    protein_goal_g: 130,
    carbs_goal_g: 230,
    fiber_goal_g: 30,
  },
  summary: {
    title: "蛋白质稳步达标",
    body: "已摄入 1,840/2,000 kcal，蛋白质达 118g，贴合你的增肌目标，且自动避开了虾类过敏源。",
    needs_ai_refresh: false,
  },
  plans: [
    {
      id: "plan-food-1",
      plan_date: TODAY,
      module: "food",
      title: "高蛋白早餐",
      subtitle: "22g+ 优质蛋白开启代谢",
      target_value: 440,
      unit: "kcal",
      is_completed: true,
      linked_log_id: "m-1",
      linked_log_type: "meal",
    },
    {
      id: "plan-food-2",
      plan_date: TODAY,
      module: "food",
      title: "均衡午餐碗",
      subtitle: "优质鱼肉 + 复合碳水",
      target_value: 620,
      unit: "kcal",
      is_completed: false,
    },
    {
      id: "plan-food-3",
      plan_date: TODAY,
      module: "food",
      title: "高纤维轻食晚餐",
      subtitle: "时蔬 + 低脂蛋白",
      target_value: 450,
      unit: "kcal",
      is_completed: false,
    },
  ],
  meals: [
    {
      id: "m-1",
      title: "牛油果水波蛋吐司",
      meal_type: "breakfast",
      macros: { calories_kcal: 440, protein_g: 22, fat_g: 21, carbs_g: 38, fiber_g: 7 },
      image_url: null,
      items: [],
      logged_at: new Date().toISOString(),
    },
    {
      id: "m-2",
      title: "希腊酸奶莓果杯",
      meal_type: "snack",
      macros: { calories_kcal: 310, protein_g: 24, fat_g: 6, carbs_g: 32, fiber_g: 5 },
      image_url: null,
      items: [],
      logged_at: new Date().toISOString(),
    },
    {
      id: "m-3",
      title: "抹茶燕麦蛋白拿铁",
      meal_type: "snack",
      macros: { calories_kcal: 470, protein_g: 30, fat_g: 9, carbs_g: 78, fiber_g: 5 },
      image_url: null,
      items: [],
      logged_at: new Date().toISOString(),
    },
  ],
};

export const DEMO_INITIAL_SLEEP: SleepDailyResponse = {
  date: TODAY,
  sleep: {
    id: "slp-1",
    sleep_date: TODAY,
    bedtime: "23:05",
    wake_time: "06:50",
    duration_min: 465,
    deep_min: 98,
    rem_min: 106,
    light_min: 239,
    awake_min: 22,
    sleep_score: 85,
    efficiency_pct: 95,
    avg_hr_bpm: 56,
    avg_hrv_ms: 48,
    notes: "入睡较快，深睡充足",
    source: "simulator",
  },
  summary: {
    title: "深度恢复充分",
    body: "昨晚睡眠 7 小时 45 分（评分 85），深睡 98 分钟、睡眠效率 95%，为今日活动提供了稳健恢复基础。",
    needs_ai_refresh: false,
  },
  trend_7d: [
    { date: "2026-12-24", duration_min: 435, sleep_score: 78 },
    { date: "2026-12-25", duration_min: 455, sleep_score: 82 },
    { date: "2026-12-26", duration_min: 475, sleep_score: 86 },
    { date: "2026-12-27", duration_min: 420, sleep_score: 75 },
    { date: "2026-12-28", duration_min: 450, sleep_score: 81 },
    { date: "2026-12-29", duration_min: 440, sleep_score: 79 },
    { date: TODAY, duration_min: 465, sleep_score: 85 },
  ],
  plans: [
    {
      id: "plan-slp-1",
      plan_date: TODAY,
      module: "sleep",
      title: "睡前 30 分钟远离屏幕",
      subtitle: "减少蓝光干扰褪黑素",
      target_value: 30,
      unit: "min",
      is_completed: false,
    },
    {
      id: "plan-slp-2",
      plan_date: TODAY,
      module: "sleep",
      title: "23:00 目标入睡",
      subtitle: "保持稳定昼夜节律",
      target_value: 480,
      unit: "min",
      is_completed: false,
    },
    {
      id: "plan-slp-3",
      plan_date: TODAY,
      module: "sleep",
      title: "5 分钟箱式呼吸",
      subtitle: "降低睡前静息心率",
      target_value: 5,
      unit: "min",
      is_completed: true,
    },
  ],
};

export const DEMO_PROACTIVE_SUGGESTION: ProactiveSuggestion = {
  suggestion_id: "demo-sug-1",
  should_propose: true,
  title: "把快走换成舒缓瑜伽？",
  reason:
    "你提到今天右膝有点累，且 HRV 低于基线 15ms。不如把未完成的 Brisk Walk 换成 15 分钟舒缓瑜伽拉伸，既保进度又护膝盖。",
  cta_label: "替换计划",
  proposed_action: {
    operation: "replace",
    module: "fitness",
    plan_id: "plan-fit-2",
    target_title: "Brisk Walk",
    title: "15 分钟舒缓瑜伽拉伸",
    subtitle: "15 min · 低冲击护膝恢复",
    target_value: 15,
    unit: "min",
  },
};

export const DEMO_PROFILE: UserProfileResponse = {
  id: "demo-user",
  email: "坏掉的骑士",
  display_name: "坏掉的骑士",
  is_demo: false,
  locale: "zh-CN",
  theme: "light",
  gender: "male",
  birth_year: 1998,
  height_cm: 176,
  weight_kg: 68,
  goals: {
    move_goal_kcal: 300,
    exercise_goal_min: 30,
    stand_goal_hrs: 12,
    steps_goal: 8000,
    calorie_goal_kcal: 2000,
    fat_goal_g: 65,
    protein_goal_g: 130,
    carbs_goal_g: 230,
    fiber_goal_g: 30,
  },
};

export const DEMO_MEMORIES: MemoryItem[] = [
  {
    id: "mem-1",
    category: "allergy",
    content: "对虾过敏，饮食推荐需避开虾及含虾制品",
    confidence: 0.98,
    created_at: new Date().toISOString(),
  },
  {
    id: "mem-2",
    category: "injury",
    content: "右膝近期轻微疲劳，运动计划优先低冲击拉伸与瑜伽",
    confidence: 0.95,
    created_at: new Date().toISOString(),
  },
  {
    id: "mem-3",
    category: "goal",
    content: "下个月主要目标为增肌，每日蛋白质目标 130g",
    confidence: 0.96,
    created_at: new Date().toISOString(),
  },
];

export const DEMO_INTELLIGENT_UI_REPLY = `这是你今天的心率曲线与核心恢复指标：

\`\`\`ui
{"type":"line_chart","title":"今日心率趋势","metric":"心率","value":82,"unit":"bpm","color":"#0068DA","points":[{"label":"09:30","value":54},{"label":"11:00","value":66},{"label":"12:30","value":74},{"label":"14:00","value":112},{"label":"15:30","value":148},{"label":"17:00","value":118},{"label":"18:30","value":92},{"label":"19:45","value":82}]}
\`\`\`

\`\`\`ui
{"type":"kpi_grid","title":"核心体征对比","items":[{"label":"静息心率","value":"68","unit":"bpm","delta":"典型区间","trend":"neutral"},{"label":"恢复期 HRV","value":"31","unit":"ms","delta":"↓ 15 ms","trend":"down"},{"label":"昨晚睡眠","value":"7.8","unit":"h","delta":"↑ 0.5 h","trend":"up"}]}
\`\`\`

\`\`\`ui
{"type":"progress_ring","title":"今日活动目标","percent":81,"center_label":"目标进度","headline":"活动热量","current":"244","target":"300","unit":"kcal","color":"#34C759"}
\`\`\`

**建议**：下午训练后心率已平稳回落至 **82 bpm**，今晚配合 15 分钟舒缓拉伸即可安全收尾。`;
