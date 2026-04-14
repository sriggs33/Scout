import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { searchPlayers } from "../services/api";
import type { PositionGroup, PlayerSummary } from "../types";
import PlayerCard from "../components/PlayerCard";

const POSITIONS: PositionGroup[] = ["GK", "CB", "FB", "DM", "CM", "AM", "W", "ST"];

export default function SearchPage() {
  const [query, setQuery]         = useState("");
  const [position, setPosition]   = useState<PositionGroup | "">("");
  const [minMins, setMinMins]     = useState(450);

  const { data, isLoading, isFetching } = useQuery({
    queryKey: ["players", query, position, minMins],
    queryFn: () =>
      searchPlayers({
        q: query || undefined,
        position_group: position || undefined,
        min_minutes: minMins,
        limit: 50,
      }),
    enabled: query.length >= 2 || !!position,
    placeholderData: (prev) => prev,
  });

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold mb-6">Player Search</h1>

      <div className="flex flex-wrap gap-3 mb-6">
        <input
          type="text"
          placeholder="Search by name..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="border rounded px-3 py-2 flex-1 min-w-[200px]"
        />

        <select
          value={position}
          onChange={(e) => setPosition(e.target.value as PositionGroup | "")}
          className="border rounded px-3 py-2"
        >
          <option value="">All positions</option>
          {POSITIONS.map((p) => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>

        <label className="flex items-center gap-2 text-sm">
          Min minutes:
          <input
            type="number"
            value={minMins}
            onChange={(e) => setMinMins(Number(e.target.value))}
            className="border rounded px-2 py-1 w-20"
            step={90}
            min={0}
          />
        </label>
      </div>

      {isLoading || isFetching ? (
        <p className="text-gray-500">Loading...</p>
      ) : data && data.length === 0 ? (
        <p className="text-gray-400">No players found.</p>
      ) : (
        <div className="grid gap-3">
          {data?.map((player) => (
            <PlayerCard key={player.player_id} player={player} />
          ))}
        </div>
      )}
    </div>
  );
}
