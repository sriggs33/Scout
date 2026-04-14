import axios from "axios";
import type {
  PlayerSummary, PlayerDetail, SimilarPlayer, RefreshStatus, League,
} from "../types";

const api = axios.create({ baseURL: "/api" });

export const searchPlayers = async (params: {
  q?: string;
  position_group?: string;
  league?: string;
  season?: string;
  min_minutes?: number;
  limit?: number;
}): Promise<PlayerSummary[]> => {
  const { data } = await api.get("/search/players", { params });
  return data;
};

export const getSimilarPlayers = async (
  playerId: number,
  params: {
    position_group?: string;
    season?: string;
    min_minutes?: number;
    possession_bucket?: string;
    pressing_bucket?: string;
    top_n?: number;
  }
): Promise<SimilarPlayer[]> => {
  const { data } = await api.get(`/search/similar/${playerId}`, { params });
  return data;
};

export const searchByProfile = async (
  profile: Record<string, number>,
  params: {
    position_group?: string;
    season?: string;
    min_minutes?: number;
    possession_bucket?: string;
    pressing_bucket?: string;
    top_n?: number;
  }
): Promise<SimilarPlayer[]> => {
  const { data } = await api.post("/search/profile", profile, { params });
  return data;
};

export const getPlayer = async (playerId: number): Promise<PlayerDetail> => {
  const { data } = await api.get(`/players/${playerId}`);
  return data;
};

export const getRefreshStatus = async (): Promise<RefreshStatus[]> => {
  const { data } = await api.get("/data/refresh/status");
  return data;
};

export const triggerRefresh = async (): Promise<{ status: string; message: string }> => {
  const { data } = await api.post("/data/refresh");
  return data;
};

export const getLeagues = async (): Promise<League[]> => {
  const { data } = await api.get("/data/leagues");
  return data;
};
