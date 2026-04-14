import { useNavigate } from "react-router-dom";
import type { PlayerSummary } from "../types";

interface Props {
  player: PlayerSummary;
}

export default function PlayerCard({ player }: Props) {
  const navigate = useNavigate();

  return (
    <div
      onClick={() => navigate(`/player/${player.player_id}`)}
      className="border rounded-lg p-4 bg-white hover:bg-blue-50 cursor-pointer transition flex items-center justify-between shadow-sm"
    >
      <div>
        <p className="font-semibold text-lg">{player.name}</p>
        <p className="text-sm text-gray-500">
          {player.club} · {player.season} · {player.minutes} min
        </p>
      </div>

      <div className="flex gap-4 text-sm text-right">
        <div>
          <p className="text-gray-400 text-xs">Goals/90</p>
          <p className="font-medium">{player.goals_p90?.toFixed(2) ?? "—"}</p>
        </div>
        <div>
          <p className="text-gray-400 text-xs">Assists/90</p>
          <p className="font-medium">{player.assists_p90?.toFixed(2) ?? "—"}</p>
        </div>
        <div>
          <p className="text-gray-400 text-xs">npxG/90</p>
          <p className="font-medium">{player.npxg_p90?.toFixed(2) ?? "—"}</p>
        </div>
        <div>
          <p className="text-gray-400 text-xs">xAG/90</p>
          <p className="font-medium">{player.xag_p90?.toFixed(2) ?? "—"}</p>
        </div>
        <span className="ml-4 self-center bg-gray-100 text-gray-700 text-xs font-medium px-2 py-1 rounded">
          {player.position_group ?? "—"}
        </span>
      </div>
    </div>
  );
}
