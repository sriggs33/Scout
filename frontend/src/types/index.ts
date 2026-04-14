export type PositionGroup = "GK" | "CB" | "FB" | "DM" | "CM" | "AM" | "W" | "ST";

export interface PlayerSummary {
  player_id: number;
  name: string;
  nationality: string | null;
  position_group: PositionGroup | null;
  club: string;
  season: string;
  minutes: number;
  goals_p90: number | null;
  assists_p90: number | null;
  npxg_p90: number | null;
  xag_p90: number | null;
}

export interface SimilarPlayer extends PlayerSummary {
  league: string;
  similarity_score: number;
  stats: Record<string, number | null>;
}

export interface PlayerDetail {
  id: number;
  fbref_id: string;
  name: string;
  dob: string | null;
  nationality: string | null;
  position_raw: string | null;
  position_group: PositionGroup | null;
  foot: string | null;
  height_cm: number | null;
  seasons: SeasonSummary[];
}

export interface SeasonSummary {
  season: string;
  club: string;
  minutes: number;
  games: number;
  goals_p90: number | null;
  assists_p90: number | null;
  npxg_p90: number | null;
  xag_p90: number | null;
  progressive_passes_p90: number | null;
  progressive_carries_p90: number | null;
  pressures_p90: number | null;
  sca_p90: number | null;
  gca_p90: number | null;
}

export interface RefreshStatus {
  id: number;
  started_at: string | null;
  completed_at: string | null;
  status: "running" | "complete" | "failed";
  leagues_done: number;
  leagues_total: number;
  error_log: string | null;
}

export interface League {
  id: number;
  fbref_id: string;
  name: string;
  country: string;
  tier: number;
}

export interface SearchFilters {
  position_group?: PositionGroup;
  season?: string;
  min_minutes?: number;
  possession_bucket?: "low" | "medium" | "high";
  pressing_bucket?: "low" | "medium" | "high";
}
