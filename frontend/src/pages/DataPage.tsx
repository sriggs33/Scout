import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getRefreshStatus, triggerRefresh } from "../services/api";

export default function DataPage() {
  const queryClient = useQueryClient();

  const { data: statuses, isLoading } = useQuery({
    queryKey: ["refresh-status"],
    queryFn: getRefreshStatus,
    refetchInterval: 10_000, // poll every 10s while open
  });

  const { mutate: startRefresh, isPending } = useMutation({
    mutationFn: triggerRefresh,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["refresh-status"] }),
  });

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold mb-6">Data Management</h1>

      <div className="bg-white border rounded-lg p-6 shadow-sm mb-8">
        <h2 className="text-lg font-semibold mb-2">FBref Refresh</h2>
        <p className="text-sm text-gray-500 mb-4">
          Automatically runs every 2 months. You can also trigger a manual refresh below.
        </p>
        <button
          onClick={() => startRefresh()}
          disabled={isPending}
          className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:opacity-50"
        >
          {isPending ? "Starting..." : "Trigger Refresh Now"}
        </button>
      </div>

      <div>
        <h2 className="text-lg font-semibold mb-4">Refresh History</h2>
        {isLoading ? (
          <p className="text-gray-500">Loading...</p>
        ) : (
          <div className="grid gap-3">
            {statuses?.map((r) => (
              <div key={r.id} className="border rounded-lg p-4 text-sm">
                <div className="flex justify-between items-center mb-2">
                  <span className={`font-medium ${
                    r.status === "complete" ? "text-green-600" :
                    r.status === "failed"   ? "text-red-600" :
                    "text-yellow-600"
                  }`}>
                    {r.status.toUpperCase()}
                  </span>
                  <span className="text-gray-400">
                    {r.started_at ? new Date(r.started_at).toLocaleString() : "—"}
                  </span>
                </div>
                <p className="text-gray-600">
                  Leagues: {r.leagues_done} / {r.leagues_total}
                </p>
                {r.status === "running" && (
                  <div className="mt-2 h-2 bg-gray-200 rounded overflow-hidden">
                    <div
                      className="h-full bg-blue-500 transition-all"
                      style={{ width: `${r.leagues_total ? (r.leagues_done / r.leagues_total) * 100 : 0}%` }}
                    />
                  </div>
                )}
                {r.error_log && (
                  <pre className="mt-2 text-xs text-red-500 overflow-auto max-h-32">{r.error_log}</pre>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
