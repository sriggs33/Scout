import { useParams, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getPlayer, getSimilarPlayers } from "../services/api";
import StatBar from "../components/StatBar";
import SimilarPlayerCard from "../components/SimilarPlayerCard";

export default function PlayerPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const playerId = Number(id);

  const { data: player, isLoading } = useQuery({
    queryKey: ["player", playerId],
    queryFn: () => getPlayer(playerId),
  });

  const { data: similar } = useQuery({
    queryKey: ["similar", playerId],
    queryFn: () => getSimilarPlayers(playerId, { top_n: 20 }),
    enabled: !!player,
  });

  if (isLoading) return <p className="p-8 text-gray-500">Loading...</p>;
  if (!player) return <p className="p-8 text-gray-400">Player not found.</p>;

  const latest = player.seasons[0];

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      <button onClick={() => navigate(-1)} className="text-sm text-blue-600 mb-4 hover:underline">
        ← Back
      </button>

      <div className="bg-white border rounded-lg p-6 mb-8 shadow-sm">
        <div className="flex justify-between items-start">
          <div>
            <h1 className="text-3xl font-bold">{player.name}</h1>
            <p className="text-gray-500 mt-1">
              {player.position_group} · {player.nationality} · {latest?.club}
            </p>
            {player.dob && <p className="text-sm text-gray-400 mt-1">Age: {player.dob}</p>}
          </div>
          <span className="bg-blue-100 text-blue-800 text-sm font-medium px-3 py-1 rounded-full">
            {player.position_group}
          </span>
        </div>

        {latest && (
          <div className="mt-6 grid grid-cols-2 sm:grid-cols-4 gap-4">
            <Stat label="Goals / 90" value={latest.goals_p90} />
            <Stat label="Assists / 90" value={latest.assists_p90} />
            <Stat label="npxG / 90" value={latest.npxg_p90} />
            <Stat label="xAG / 90" value={latest.xag_p90} />
            <Stat label="Prog. Passes / 90" value={latest.progressive_passes_p90} />
            <Stat label="Prog. Carries / 90" value={latest.progressive_carries_p90} />
            <Stat label="SCA / 90" value={latest.sca_p90} />
            <Stat label="Pressures / 90" value={latest.pressures_p90} />
          </div>
        )}
      </div>

      {similar && similar.length > 0 && (
        <div>
          <h2 className="text-xl font-semibold mb-4">Similar Players</h2>
          <div className="grid gap-3">
            {similar.map((s) => (
              <SimilarPlayerCard key={s.player_id} player={s} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number | null | undefined }) {
  return (
    <div className="bg-gray-50 rounded p-3">
      <p className="text-xs text-gray-500 uppercase tracking-wide">{label}</p>
      <p className="text-xl font-semibold mt-1">
        {value != null ? value.toFixed(2) : "—"}
      </p>
    </div>
  );
}
