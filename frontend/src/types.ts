export type MascotId = "bunny" | "bear" | "parrot" | "fox" | "cat" | "lumi";
export type Pose = "listen" | "idle" | "wave" | "point" | "run" | "jump" | "celebrate" | "sad" | "think";

export interface PublicMascot {
  id: MascotId;
  name: string;
  trait: string;
  blurb: string;
  map_line: string;
  secret?: boolean;
}

export interface PublicLanguage {
  code: string;
  name: string;
  native: string;
  city: string;
  country: string;
  tts: string;
  available?: boolean;
}

export interface PublicConfig {
  bot_username: string;
  prices: { month: string; year: string };
  rollypay_enabled?: boolean;
  stars?: { month: number; year: number };
  limits: { lessons: number; chat: number };
  demo: boolean;
  mascots: PublicMascot[];
  languages: PublicLanguage[];
}

export interface Usage {
  day: string;
  lessons: number;
  lessons_limit: number | null;
  chat: number;
  chat_limit: number | null;
  studied_minutes: number;
  study_today?: { lessons: number; stories: number; practices: number; stops: number };
  hints?: number;
  hints_limit?: number;
  call_seconds?: number;
  call_limit?: number | null;
}

export interface Achievement {
  code: string;
  title: string;
  text: string;
  unlocked: boolean;
  unlocked_at: string;
}

export interface StaffAccess {
  role: "owner" | "admin";
  can_invite: boolean;
}

export interface User {
  passport?: { stamps: number; position: number };
  id: number;
  name: string;
  username: string;
  language: string;
  language_name: string;
  city: string;
  mascot: MascotId | "";
  mascots_unlocked?: string[];
  mascot_name: string;
  xp: number;
  level: number;
  level_xp: number;
  level_goal: number;
  streak: number;
  premium: boolean;
  premium_until: string | null;
  days_left?: number | null;
  hours_left?: number | null;
  premium_left?: string;
  premium_until_label?: string;
  is_guest?: boolean;
  timezone: string;
  reminder_time: string;
  reminders: boolean;
  daily_goal: number;
  onboarded: boolean;
  referral_code: string;
  public_id: string;
  email: string;
  has_telegram: boolean;
  english_level: string;
  study_goal: string;
  languages: string[];
  placement_level: string;
  trial_used: boolean;
  coins: number;
  outfit: string;
  outfits?: string[];
  pet: { code: string; title: string };
  kids_mode: boolean;
  private_profile: boolean;
  consent_voice: boolean;
  look: { name: string; tint: string };
  boosts: { freeze: number; double: number };
  access: StaffAccess | null;
  usage: Usage;
  achievements: Achievement[];
  home?: HomeState;
}

export interface HomeState {
  pet?: PetHome;
  shield?: {
    open: boolean;
    streak: number;
    cost: number;
    coins: number;
    free_left: number;
    premium: boolean;
    held_today: boolean;
  };
  week?: { daily_done?: boolean; days: { label: string; done: boolean; today: boolean }[]; done: number; total: number };
  words?: number;
  autorenew?: boolean;
  age_band?: string;
  subscription?: {
    active: boolean;
    plan: string;
    price: string;
    method: string;
    autorenew: boolean;
    until: string | null;
    until_label: string;
    year_rub: number;
    month_rub: number;
    year_save: number;
    can_upgrade: boolean;
  };
}

export interface PetHome {
  code: string;
  title: string;
  stage: number;
  joy: number;
  full: number;
  energy: number;
  crackers: number;
  friendship: number;
  next_title: string;
  days_to_next: number;
  missed: boolean;
  line: string;
  days: number;
}

export interface PathNode {
  id: string;
  kind: "story" | "lesson";
  title: string;
  skill: string;
  xp: number;
  status: "done" | "current" | "locked";
}

