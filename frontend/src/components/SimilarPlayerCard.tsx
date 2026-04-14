import { useNavigate } from "react-router-dom";
import type { SimilarPlayer } from "../types";

interface Props {
  player: SimilarPlayer;
}

export default function SimilarPlayerCard({ player }: Props) {
  const navigate = useNavigate();
  const score    = Math.round(player.similarity_score * 100);

  return (
    <div
      onClick={() => navigate(`/player/${player.player_id}`)}
      className="border rounded-lg p-4 bg-white hover:bg-blue-50 cursor-pointer transition flex items-center justify-between shadow-sm"
    >
      <div>
        <p className="font-semibold">{player.name}</p>
        <p className="text-sm text-gray-500">
          {player.club} · {player.league} · {player.season}
        </p>
      </div>

      <div className="flex items-center gap-6">
        <div className="flex gap-4 text-sm text-right">
          <Stat label="Goals/90"    value={player.goals_p90} />
          <Stat label="Assists/90"  value={player.assists_p90} />
          <Stat label="npxG/90"     value={player.npxg_p90} />
        </div>

        <div className="text-center min-w-[60px]">
          <div
            className="text-2xl font-bold"
            style={{ color: score >= 80 ? "#16a34a" : score >= 60 ? "#ca8a04" : "#dc2626" }}
          >
            {score}
          </div>
          <div className="text-xs text-gray-400">match %</div>
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number | null | undefined }) {
  return (
    <div>
      <p className="text-gray-400 text-xs">{label}</p>
      <p className="font-medium">{value?.toFixed(2) ?? "—"}</p>
    </div>
  );
}