export interface Chapter {
  id: string;
  index: number;
  title: string;
  subtitle: string;
  quest_title: string;
  quest_text: string;
  reward_xp: number;
  premium?: boolean;
  city?: string;
  city_name?: string;
  unlocked: boolean;
  complete: boolean;
  lessons_done: number;
  lessons_total: number;
  nodes: PathNode[];
}

export interface PathData {
  pace?: CoursePace | null;
  language: PublicLanguage & { place?: string };
  mascot_line: string;
  chapters: Chapter[];
}

export interface Beat {
  text: string;
  note: string;
  reply?: string;
  best?: boolean;
}

export interface Step {
  cue?: string;
  context?: { pictures?: ("tea" | "coffee")[]; prompt: string; options: string[]; answer: number; explanation: string };
  type: "vocab" | "choice" | "match" | "build" | "listen" | "speak" | "gap" | "speed" | "dictate" | "talk";
  seconds?: number;
  word?: string;
  reading?: string;
  translation?: string;
  example?: string;
  example_ru?: string;
  tts?: string;
  prompt?: string;
  sub?: string;
  options?: string[];
  answer?: number | string[];
  explain?: string;
  pairs?: { left: string; right: string }[];
  ru?: string;
  extra?: string[];
  phrase?: string;
  hint?: string;
  beats?: Beat[];
}

export type CoursePace = {
  band: "beginner" | "mid" | "advanced";
  reason: "initial" | "easier" | "harder" | "steady" | "review" | "chosen" | "support";
};

export interface Lesson {
  adaptation?: { mode: "support" | "review" | "stretch"; note: string };
  pace?: CoursePace | null;
  city?: string;
  city_name?: string;
  replay: boolean;
  id: string;
  title: string;
  skill: string;
  xp: number;
  tts: string;
  language: string;
  band?: string;
  boss?: boolean;
  steps: Step[];
}

export interface StoryLine {
  speaker: "mascot" | "npc";
  text: string;
  emotion: string;
  name: string;
}

export interface CafePractice {
  phrase: string;
  translation: string;
  prompt: string;
  options: { id: string; text: string }[];
  answer: string;
  hint: string;
  meaning: string;
  serving?: {
    outcomes: Record<string, { vessel: "takeaway" | "cup"; reply: string; explanation: string }>;
  };
}

export interface Story {
  pace?: CoursePace | null;
  practice?: CafePractice | null;
  city?: string;
  city_name?: string;
  id: string;
  title: string;
  xp: number;
  lines: StoryLine[];
}

export interface Scene {
  local_only?: boolean;
  translation?: string;
  id: string;
  title: string;
  blurb: string;
  npc: string;
  opening: string;
  group: string;
}

export interface ChatResult {
  translation?: string;
  reply: string;
  correction: { was: string; fixed: string; note_ru: string } | null;
  hint_ru: string;
  npc: string;
  source?: string;
  usage?: Usage;
}

export interface BoardEntry {
  id: string;
  name: string;
  mascot: MascotId;
  mascot_name: string;
  xp: number;
  weekly_xp: number;
  streak: number;
  you: boolean;
  rank: number;
}

export interface ReferralInfo {
  code: string;
  link: string;
  app_link: string;
  join_xp: number;
  premium_days: number;
  invited: number;
  paid: number;
  xp_earned: number;
  days_earned: number;
  friends: { name: string; onboarded: boolean; paid: boolean }[];
}

export interface QuestDaily {
  id: string;
  title: string;
  text: string;
  reward: number;
  progress: number;
  target: number;
  done: boolean;
}

export interface QuestStory {
  id: string;
  title: string;
  text: string;
  chapter: string;
  reward: number;
  progress: number;
  target: number;
  done: boolean;
  unlocked: boolean;
}

export interface CefrCertificate {
  id: number;
  code: string;
  name: string;
  level: string;
  scores: Record<string, number>;
  issued_at: string;
  verify_path: string;
  valid: boolean;
  issuer?: string;
  title?: string;
}
